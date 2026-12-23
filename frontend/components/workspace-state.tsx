"use client";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { ApiClientError, coreApi, fetchOrBootstrapProfile } from "../lib/api-client";
import type { AccountProfile } from "../lib/contracts/types";
import type { components } from "../lib/contracts/foundation.generated";
import { currentSession, validRating, type EntryStatus, type PreviewData, type PreviewEntry, type Title, type UnitKind, type LocalSession } from "../lib/workspace-model";
import { AlertCircle, X } from "lucide-react";
import { ErrorState, Skeleton } from "./ui";
import { applyTheme } from "./theme";
import type { CatalogueCapabilities } from "../lib/status";

type Schema = components["schemas"];
export type ProgressFields = Omit<Schema["ProgressCommand"], "operation_id" | "expected_revision">;
export type UnitFields = Omit<Schema["UnitCreate"], "operation_id" | "expected_revision">;
export type UnitEditFields = Omit<Schema["UnitPatch"], "operation_id" | "expected_revision">;
type ProfileFields = Omit<Schema["PreferencesPatch"], "operation_id" | "expected_revision">;
type State = {
  catalogueCapabilities: CatalogueCapabilities;
  data: PreviewData | null;
  profile: AccountProfile | null;
  scenario: "loading" | "ready" | "error";
  pending: boolean;
  retry: () => void;
  add: (title: Title, status?: EntryStatus, addToLibrary?: boolean) => Promise<boolean>;
  addCandidate: (candidate: Schema["SourceReference-Output"]) => Promise<boolean>;
  editTitle: (title: Title) => Promise<boolean>;
  edit: (id: string, fields: Partial<Pick<PreviewEntry, "status" | "rating" | "private_notes" | "favorite" | "started_on" | "finished_on">>, expectedRevision?: number) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
  next: (id: string) => void;
  log: (id: string, kind: UnitKind, label: string, date: string | null, mode: "single" | "range" | "correct", extra?: boolean, selectedUnitId?: string) => Promise<boolean>;
  progressCommand: (entryId: string, sessionId: string, fields: ProgressFields, revision?: number) => Promise<boolean>;
  createUnit: (entryId: string, fields: UnitFields, revision: number) => Promise<boolean>;
  patchUnit: (entryId: string, unitId: string, fields: UnitEditFields, revision: number) => Promise<boolean>;
  finishPass: (sessionId: string, revision: number) => Promise<boolean>;
  startPass: (id: string) => Promise<boolean>;
  organize: (name:string, fields:unknown, action:(operationId:string)=>Promise<unknown>, success:string, after?:()=>void) => Promise<boolean>;
  saveProfile: (fields: ProfileFields) => Promise<boolean>;
  undo: (sessionId: string, eventId: string) => Promise<boolean>;
  notify: (message: string) => void;
};
const Context = createContext<State | null>(null);
export function useWorkspace() {
  const value = useContext(Context);
  if (!value) throw new Error("Workspace context required");
  return value;
}
const uuid = () => crypto.randomUUID();
type Mutation = {
  key: string;
  operation: () => Promise<void>;
  success: string;
  after?: () => void;
  optimistic?: (current: PreviewData | null) => PreviewData | null;
};
function commandKey(action: string, fields: unknown) {
  return JSON.stringify([action, fields]);
}
type Page<T> = { items: T[]; next_cursor: string | null };
async function readPages<T>(read: (cursor: string | null) => Promise<Page<T>>) {
  const items: T[] = [];
  let cursor: string | null = null;
  do {
    const page = await read(cursor);
    items.push(...page.items);
    if (items.length > 10000 || (page.next_cursor !== null && cursor === page.next_cursor)) throw new Error("Page limit exceeded");
    cursor = page.next_cursor;
  } while (cursor);
  return items;
}
async function loadData(signal: AbortSignal): Promise<PreviewData> {
  const [titles, library, dashboard, collections, tags, franchises] = await Promise.all([
    readPages(cursor => coreApi.catalogue({ cursor, limit: 100 }, signal)),
    readPages(cursor => coreApi.library({ cursor, limit: 100 }, signal)),
    coreApi.dashboard(signal),
    readPages(cursor=>coreApi.collections({cursor,limit:100},signal)),
    readPages(cursor=>coreApi.tags({cursor,limit:100},signal)),
    readPages(cursor=>coreApi.franchises({cursor,limit:100},signal)),
  ]);
  const entries: PreviewEntry[] = [];
  for (const entry of library) {
    const rows = await readPages(cursor => coreApi.sessions(entry.entry_id, { cursor, limit: 100 }, signal));
    const sessions: LocalSession[] = [];
    for (const session of rows.sort((a,b) => a.session_number-b.session_number)) {
      const units = await readPages(cursor => coreApi.progress(session.session_id, { cursor, limit: 100 }, signal));
      units.sort((a,b) => a.unit_kind.localeCompare(b.unit_kind) || a.order_key-b.order_key || a.unit_id.localeCompare(b.unit_id));
      sessions.push({id: session.session_id, number: session.session_number, revision: session.revision, status: session.status, units, details:session});
    }
    if (!sessions.length) {
      const units = await readPages(cursor => coreApi.units(entry.title.title_id, { cursor, limit: 100 }, signal));
      units.sort((a,b) => a.unit_kind.localeCompare(b.unit_kind) || a.order_key-b.order_key || a.unit_id.localeCompare(b.unit_id));
      sessions.push({id:"", number:0, units});
    }
    entries.push({...entry, sessions, activeSession:sessions.length-1});
  }
  return {titles, entries, collections,tags,franchises,activity:dashboard.recent_activity, dashboard,
    aliases: Object.fromEntries(titles.map(t=>[t.title_id,t.aliases])),
    formats: Object.fromEntries(titles.map(t=>[t.title_id,t.format ?? "unknown"])),
  };
}

export default function WorkspaceState({ children, catalogueCapabilities }: { children: ReactNode; catalogueCapabilities: CatalogueCapabilities }) {
  const [data, setData] = useState<PreviewData | null>(null);
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [scenario, setScenario] = useState<State["scenario"]>("loading");
  const [message, setMessage] = useState("");
  const [pending,setPending] = useState(false);
  const [retryAction,setRetryAction] = useState<(() => void) | null>(null);
  const busy = useRef(false);
  const uncertain = useRef(new Map<string, Mutation>());
  const controller = useRef<AbortController | null>(null);
  const router = useRouter();

  async function refresh() {
    controller.current?.abort();
    const request = new AbortController();
    controller.current = request;
    try {
      const account = await fetchOrBootstrapProfile({signal:request.signal});
      const loaded = await loadData(request.signal);
      if (!request.signal.aborted) {
        setProfile(account);
        applyTheme(account.theme);
        document.documentElement.dataset.motion = account.preferences?.reduced_motion === "reduce" ? "reduce" : "system";
        setData(loaded);
        setScenario("ready");
      }
    } catch (error) {
      if (!request.signal.aborted) {
        setScenario("error");
        throw error;
      }
    }
  }
  function retry() {
    setScenario("loading");
    void refresh().catch(()=>{});
  }
  useEffect(() => {
    const timer=setTimeout(()=>{void refresh().catch(()=>{});},0);
    return () => {clearTimeout(timer);controller.current?.abort();};
    // Initial authenticated workspace load.
  }, []);
  async function mutate(proposed: Mutation): Promise<boolean> {
    if (busy.current) return false;
    // A retry through the toast or the original form replays the same closures
    // and operation IDs while the authenticated workspace remains mounted.
    const command = uncertain.current.get(proposed.key) ?? proposed;
    busy.current = true;
    setPending(true);
    setRetryAction(null);
    setMessage("");
    const previous = data;
    if (command.optimistic) setData(command.optimistic(previous));
    try {
      await command.operation();
      uncertain.current.delete(command.key);
      try {
        await refresh();
        setMessage(command.success);
      } catch {
        setMessage(command.success + " Refresh the workspace to see the updated data.");
      }
      command.after?.();
      return true;
    } catch (error) {
      if (command.optimistic) setData(previous);
      const api = error instanceof ApiClientError ? error : null;
      setMessage(api ? api.message + " (" + api.error.code + ")" : "The request could not be completed.");
      if (api?.kind === "conflict") {
        uncertain.current.delete(command.key);
        setMessage("This record changed. Review the refreshed values before saving again.");
        try { await refresh(); } catch { /* show unavailable state */ }
      } else if (!api || ["network","unavailable","invalid-response"].includes(api.kind)) {
        uncertain.current.set(command.key, command);
        setRetryAction(() => () => { void mutate(command); });
      } else {
        uncertain.current.delete(command.key);
      }
      return false;
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  const getEntry = (id:string) => data?.entries.find(entry=>entry.entry_id===id);
  async function add(title:Title,status:EntryStatus="planned",addToLibrary=true) {
    const existing = data?.titles.some(item => item.title_id === title.title_id);
    const manual = {
      display_title:title.display_title,medium:title.medium,reading_type:title.reading_type,
      episode_total:title.episode_total,chapter_total:title.chapter_total,volume_total:title.volume_total,content_rating:title.content_rating,
      aliases:title.aliases ?? [],genres:title.genres ?? [],format:title.format,synopsis:title.synopsis,
      start_date:title.start_date,end_date:title.end_date,release_status:title.release_status,
      add_to_library:addToLibrary,initial_status:status,
    };
    const operation_id = uuid();
    let titleId = title.title_id;
    return mutate({
      key: commandKey("add", [title.title_id, existing ? status : manual]),
      operation: async () => {
        if (existing) await coreApi.add({operation_id,title_id:titleId,status});
        else titleId = (await coreApi.manual({operation_id,...manual})).title.title_id;
      },
      success: addToLibrary ? "Title saved to your library." : "Title saved to your private catalogue.",
      after: () => router.push("/title/"+titleId),
    });
  }
  async function addCandidate(candidate: Schema["SourceReference-Output"]) {
    if (!catalogueCapabilities.candidateImport) return false;
    const command = {operation_id:uuid(),candidate,status:"planned" as const};
    let titleId = "";
    return mutate({
      key: commandKey("candidate",candidate),
      operation: async () => {titleId=(await coreApi.add(command)).entry.title.title_id;},
      success: "Title saved to your library.",
      after: () => router.push("/title/"+titleId),
    });
  }
  async function editTitle(title:Title) {
    const fields = {expected_revision:title.revision,display_title:title.display_title,
      aliases:title.aliases,format:title.format,synopsis:title.synopsis,genres:title.genres,release_status:title.release_status,content_rating:title.content_rating,
      start_date:title.start_date,end_date:title.end_date,episode_total:title.episode_total,chapter_total:title.chapter_total,volume_total:title.volume_total};
    const command = {operation_id:uuid(),...fields};
    return mutate({key:commandKey("metadata",[title.title_id,fields]),
      operation: async()=>{await coreApi.editManual(title.title_id,command);},success:"Title metadata saved."});
  }
  async function edit(id:string,fields:Parameters<State["edit"]>[1],expectedRevision?:number) {
    const entry=getEntry(id);
    if(!entry || (fields.rating!==undefined && !validRating(fields.rating))) return false;
    const body = {expected_revision:expectedRevision ?? entry.revision,...fields};
    const command={operation_id:uuid(),...body};
    const personal = { ...fields };
    delete personal.status;
    return mutate({key:commandKey("entry",[id,body]),
      optimistic: current => current && ({...current, entries: current.entries.map(item =>
        item.entry_id === id && item.revision === body.expected_revision ? {...item, ...personal} : item)}),
      operation:async()=>{await coreApi.edit(id,command);},success:"Library entry saved."});
  }
  async function remove(id:string) {
    const entry=getEntry(id);
    if(!entry) return false;
    const command={operation_id:uuid(),expected_revision:entry.revision};
    return mutate({key:commandKey("remove",[id,entry.revision]),
      operation:async()=>{await coreApi.remove(id,command);},
      success:"Title removed. History retained.",after:()=>router.push("/dashboard")});
  }
  async function log(id:string,kind:UnitKind,label:string,date:string|null,mode:"single"|"range"|"correct",extra=false,selectedUnitId?:string) {
    const entry=getEntry(id);
    if(!entry) return false;
    const session=currentSession(entry);
    const selected=session.units.find(unit=>unit.unit_kind===kind &&
      (selectedUnitId ? unit.unit_id===selectedUnitId : unit.display_label===label && unit.is_extra===extra));
    if(mode!=="single" && !selected) return false;
    const start={operation_id:uuid(),expected_revision:entry.revision,mode:"first_pass" as const};
    const operation_id=uuid();
    const instant=date?.includes("T");
    return mutate({
      key:commandKey("progress",[id,session.id,session.revision ?? entry.revision,kind,selected?.unit_id ?? label,instant?"now":date,mode,extra]),
      operation:async()=>{
        const actual=session.id ? {session_id:session.id,revision:session.revision!} : await coreApi.start(id,start);
        await coreApi.log(actual.session_id,{
          operation_id,expected_revision:actual.revision,
          action:mode==="range"?"complete_through":mode==="correct"?"clear_unit":selected?"complete_unit":"complete_label",
          unit_id:selected?.unit_id,unit_kind:selected?undefined:kind,unit_label:selected?undefined:label,
          is_extra:selected?undefined:extra,
          occurred_at:instant?date:null,occurred_on:date&&!instant?date:null,time_precision:instant?"instant":date?"date":"unknown",
        });
      },success:"Progress saved.",
    });
  }
  function next(id:string) {
    const unit=getEntry(id)?.progress?.resume_unit;
    if(unit) void log(id,unit.unit_kind,unit.display_label,new Date().toISOString(),"single",false,unit.unit_id);
  }
  async function progressCommand(entryId:string, sessionId:string, fields:ProgressFields, expectedRevision?:number) {
    const entry=getEntry(entryId);
    const session=entry?.sessions.find(item=>item.id===sessionId);
    if(!entry || !session) return false;
    const revision=expectedRevision ?? session.revision ?? entry.revision;
    const start={operation_id:uuid(),expected_revision:entry.revision,mode:"first_pass" as const};
    const operation_id=uuid();
    return mutate({key:commandKey("advanced-progress",[entryId,sessionId,revision,fields]),
      operation:async()=>{
        const actual=sessionId ? {session_id:sessionId,revision} : await coreApi.start(entryId,start);
        await coreApi.log(actual.session_id,{...fields,operation_id,expected_revision:actual.revision});
      },success:"Progress saved."});
  }
  async function createUnit(entryId:string,fields:UnitFields,revision:number){
    const entry=getEntry(entryId);if(!entry)return false;
    const body={...fields,expected_revision:revision};
    const command={...body,operation_id:uuid()};
    return mutate({key:commandKey("unit-create",[entryId,body]),
      operation:async()=>{await coreApi.createUnit(entry.title.title_id,command);},success:"Private unit saved."});
  }
  async function patchUnit(entryId:string,unitId:string,fields:UnitEditFields,revision:number){
    const entry=getEntry(entryId);if(!entry)return false;
    const body={...fields,expected_revision:revision};
    const command={...body,operation_id:uuid()};
    return mutate({key:commandKey("unit-edit",[unitId,body]),
      operation:async()=>{await coreApi.patchUnit(entry.title.title_id,unitId,command);},success:"Private unit updated."});
  }
  async function finishPass(sessionId:string,revision:number){
    const command={operation_id:uuid(),expected_revision:revision};
    return mutate({key:commandKey("session-complete",[sessionId,revision]),
      operation:async()=>{await coreApi.complete(sessionId,command);},success:"Session completed."});
  }
  async function startPass(id:string) {
    const entry=getEntry(id);
    if(!entry)return false;
    const fields={expected_revision:entry.revision,mode:currentSession(entry).id?"repeat" as const:"first_pass" as const};
    const command={operation_id:uuid(),...fields};
    return mutate({key:commandKey("session",[id,fields]),operation:async()=>{await coreApi.start(id,command);},success:"New session saved."});
  }
  async function organize(name:string,fields:unknown,action:(operationId:string)=>Promise<unknown>,success:string,after?:()=>void) {
    const operationId=uuid();
    return mutate({key:commandKey(name,fields),operation:async()=>{await action(operationId);},success,after});
  }
  async function saveProfile(fields:ProfileFields) {
    if(!profile)return false;
    const body={expected_revision:profile.revision,...fields};
    const command={operation_id:uuid(),...body};
    return mutate({key:commandKey("profile",body),operation:async()=>{await coreApi.profile(command);},success:"Account preferences saved."});
  }
  async function undo(sessionId:string,eventId:string) {
    const session=data?.entries.flatMap(entry=>entry.sessions).find(item=>item.id===sessionId);
    if(!session?.revision)return false;
    const fields={expected_revision:session.revision,action:"undo_event" as const,event_id:eventId};
    const command={operation_id:uuid(),...fields};
    return mutate({key:commandKey("undo",[sessionId,fields]),operation:async()=>{await coreApi.log(sessionId,command);},success:"Correction saved."});
  }
  return <Context.Provider value={{catalogueCapabilities,data,profile,scenario,pending,retry,add,addCandidate,editTitle,edit,remove,next,log,progressCommand,createUnit,patchUnit,finishPass,startPass,organize,saveProfile,undo,notify:setMessage}}>
    {children}
    {message && <div className="toast" role="status"><span>{message}</span>
      {retryAction && <button className="btn" disabled={pending} onClick={retryAction}>Retry request</button>}
      <button type="button" className="bare" aria-label="Dismiss notification" onClick={()=>setMessage("")}><X size={18}/></button>
    </div>}
  </Context.Provider>;
}
export function PreviewBanner() {
  const {pending,catalogueCapabilities}=useWorkspace();
  return <div className="preview-banner"><span><AlertCircle size={16}/> Private account data · {catalogueCapabilities.automaticDiscovery ? "Catalogue discovery available" : "Manual tracking preview · Automatic discovery unavailable"}</span>{pending && <span role="status">Saving…</span>}</div>;
}
export function PreviewBoundary({children}:{children:ReactNode}) {
  const {scenario,retry}=useWorkspace();
  if(scenario==="loading")return <Skeleton/>;
  if(scenario==="error")return <ErrorState title="Service unavailable" message="Your workspace could not be loaded." retry={retry}/>;
  return children;
}
