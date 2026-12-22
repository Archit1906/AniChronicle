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
type ProfileFields = Omit<Schema["PreferencesPatch"], "operation_id" | "expected_revision">;
type State = {
  catalogueCapabilities: CatalogueCapabilities;
  data: PreviewData | null;
  profile: AccountProfile | null;
  scenario: "loading" | "ready" | "error";
  pending: boolean;
  retry: () => void;
  add: (title: Title, status?: EntryStatus) => Promise<boolean>;
  addCandidate: (candidate: Schema["SourceReference-Output"]) => Promise<boolean>;
  editTitle: (title: Title) => Promise<boolean>;
  edit: (id: string, fields: Partial<Pick<PreviewEntry, "status" | "rating" | "private_notes" | "favorite" | "started_on" | "finished_on">>) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
  next: (id: string) => void;
  log: (id: string, kind: UnitKind, label: string, date: string | null, mode: "single" | "range" | "correct") => Promise<boolean>;
  startPass: (id: string) => Promise<boolean>;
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
  const [titles, library, activity, dashboard] = await Promise.all([
    readPages(cursor => coreApi.catalogue({ cursor, limit: 100 }, signal)),
    readPages(cursor => coreApi.library({ cursor, limit: 100 }, signal)),
    readPages(cursor => coreApi.activity({ cursor, limit: 100 }, signal)),
    coreApi.dashboard(signal),
  ]);
  const entries: PreviewEntry[] = [];
  for (const entry of library) {
    const rows = await readPages(cursor => coreApi.sessions(entry.entry_id, { cursor, limit: 100 }, signal));
    const sessions: LocalSession[] = [];
    for (const session of rows.sort((a,b) => a.session_number-b.session_number)) {
      const units = await readPages(cursor => coreApi.progress(session.session_id, { cursor, limit: 100 }, signal));
      sessions.push({id: session.session_id, number: session.session_number, revision: session.revision, status: session.status, units});
    }
    if (!sessions.length) {
      const units = await readPages(cursor => coreApi.units(entry.title.title_id, { cursor, limit: 100 }, signal));
      sessions.push({id:"", number:0, units});
    }
    entries.push({...entry, sessions, activeSession:sessions.length-1});
  }
  return {titles, entries, activity, dashboard,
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
  async function mutate(operation: () => Promise<void>, success: string): Promise<boolean> {
    if (busy.current) return false;
    busy.current = true;
    setPending(true);
    setRetryAction(null);
    try {
      await operation();
      setMessage(success);
      try { await refresh(); } catch { setMessage(success + " Refresh the workspace to see the updated data."); }
      return true;
    } catch (error) {
      const api = error instanceof ApiClientError ? error : null;
      setMessage(api ? api.message + " (" + api.error.code + ")" : "The request could not be completed.");
      if (api?.kind === "conflict") {
        try { await refresh(); } catch { /* show unavailable state */ }
      } else if (!api || ["network","unavailable","invalid-response"].includes(api.kind)) {
        setRetryAction(()=>()=>{void mutate(operation,success);});
      }
      return false;
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  const getEntry = (id:string) => data?.entries.find(entry=>entry.entry_id===id);
  async function add(title:Title,status:EntryStatus="planned") {
    const operation_id=uuid();
    return mutate(async()=>{
      let id=title.title_id;
      if (data?.titles.some(item=>item.title_id===id)) {
        await coreApi.add({operation_id,title_id:id,status});
      } else {
        const result=await coreApi.manual({operation_id,display_title:title.display_title,medium:title.medium,
          reading_type:title.reading_type,episode_total:title.episode_total,chapter_total:title.chapter_total,
          volume_total:title.volume_total,aliases:title.aliases ?? [],genres:title.genres ?? [],format:title.format,
          synopsis:title.synopsis,start_date:title.start_date,end_date:title.end_date,release_status:title.release_status,
          add_to_library:true,initial_status:status});
        id=result.title.title_id;
      }
      router.push("/title/"+id);
    },"Title saved to your library.");
  }
  async function addCandidate(candidate: Schema["SourceReference-Output"]) {
    if (!catalogueCapabilities.candidateImport) return false;
    const command = { operation_id: uuid(), candidate, status: "planned" as const };
    return mutate(async () => {
      const result = await coreApi.add(command);
      router.push("/title/" + result.entry.title.title_id);
    }, "Title saved to your library.");
  }
  async function editTitle(title:Title) {
    const command={operation_id:uuid(),expected_revision:title.revision,display_title:title.display_title,
      aliases:title.aliases,format:title.format,synopsis:title.synopsis,genres:title.genres,release_status:title.release_status,
      start_date:title.start_date,end_date:title.end_date,episode_total:title.episode_total,chapter_total:title.chapter_total,volume_total:title.volume_total};
    return mutate(async()=>{await coreApi.editManual(title.title_id,command);},"Title metadata saved.");
  }
  async function edit(id:string,fields:Parameters<State["edit"]>[1]) {
    const entry=getEntry(id);
    if(!entry || (fields.rating!==undefined && !validRating(fields.rating))) return false;
    const command={operation_id:uuid(),expected_revision:entry.revision,...fields};
    return mutate(async()=>{await coreApi.edit(id,command);},"Library entry saved.");
  }
  async function remove(id:string) {
    const entry=getEntry(id);
    if(!entry) return false;
    const command={operation_id:uuid(),expected_revision:entry.revision};
    return mutate(async()=>{await coreApi.remove(id,command);router.push("/dashboard");},"Title removed. History retained.");
  }
  async function log(id:string,kind:UnitKind,label:string,date:string|null,mode:"single"|"range"|"correct") {
    const entry=getEntry(id);
    if(!entry) return false;
    const session=currentSession(entry);
    const selected=session.units.find(unit=>unit.unit_kind===kind && unit.display_label===label);
    if(mode!=="single" && !selected) return false;
    const start={operation_id:uuid(),expected_revision:entry.revision,mode:"first_pass" as const};
    const operation_id=uuid();
    return mutate(async()=>{
      const actual=session.id ? {session_id:session.id,revision:session.revision!} : await coreApi.start(id,start);
      const instant=date?.includes("T");
      await coreApi.log(actual.session_id,{
        operation_id,expected_revision:actual.revision,
        action:mode==="range"?"complete_through":mode==="correct"?"clear_unit":selected?"complete_unit":"complete_label",
        unit_id:selected?.unit_id,unit_kind:selected?undefined:kind,unit_label:selected?undefined:label,
        occurred_at:instant?date:null,occurred_on:date&&!instant?date:null,time_precision:instant?"instant":date?"date":"unknown",
      });
    },"Progress saved.");
  }
  function next(id:string) {
    const unit=getEntry(id)?.progress?.resume_unit;
    if(unit) void log(id,unit.unit_kind,unit.display_label,new Date().toISOString(),"single");
  }
  async function startPass(id:string) {
    const entry=getEntry(id);
    if(!entry)return false;
    const command={operation_id:uuid(),expected_revision:entry.revision,mode:currentSession(entry).id?"repeat" as const:"first_pass" as const};
    return mutate(async()=>{await coreApi.start(id,command);},"New session saved.");
  }
  async function saveProfile(fields:ProfileFields) {
    if(!profile)return false;
    const command={operation_id:uuid(),expected_revision:profile.revision,...fields};
    return mutate(async()=>{await coreApi.profile(command);},"Account preferences saved.");
  }
  async function undo(sessionId:string,eventId:string) {
    const session=data?.entries.flatMap(entry=>entry.sessions).find(item=>item.id===sessionId);
    if(!session?.revision)return false;
    const command={operation_id:uuid(),expected_revision:session.revision,action:"undo_event" as const,event_id:eventId};
    return mutate(async()=>{await coreApi.log(sessionId,command);},"Correction saved.");
  }
  return <Context.Provider value={{catalogueCapabilities,data,profile,scenario,pending,retry,add,addCandidate,editTitle,edit,remove,next,log,startPass,saveProfile,undo,notify:setMessage}}>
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
