"use client";

import { useEffect, useRef, useState } from "react";
import { coreApi } from "../lib/api-client";
import { contentVisible, type Activity } from "../lib/workspace-model";
import { ActivityRows } from "./dashboard";
import { useWorkspace } from "./workspace-state";
import { EmptyState } from "./ui";

type Filters={medium:string;title_id:string;session_id:string;action:string;from_date:string;to_date:string;unknown_date:boolean};
function initial(titleId?:string):Filters{return {medium:"",title_id:titleId??"",session_id:"",action:"",from_date:"",to_date:"",unknown_date:false};}
export default function ActivityTimeline({titleId}:{titleId?:string}){
  const {data,profile}=useWorkspace();
  const [filters,setFilters]=useState(()=>initial(titleId));
  const [applied,setApplied]=useState(()=>initial(titleId));
  const [events,setEvents]=useState<Activity[]>([]);
  const [cursor,setCursor]=useState<string|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [attempt,setAttempt]=useState(0);
  const request = useRef<AbortController|null>(null);
  useEffect(()=>{
    request.current?.abort();
    const controller=new AbortController();
    request.current=controller;
    const timer=setTimeout(()=>{
      setLoading(true);setError("");setCursor(null);setEvents([]);
      coreApi.activity({...applied,limit:25},controller.signal).then(page=>{
        if(controller.signal.aborted)return;
        setEvents(page.items);setCursor(page.next_cursor);setLoading(false);
      }).catch(()=>{if(!controller.signal.aborted){setError("Activity history is unavailable. Retry the query.");setLoading(false);}});
    },0);
    return ()=>{clearTimeout(timer);controller.abort();request.current?.abort();};
  },[applied,data,attempt]);
  async function more(){
    if(!cursor||loading)return;
    const controller=new AbortController();
    request.current=controller;
    setLoading(true);
    try{const page=await coreApi.activity({...applied,cursor,limit:25},controller.signal);if(controller.signal.aborted)return;setEvents(old=>[...old,...page.items.filter(item=>!old.some(event=>event.event_id===item.event_id))]);setCursor(page.next_cursor);}
    catch{if(!controller.signal.aborted)setError("More events could not be loaded. Retry the query.");}
    finally{if(!controller.signal.aborted)setLoading(false);}
  }
  const groups=new Map<string,Activity[]>();
  for(const item of events.filter(item=>contentVisible(item.title,profile?.preferences?.mature_filter))){const day=item.local_date??"Unknown Date";groups.set(day,[...(groups.get(day)??[]),item]);}
  const days=[...groups.keys()].sort((a,b)=>a==="Unknown Date"?1:b==="Unknown Date"?-1:b.localeCompare(a));
  const sessions=data?.entries.filter(entry=>!filters.title_id||entry.title.title_id===filters.title_id).flatMap(entry=>entry.sessions.filter(session=>session.id).map(session=>({id:session.id,label:entry.title.display_title+" · Pass "+session.number})))??[];
  return <div className="activity-timeline">
    <form className="activity-filters" onSubmit={e=>{e.preventDefault();setApplied({...filters});}}>
      {!titleId&&<><label className="field">Media type<select aria-label="Media type" value={filters.medium} onChange={e=>setFilters({...filters,medium:e.target.value})}><option value="">All media</option><option value="anime">Anime</option><option value="reading">Reading</option></select></label>
      <label className="field">Title<select aria-label="Title" value={filters.title_id} onChange={e=>setFilters({...filters,title_id:e.target.value,session_id:""})}><option value="">All titles</option>{data?.titles.map(item=><option key={item.title_id} value={item.title_id}>{item.display_title}</option>)}</select></label></>}
      <label className="field">Session<select aria-label="Session" value={filters.session_id} onChange={e=>setFilters({...filters,session_id:e.target.value})}><option value="">All sessions</option>{sessions.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
      <label className="field">Activity type<select aria-label="Activity type" value={filters.action} onChange={e=>setFilters({...filters,action:e.target.value})}><option value="">All actions</option>{["complete","skip","clear","correct","undo"].map(action=><option key={action} value={action}>{action}</option>)}</select></label>
      <label className="field">From date<input type="date" disabled={filters.unknown_date} value={filters.from_date} onChange={e=>setFilters({...filters,from_date:e.target.value})}/></label>
      <label className="field">To date<input type="date" disabled={filters.unknown_date} value={filters.to_date} onChange={e=>setFilters({...filters,to_date:e.target.value})}/></label>
      <label className="settings-row">Unknown dates only<input type="checkbox" checked={filters.unknown_date} onChange={e=>setFilters({...filters,unknown_date:e.target.checked,from_date:"",to_date:""})}/></label>
      <div className="actions"><button className="btn primary" type="submit" disabled={loading}>Apply filters</button><button className="btn" type="button" onClick={()=>{const next=initial(titleId);setFilters(next);setApplied(next);}}>Reset</button></div>
    </form>
    {error&&<div role="alert" className="notice">{error} <button className="btn" onClick={()=>setAttempt(n=>n+1)}>Retry</button></div>}
    {days.map(day=><section key={day} className="activity-group"><h3>{day}</h3><ActivityRows events={groups.get(day)!} detailed/></section>)}
    {loading&&<p role="status">Loading activity…</p>}
    {!loading&&!error&&!events.length&&<EmptyState title="No recorded activity">Log units or adjust the filters.</EmptyState>}
    {cursor&&<button type="button" className="btn" disabled={loading} onClick={()=>void more()}>Load more activity</button>}
  </div>;
}
