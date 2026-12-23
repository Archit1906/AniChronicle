"use client";

import { useState } from "react";
import { coreApi } from "../lib/api-client";
import { currentSession, mainKind, progressFor, type LocalSession, type PreviewEntry, type Unit, type UnitKind } from "../lib/workspace-model";
import { Dialog, ProgressDisplay, StatusTabs } from "./ui";
import { useWorkspace, type ProgressFields, type UnitFields } from "./workspace-state";

type DateFields = Pick<ProgressFields, "time_precision" | "occurred_at" | "occurred_on" | "personal_note">;
type Precision = "unknown" | "now" | "date" | "instant";

export function useHistoricalDate(initial?:DateFields) {
  const [precision,setPrecision] = useState<Precision>(initial?.time_precision??"unknown");
  const [date,setDate] = useState(initial?.occurred_at??initial?.occurred_on??"");
  const [note,setNote] = useState(initial?.personal_note??"");
  function fields(): DateFields | null {
    const instant = precision === "now" ? new Date().toISOString() : precision === "instant" ? date : null;
    if(precision==="date" && !/^\d{4}-\d{2}-\d{2}$/.test(date)) return null;
    if(precision==="instant" && (!/T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(date) || !Number.isFinite(Date.parse(date)))) return null;
    return {time_precision:instant ? "instant" : precision==="date" ? "date" : "unknown",
      occurred_at:instant,occurred_on:precision==="date" ? date : null,personal_note:note.trim() || null};
  }
  return {precision,date,note,setPrecision,setDate,setNote,fields};
}
export function HistoricalDateFields({ state, disabled=false }: {state:ReturnType<typeof useHistoricalDate>;disabled?:boolean}) {
  const {profile}=useWorkspace();
  return <fieldset disabled={disabled} className="tracking-date-fields">
    <legend>Activity date and note</legend>
    <label className="field">Date precision<select value={state.precision} onChange={e=>{state.setPrecision(e.target.value as Precision);state.setDate("");}}>
      <option value="unknown">Date unknown</option><option value="now">Now</option><option value="date">Calendar date</option><option value="instant">Exact timestamp with offset</option>
    </select></label>
    {state.precision==="date"&&<label className="field">Historical date<input type="date" value={state.date} required onChange={e=>state.setDate(e.target.value)}/></label>}
    {state.precision==="instant"&&<label className="field">Historical timestamp<input required value={state.date} onChange={e=>state.setDate(e.target.value)} placeholder="2025-01-05T20:30:00+05:30"/></label>}
    <p className="meta">Dates are displayed in {profile?.time_zone ?? "UTC"}. Exact timestamps include their UTC offset.</p>
    <label className="field">Personal event note (optional)<textarea value={state.note} maxLength={10000} onChange={e=>state.setNote(e.target.value)}/></label>
  </fieldset>;
}
export function displayOccurrence(precision:string|null|undefined, instant:string|null|undefined, date:string|null|undefined, zone:string) {
  if(precision==="date"&&date) return date;
  if(precision==="instant"&&instant) return new Intl.DateTimeFormat("en-GB",{timeZone:zone,dateStyle:"medium",timeStyle:"short"}).format(new Date(instant));
  return "Date unknown";
}
const classOptions = ["standard","prologue","special","bonus","ova"] as const;
function UnitEditor({entry,kind,unit,onClose}:{entry:PreviewEntry;kind:UnitKind;unit?:Unit;onClose:()=>void}){
  const {createUnit,patchUnit,pending}=useWorkspace();
  const [label,setLabel]=useState(unit?.display_label??"");
  const [edition,setEdition]=useState(unit?.edition??"");
  const [unitClass,setClass]=useState<UnitFields["unit_class"]>(unit?.unit_class??"standard");
  const [order,setOrder]=useState(String(unit?.order_key??(Math.max(0,...currentSession(entry).units.filter(item=>item.unit_kind===kind).map(item=>item.order_key))+1000)));
  const [extra,setExtra]=useState(unit?.is_extra??true);
  const [error,setError]=useState("");
  return <Dialog title={unit?"Correct private unit":"Add private unit"} onClose={onClose}>
    <form onSubmit={async e=>{
      e.preventDefault();
      const orderKey=Number(order);
      if(!label.trim()||!Number.isSafeInteger(orderKey)||orderKey<0||orderKey>9000000000000){setError("Enter a label and whole-number order.");return;}
      if(unit){if(await patchUnit(entry.entry_id,unit.unit_id,{display_label:label,order_key:orderKey,unit_class:unitClass},unit.revision??1))onClose();}
      else if(await createUnit(entry.entry_id,{unit_kind:kind,unit_key:label,display_label:label,order_key:orderKey,unit_class:unitClass,edition:edition.trim()||null,is_extra:extra||!!edition.trim()},entry.revision))onClose();
    }}>
      <label className="field">Unit label<input value={label} required maxLength={100} onChange={e=>setLabel(e.target.value)} placeholder="12.5, Prologue, OVA 1"/></label>
      <label className="field">Unit category<select value={unitClass} onChange={e=>setClass(e.target.value as UnitFields["unit_class"])}>{classOptions.filter(item=>kind==="episode"||item!=="ova").map(item=><option key={item} value={item}>{item}</option>)}</select></label>
      <label className="field">Explicit order<input type="number" min="0" max="9000000000000" step="1" required value={order} onChange={e=>setOrder(e.target.value)}/></label>
      <p className="meta">Lower numbers appear first. Standard numbered units use steps of 1,000.</p>
      {!unit&&<><label className="field">Edition (optional)<input value={edition} maxLength={80} onChange={e=>setEdition(e.target.value)}/></label>
      <label className="settings-row">Extra or special unit<input type="checkbox" checked={extra||!!edition.trim()} disabled={!!edition.trim()} onChange={e=>setExtra(e.target.checked)}/></label></>}
      {error&&<p role="alert" className="danger">{error}</p>}
      <div className="actions"><button type="button" className="btn" onClick={onClose}>Cancel</button><button type="submit" className="btn primary" disabled={pending}>Save private unit</button></div>
    </form>
  </Dialog>;
}

type BatchAction = "complete_units"|"skip_units"|"clear_units"|"complete_range"|"clear_range"|"complete_through";
function BatchDialog({entry,session,units,initialIds,action,onClose}:{entry:PreviewEntry;session:LocalSession;units:Unit[];initialIds:string[];action:BatchAction;onClose:()=>void}){
  const {progressCommand,pending}=useWorkspace();
  const date=useHistoricalDate();
  const [first,setFirst]=useState(initialIds[0]??units.find(item=>!item.is_extra)?.unit_id??"");
  const [last,setLast]=useState(initialIds.at(-1)??units.filter(item=>!item.is_extra).at(-1)?.unit_id??"");
  const [error,setError]=useState("");
  const [review,setReview]=useState<{fields:ProgressFields;labels:string[];revision:number}|null>(null);
  const [checking,setChecking]=useState(false);
  const range=action==="complete_range"||action==="clear_range";
  const through=action==="complete_through";
  const closed=session.status==="completed"||session.status==="abandoned";
  const verb=action.startsWith("clear")?"Clear":action.startsWith("skip")?"Skip":"Complete";
  async function prepare(){
    setError("");
    const dates=date.fields();if(!dates){setError("Enter a valid historical date or timestamp with offset.");return;}
    const rev=session.revision??entry.revision;
    let selected=initialIds;
    const fields:ProgressFields={action,...dates,historical_session:closed};
    if(range||through){
      if(!last||range&&!first){setError("Select the range boundaries.");return;}
      fields.unit_id=last;
      if(range)fields.from_unit_id=first;
      if(session.id){
        setChecking(true);
        try { selected=(await coreApi.rangePreview(session.id,{expected_revision:rev,from_unit_id:range?first:units.find(item=>!item.is_extra)?.unit_id??first,to_unit_id:last,action:action==="clear_range"?"clear":"complete"})).affected_unit_ids; }
        catch {setError("The range could not be verified. Refresh and check the range.");return;}
        finally{setChecking(false);}
      }else{
        const startIndex=range?units.findIndex(item=>item.unit_id===first):0;
        const endIndex=units.findIndex(item=>item.unit_id===last);
        if(startIndex<0||endIndex<startIndex){setError("Select an ordered range.");return;}
        selected=units.slice(startIndex,endIndex+1).filter(item=>!item.is_extra&&(verb==="Clear"?item.state!=="unlogged":item.state!=="completed")).map(item=>item.unit_id);
      }
    } else fields.unit_ids=selected;
    if(!selected.length||selected.length>100){setError("Choose between 1 and 100 units to change.");return;}
    setReview({fields,labels:selected.map(id=>units.find(item=>item.unit_id===id)?.display_label??id),revision:rev});
  }
  return <Dialog title={verb+" tracking units"} onClose={onClose}>
    <form onSubmit={async e=>{e.preventDefault();if(!review){await prepare();return;}if(await progressCommand(entry.entry_id,session.id,review.fields,review.revision))onClose();}}>
      {closed&&<p className="notice">This is a historical pass. Its completion status and other passes are retained.</p>}
      <fieldset disabled={!!review||pending||checking}>
        {range&&<label className="field">From unit<select value={first} onChange={e=>setFirst(e.target.value)}>{units.filter(item=>!item.is_extra).map(item=><option key={item.unit_id} value={item.unit_id}>{item.display_label}</option>)}</select></label>}
        {(range||through)&&<label className="field">Through unit<select value={last} onChange={e=>setLast(e.target.value)}>{units.filter(item=>!item.is_extra).map(item=><option key={item.unit_id} value={item.unit_id}>{item.display_label}</option>)}</select></label>}
        {!range&&!through&&<p>{initialIds.length} selected unit(s)</p>}
        <HistoricalDateFields state={date} disabled={!!review||pending}/>
      </fieldset>
      {review&&<div className="notice" role="status"><strong>{verb} {review.labels.length} unit(s) in pass {session.number||1}?</strong><p>{review.labels.join(", ")}</p><p>All changes commit together. Previous events remain in history.</p></div>}
      {error&&<p role="alert" className="danger">{error}</p>}
      <div className="actions"><button type="button" className="btn" onClick={review?()=>setReview(null):onClose}>{review?"Review again":"Cancel"}</button>
        <button type="submit" className="btn primary" disabled={pending||checking}>{review?"Confirm batch change":checking?"Checking range…":"Review batch change"}</button></div>
    </form>
  </Dialog>;
}

function UnitList({entry,session,kind}:{entry:PreviewEntry;session:LocalSession;kind:UnitKind}){
  const {profile,pending,finishPass}=useWorkspace();
  const [search,setSearch]=useState("");
  const [page,setPage]=useState(0);
  const [selected,setSelected]=useState<string[]>([]);
  const [batch,setBatch]=useState<{action:BatchAction;ids:string[]}|null>(null);
  const [edit,setEdit]=useState<Unit|"new"|null>(null);
  const [complete,setComplete]=useState(false);
  const zone=profile?.time_zone??"UTC";
  const units=session.units.filter(item=>item.unit_kind===kind);
  const visible=units.filter(item=>[item.display_label,item.edition,item.unit_class].some(text=>text?.toLowerCase().includes(search.trim().toLowerCase())));
  const pageSize=25;
  const pageIndex=Math.min(page,Math.max(0,Math.ceil(visible.length/pageSize)-1));
  const slice=visible.slice(pageIndex*pageSize,(pageIndex+1)*pageSize);
  const progress=session.details ? kind==="volume"?session.details.volume_progress:session.details.progress : progressFor(entry,kind);
  const open=session.status==="active"||session.status==="paused";
  function toggle(id:string){setSelected(old=>old.includes(id)?old.filter(item=>item!==id):old.length<100?[...old,id]:old);}
  return <>
    <ProgressDisplay progress={progress}/>
    <div className="actions tracking-toolbar">
      <button type="button" className="btn" disabled={pending} onClick={()=>setEdit("new")}>Add private unit</button>
      {open&&session.revision&&<button className="btn" type="button" onClick={()=>setComplete(true)}>Complete session</button>}
      <button type="button" className="btn" disabled={!progress?.resume_unit} onClick={()=>{const index=units.findIndex(item=>item.unit_id===progress?.resume_unit?.unit_id);setSearch("");setPage(Math.floor(Math.max(0,index)/pageSize));}}>Jump to next unit</button>
    </div>
    <label className="field">Search unit labels<input type="search" value={search} onChange={e=>{setSearch(e.target.value);setPage(0);}} placeholder="Search units or editions"/></label>
    <div className="actions tracking-toolbar">
      <button className="btn" type="button" disabled={!selected.length||pending} onClick={()=>setBatch({action:"complete_units",ids:selected})}>Complete selected</button>
      <button className="btn" type="button" disabled={!selected.length||pending} onClick={()=>setBatch({action:"skip_units",ids:selected})}>Skip selected</button>
      <button className="btn" type="button" disabled={!selected.length||pending} onClick={()=>setBatch({action:"clear_units",ids:selected})}>Clear selected</button>
      <button className="btn" type="button" disabled={!units.some(item=>!item.is_extra)||pending} onClick={()=>setBatch({action:"complete_range",ids:[]})}>Log range</button>
      <button className="btn" type="button" disabled={!units.some(item=>!item.is_extra)||pending} onClick={()=>setBatch({action:"clear_range",ids:[]})}>Clear range</button>
      <button className="btn" type="button" disabled={!selected.length} onClick={()=>setSelected([])}>Clear selection ({selected.length})</button>
    </div>
    <div className="unit-checklist">
      {!slice.length&&<p>No matching units. Add a private unit to extend the checklist.</p>}
      {slice.map(item=><div className="unit-row advanced-unit-row" key={item.unit_id}>
        <label className="unit-choice"><input type="checkbox" checked={selected.includes(item.unit_id)} onChange={()=>toggle(item.unit_id)} aria-label={"Select "+kind+" "+item.display_label} disabled={pending||(!selected.includes(item.unit_id)&&selected.length>=100)}/><span>{kind[0].toUpperCase()+kind.slice(1)} {item.display_label}{item.edition?" · "+item.edition:""}{item.is_extra?" · Extra":""}{item.unit_class&&item.unit_class!=="standard"?" · "+item.unit_class:""}</span></label>
        <div><span className={item.state==="completed"?"status completed":"muted"}>{item.state==="completed"?"✓ Completed":item.state==="skipped"?"Skipped":"Unlogged"}</span>
          {item.state==="completed"&&<p className="meta">{displayOccurrence(item.completion_precision,item.completed_at,item.completed_on,zone)}</p>}
          {item.personal_note&&<p className="meta">{item.personal_note}</p>}
        </div>
        <div className="actions">
          <button type="button" className="btn" disabled={pending} onClick={()=>setBatch({action:item.state==="completed"?"clear_units":"complete_units",ids:[item.unit_id]})}>{item.state==="completed"?"Correct":"Log"}</button>
          {!item.is_extra&&item.state!=="completed"&&<button className="btn" type="button" disabled={pending} onClick={()=>setBatch({action:"complete_through",ids:[item.unit_id]})}>Through here</button>}
          {item.private&&<button type="button" className="btn" disabled={pending} onClick={()=>setEdit(item)}>Edit unit</button>}
        </div>
      </div>)}
    </div>
    <div className="actions"><button type="button" className="btn" disabled={pageIndex===0} onClick={()=>setPage(pageIndex-1)}>Previous units</button>
      <span className="meta">{visible.length? pageIndex*pageSize+1:0}–{Math.min((pageIndex+1)*pageSize,visible.length)} of {visible.length}</span>
      <button type="button" className="btn" disabled={(pageIndex+1)*pageSize>=visible.length} onClick={()=>setPage(pageIndex+1)}>Next units</button></div>
    {batch&&<BatchDialog key={session.revision??entry.revision} entry={entry} session={session} units={units} initialIds={batch.ids} action={batch.action} onClose={()=>{setBatch(null);setSelected([]);}}/>}
    {edit&&<UnitEditor key={entry.revision} entry={entry} kind={kind} unit={edit==="new"?undefined:edit} onClose={()=>setEdit(null)}/>}
    {complete&&session.revision&&<Dialog title="Complete this session?" onClose={()=>setComplete(false)}>
      <p>Confirm completion of pass {session.number}. Other sessions and logged dates are preserved.</p><div className="actions"><button className="btn" onClick={()=>setComplete(false)}>Cancel</button><button className="btn primary" disabled={pending} onClick={async()=>{if(await finishPass(session.id,session.revision!))setComplete(false);}}>Confirm session completion</button></div>
    </Dialog>}
  </>;
}
export default function AdvancedTracking({entry}:{entry:PreviewEntry}){
  const [sessionId,setSessionId]=useState(currentSession(entry).id);
  const [kind,setKind]=useState<UnitKind>(mainKind(entry.title));
  const session=entry.sessions.find(item=>item.id===sessionId)??currentSession(entry);
  return <section className="advanced-tracking">
    <label className="field">Tracking session<select value={session.id} onChange={e=>setSessionId(e.target.value)}>{entry.sessions.map(item=><option key={item.id||"first"} value={item.id}>Pass {item.number||1}{item.status?" · "+item.status:" · Not started"}</option>)}</select></label>
    {entry.title.medium==="reading"&&<StatusTabs options={[["chapter","Chapters"],["volume","Volumes"]]} value={kind} onChange={value=>setKind(value as UnitKind)}/>}
    <UnitList key={session.id+":"+kind} entry={entry} session={session} kind={kind}/>
  </section>;
}
