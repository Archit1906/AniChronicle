"use client";

import Link from "next/link";
import { useEffect,useState } from "react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import { contentVisible, kindLabel } from "../lib/workspace-model";
import { Dialog, EmptyState, PageHeading, SelectField } from "./ui";
import { useWorkspace } from "./workspace-state";
import { displayOccurrence } from "./advanced-tracking";

type Schema=components["schemas"];
type Release=Schema["Page_Release_"]["items"][number];
type Schedule=Omit<Schema["ReleasePatch"],"operation_id"|"expected_revision">;
const iso=(date:Date)=>date.toISOString().slice(0,10);
const utc=(day:string)=>new Date(day+"T00:00:00Z");
function localDay(zone:string){
  const parts=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(item=>[item.type,item.value]));
  return parts.year+"-"+parts.month+"-"+parts.day;
}
function addDays(day:string,n:number){const date=utc(day);date.setUTCDate(date.getUTCDate()+n);return iso(date);}
function monthStart(day:string){return day.slice(0,7)+"-01";}
function shiftMonth(day:string,n:number){const date=utc(monthStart(day));date.setUTCMonth(date.getUTCMonth()+n);return iso(date);}
function releaseLabel(item:Release){return item.certainty[0].toUpperCase()+item.certainty.slice(1)+" · "+item.release_state+" · Manual";}

function ReleaseEditor({item,onClose,titleId}:{item?:Release;onClose:()=>void;titleId?:string}){
  const {data,profile,organize,pending}=useWorkspace();
  const [title,setTitle]=useState(item?.title.title_id??titleId??"");
  const [label,setLabel]=useState(item?.unit_label??"");
  const [certainty,setCertainty]=useState<Schedule["certainty"]>(item?.certainty??"unknown");
  const [precision,setPrecision]=useState<"date"|"instant">(item?.release_at?"instant":"date");
  const [date,setDate]=useState(item?.release_at??item?.release_on??"");
  const [state,setState]=useState<Schedule["release_state"]>(item?.release_state??"scheduled");
  const [error,setError]=useState("");
  return <Dialog title={item?"Edit manual release":"Add manual release"} onClose={onClose}>
    <form onSubmit={async e=>{
      e.preventDefault();const known=certainty!=="unknown";
      if(!title||known&&(!date||precision==="instant"&&(!/T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(date)||!Number.isFinite(Date.parse(date)))||precision==="date"&&!/^\d{4}-\d{2}-\d{2}$/.test(date))){setError("Choose a title and a valid date or timestamp with an explicit offset.");return;}
      const fields:Schedule={unit_label:label.trim()||null,certainty,release_at:known&&precision==="instant"?date:null,release_on:known&&precision==="date"?date:null,release_state:item?state:"scheduled"};
      if(await organize(item?"release.patch":"release.create",[item?.release_id,item?.revision,title,fields],
        operation_id=>item?coreApi.patchRelease(item.release_id,{operation_id,expected_revision:item.revision??1,...fields}):coreApi.createRelease({operation_id,title_id:title,...fields}),"Manual release saved."))onClose();
    }}>
      <label className="field">Title<select aria-label="Title" value={title} required disabled={!!item} onChange={e=>setTitle(e.target.value)}><option value="">Choose title</option>{data?.titles.filter(t=>contentVisible(t,profile?.preferences?.mature_filter)||t.title_id===title).map(t=><option key={t.title_id} value={t.title_id}>{t.display_title}</option>)}</select></label>
      <label className="field">Episode or chapter label (optional)<input value={label} maxLength={100} onChange={e=>setLabel(e.target.value)}/></label>
      <label className="field">Date certainty<select aria-label="Date certainty" value={certainty} onChange={e=>setCertainty(e.target.value as typeof certainty)}><option value="unknown">Unknown date</option><option value="tentative">Tentative (manual)</option><option value="confirmed">Confirmed by you (manual)</option></select></label>
      {certainty!=="unknown"&&<><label className="field">Time precision<select aria-label="Time precision" value={precision} onChange={e=>{setPrecision(e.target.value as typeof precision);setDate("");}}><option value="date">Calendar date</option><option value="instant">Exact time with offset</option></select></label><label className="field">Scheduled date{precision==="date"?<input type="date" required value={date} onChange={e=>setDate(e.target.value)}/>:<input required value={date} onChange={e=>setDate(e.target.value)} placeholder="2027-01-10T20:00:00+05:30"/>}</label></>}
      {item&&<label className="field">Schedule status<select aria-label="Schedule status" value={state} onChange={e=>setState(e.target.value as typeof state)}><option value="scheduled">Scheduled</option><option value="rescheduled">Rescheduled</option><option value="cancelled">Cancelled</option></select></label>}
      <p className="meta">Manual schedule in {profile?.time_zone??"UTC"}. A scheduled date does not establish that a unit is available.</p>
      {error&&<p role="alert" className="danger">{error}</p>}
      <div className="actions"><button type="button" className="btn" onClick={onClose}>Cancel</button><button type="submit" className="btn primary" disabled={pending}>Save release</button></div>
    </form>
  </Dialog>;
}
export function ManualReleaseButton({titleId}:{titleId?:string}){
  const [open,setOpen]=useState(false);
  return <><button className="btn" onClick={()=>setOpen(true)}>Add manual release</button>{open&&<ReleaseEditor titleId={titleId} onClose={()=>setOpen(false)}/>}</>;
}

function useReleases(query:Record<string,string|boolean>,revision:unknown){
  const [events,setEvents]=useState<Release[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [attempt,setAttempt]=useState(0);
  const key=JSON.stringify(query);
  useEffect(()=>{
    const controller=new AbortController();
    async function fetchEvents(){
      setLoading(true);setError("");
      try{
        const result:Release[]=[];let cursor:string|null=null;
        do{
          const page:Schema["Page_Release_"]=await coreApi.releases({...JSON.parse(key),cursor,limit:100},controller.signal);
          result.push(...page.items);
          if(result.length>10000||page.next_cursor!==null&&page.next_cursor===cursor)throw Error("pagination limit");
          cursor=page.next_cursor;
        }while(cursor);
        if(!controller.signal.aborted){setEvents(result);setLoading(false);}
      }catch{if(!controller.signal.aborted){setEvents([]);setError("Release schedule unavailable.");setLoading(false);}}
    }
    const timer=setTimeout(()=>void fetchEvents(),0);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[key,revision,attempt]);
  return {events,loading,error,retry:()=>setAttempt(n=>n+1)};
}

export function UpcomingReleases(){
  const {profile,data}=useWorkspace();
  const today=localDay(profile?.time_zone??"UTC");
  const {events,loading,error,retry}=useReleases({from_date:today,to_date:addDays(today,30),tracked_only:true,include_unknown:false},data);
  const visible=events.filter(item=>item.release_state!=="cancelled"&&contentVisible(item.title,profile?.preferences?.mature_filter)).slice(0,5);
  if(loading)return <p role="status">Loading release schedule…</p>;
  if(error)return <p className="notice">{error} <button className="btn" onClick={retry}>Retry</button></p>;
  return <>{visible.length?<div className="list-box">{visible.map(item=><article className="unit-row" key={item.release_id}><div><Link href={"/title/"+item.title.title_id}>{item.title.display_title}</Link><p className="meta">{item.unit_label??"Release"} · {item.local_date} · {releaseLabel(item)}</p></div></article>)}</div>:<p className="muted">No upcoming manual releases for tracked titles.</p>}<Link className="small" href="/calendar">Open calendar →</Link></>;
}

export default function Calendar(){
  const {profile,data}=useWorkspace();
  const zone=profile?.time_zone??"UTC";
  const today=localDay(zone);
  const [anchor,setAnchor]=useState(today);
  const [mode,setMode]=useState<"month"|"week">("month");
  const [medium,setMedium]=useState("");
  const [tracked,setTracked]=useState(false);
  const [selected,setSelected]=useState<Release|null>(null);
  const [editing,setEditing]=useState<Release|"new"|null>(null);
  const start=mode==="month"?monthStart(anchor):addDays(anchor,-((utc(anchor).getUTCDay()+6)%7));
  const end=mode==="month"?addDays(shiftMonth(start,1),-1):addDays(start,6);
  const {events,loading,error,retry}=useReleases({from_date:start,to_date:end,medium,tracked_only:tracked,include_unknown:true},data);
  const shown=events.filter(item=>contentVisible(item.title,profile?.preferences?.mature_filter));
  const grouped=new Map<string,Release[]>();
  for(const item of shown){const day=item.local_date??"unknown";grouped.set(day,[...(grouped.get(day)??[]),item]);}
  const days=Array.from({length:Math.round((utc(end).getTime()-utc(start).getTime())/86400000)+1},(_,index)=>addDays(start,index));
  const before=mode==="month"?(utc(start).getUTCDay()+6)%7:0;
  const heading=mode==="month"?new Intl.DateTimeFormat("en-GB",{month:"long",year:"numeric",timeZone:"UTC"}).format(utc(start)):start+" – "+end;
  function change(direction:number){setAnchor(mode==="month"?shiftMonth(anchor,direction):addDays(anchor,direction*7));}
  function releaseButton(item:Release){return <button key={item.release_id} className="calendar-event" onClick={()=>setSelected(item)}><strong>{item.title.display_title}</strong><span className="meta">{item.unit_label??"Release"} · {releaseLabel(item)}</span></button>;}
  return <>
    <PageHeading title="Release calendar" subtitle={"Manually recorded schedules · "+zone} action={<button className="btn primary" onClick={()=>setEditing("new")}>Add manual release</button>}/>
    <div className="filters"><SelectField label="Calendar media type" value={medium} onChange={setMedium} options={[["","All media"],["anime","Anime"],["reading","Reading"]]}/><label className="settings-row">Tracked titles only<input type="checkbox" checked={tracked} onChange={e=>setTracked(e.target.checked)}/></label><SelectField label="Calendar view" value={mode} onChange={value=>setMode(value as typeof mode)} options={[["month","Month"],["week","Week agenda"]]}/></div>
    <div className="section-title"><button className="btn" aria-label="Previous period" onClick={()=>change(-1)}>Previous</button><h2>{heading}</h2><div className="actions"><button className="btn" onClick={()=>setAnchor(today)}>Today</button><button className="btn" aria-label="Next period" onClick={()=>change(1)}>Next</button></div></div>
    {loading&&<p role="status">Loading calendar…</p>}
    {error&&<div role="alert" className="notice">{error}<button className="btn" onClick={retry}>Retry</button></div>}
    {mode==="month"?<div className="calendar-grid">{["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map(day=><div className="calendar-heading" key={day}>{day}</div>)}{Array.from({length:before},(_,index)=><div key={"blank"+index} className="calendar-blank"/>)}{days.map(day=><section className={"calendar-day"+(day===today?" today":"")} key={day} aria-label={day}><span>{Number(day.slice(8))}</span>{(grouped.get(day)??[]).map(item=>releaseButton(item))}</section>)}</div>:<div className="list-box">{days.map(day=><section className="calendar-agenda" key={day}><h3>{day}</h3>{(grouped.get(day)??[]).length?(grouped.get(day)??[]).map(releaseButton):<p className="meta">No scheduled release.</p>}</section>)}</div>}
    <div className="section-title"><h2>Unknown release dates</h2></div>
    {(grouped.get("unknown")??[]).length?<div className="list-box">{(grouped.get("unknown")??[]).map(releaseButton)}</div>:<p className="muted">No manually recorded unknown dates.</p>}
    {!loading&&!shown.length&&!error&&<EmptyState title="No release schedules for this period">External release metadata is unavailable. Add a manual schedule when you have a reliable date.</EmptyState>}
    {selected&&<Dialog title="Manual release details" onClose={()=>setSelected(null)}><h3>{selected.title.display_title}</h3><p>{kindLabel(selected.title)} · {selected.unit_label??"Release"}</p><p>{releaseLabel(selected)}</p><p>{displayOccurrence(selected.release_at?"instant":selected.release_on?"date":"unknown",selected.release_at,selected.release_on,zone)}</p>
      {(selected.previous_at||selected.previous_on)&&<p className="meta">Previously scheduled: {displayOccurrence(selected.previous_at?"instant":"date",selected.previous_at,selected.previous_on,zone)}</p>}
      <div className="actions"><Link className="btn" href={"/title/"+selected.title.title_id}>Open title</Link><button className="btn primary" onClick={()=>{setEditing(selected);setSelected(null);}}>Edit release</button></div></Dialog>}
    {editing&&<ReleaseEditor item={editing==="new"?undefined:editing} onClose={()=>setEditing(null)}/>}
  </>;
}
