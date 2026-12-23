"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import { contentVisible, kindLabel, statusLabel } from "../lib/workspace-model";
import { ButtonLink, Dialog, EmptyState, PageHeading, ProgressDisplay } from "./ui";
import { FavoriteToggle } from "./organization-controls";
import { SpoilerContent } from "./spoiler";
import { useWorkspace } from "./workspace-state";

type Schema=components["schemas"];
type Relation=Schema["Relation"];
const relationTypes=["previous_season","next_season","prequel","sequel","side_story","spin_off","special","movie","adaptation","alternative_version","related"] as const;
const label=(value:string)=>value.replaceAll("_"," ");
export default function FranchiseDetail({id}:{id:string}){
  const {data,profile,organize,pending}=useWorkspace();
  const [group,setGroup]=useState<Schema["Franchise"]|null>(null);
  const [loading,setLoading]=useState(true);
  const [attempt,setAttempt]=useState(0);
  const [linking,setLinking]=useState(false);
  const [rename,setRename]=useState(false);
  const [name,setName]=useState("");
  const [from,setFrom]=useState("");
  const [to,setTo]=useState("");
  const [relationType,setRelationType]=useState<Schema["RelationCreate"]["relation_type"]>("related");
  const [editing,setEditing]=useState<Relation|null>(null);
  const [removal,setRemoval]=useState<{id:string;type:"relation"|"title";label:string}|null>(null);
  useEffect(()=>{
    const controller=new AbortController();
    const timer=setTimeout(()=>{setLoading(true);coreApi.franchise(id,controller.signal).then(result=>{
      if(!controller.signal.aborted){setGroup(result);setLoading(false);}
    }).catch(()=>{if(!controller.signal.aborted){setGroup(null);setLoading(false);}});},0);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[id,data,attempt]);
  if(!group)return <><PageHeading title="Franchise"/>{loading?<p role="status">Loading franchise…</p>:<EmptyState title="Franchise unavailable" action={<button className="btn" onClick={()=>setAttempt(n=>n+1)}>Retry</button>}>The private group is unavailable.</EmptyState>}<ButtonLink href="/collections">Back to collections</ButtonLink></>;
  const titles=group.titles.filter(item=>contentVisible(item,profile?.preferences?.mature_filter));
  const getTitle=(tid:string)=>titles.find(item=>item.title_id===tid)?.display_title??"Filtered or unavailable title";
  const tracking=new Map(group.tracking?.map(item=>[item.title_id,item])??[]);
  const stats=(kind:"episode"|"chapter"|"volume")=>{
    const relevant=titles.filter(item=>kind==="episode"?item.medium==="anime":item.medium==="reading");
    const known=relevant.filter(item=>(kind==="episode"?item.episode_total:kind==="chapter"?item.chapter_total:item.volume_total)!=null);
    const sum=known.reduce((n,item)=>n+(kind==="episode"?item.episode_total??0:kind==="chapter"?item.chapter_total??0:item.volume_total??0),0);
    const completed=known.reduce((n,item)=>{const progress=kind==="volume"?tracking.get(item.title_id)?.volume_progress:tracking.get(item.title_id)?.progress;return n+(progress&&!progress.metadata_mismatch?Math.min(progress.completed_canonical,progress.expected_total??0):0);},0);
    const mismatched=known.filter(item=>{const progress=kind==="volume"?tracking.get(item.title_id)?.volume_progress:tracking.get(item.title_id)?.progress;return progress?.metadata_mismatch;}).length;
    return {known:known.length,sum,completed,unknown:relevant.length-known.length,mismatched};
  };
  return <>
    <Link href="/collections">← Collections</Link>
    <PageHeading title={group.name} subtitle="Private manual franchise" action={<div className="actions"><button className="btn" onClick={()=>{setName(group.name);setRename(true);}}>Rename</button><button className="btn primary" onClick={()=>{setFrom(group.titles[0]?.title_id??"");setTo("");setRelationType("related");setLinking(true);}}>Link related title</button></div>}/>
    <SpoilerContent label="related titles">
      <div className="stats">{(["episode","chapter","volume"] as const).map(kind=>{const value=stats(kind);return <div className="stat" key={kind}><div>{kind[0].toUpperCase()+kind.slice(1)} progress<strong>{value.known&&!value.mismatched?value.completed+" / "+value.sum:"Unknown"}</strong><p className="meta">{value.unknown} titles with unknown total{value.mismatched?" · Total discrepancy":""}</p></div></div>;})}</div>
      <div className="section-title"><h2>Titles</h2></div>
      <div className="list-box">{titles.map(title=>{
        const entry=data?.entries.find(item=>item.title.title_id===title.title_id);
        const state=tracking.get(title.title_id);
        return <article className="unit-row" key={title.title_id}><div><h3><Link href={"/title/"+title.title_id}>{title.display_title}</Link></h3><p className="meta">{kindLabel(title)} · {entry?statusLabel(entry):state?.status??"Not in library"}</p>
          <p>{title.medium==="anime"?(title.episode_total??"Unknown")+" episodes":(title.chapter_total??"Unknown")+" chapters"}</p>
          {state?.progress&&<ProgressDisplay progress={state.progress}/>}
          {title.medium==="reading"&&<p className="meta">{title.volume_total??"Unknown"} volumes</p>}
          {state?.volume_progress&&<ProgressDisplay progress={state.volume_progress}/>}</div>
          <div className="actions">{entry&&<FavoriteToggle entry={entry}/>}<button className="btn" onClick={()=>setRemoval({id:title.title_id,type:"title",label:title.display_title})}>Unlink title</button></div></article>;
      })}</div>
      <div className="section-title"><h2>Relationships</h2></div>
      {group.relations.length?<div className="list-box">{group.relations.map(item=><article key={item.relation_id} className="unit-row">
        <div><strong>{getTitle(item.from_title_id)} → {getTitle(item.to_title_id)}</strong><p>{label(item.relation_type)} · {item.verified?"Verified provider":item.provenance??"Manual"}</p></div>
        <div className="actions"><button className="btn" onClick={()=>{setEditing(item);setRelationType(item.relation_type);}}>Correct relationship</button><button className="btn" onClick={()=>item.relation_id&&setRemoval({id:item.relation_id,type:"relation",label:label(item.relation_type)})}>Remove relationship</button></div></article>)}</div>:<p className="muted">No relationships have been added.</p>}
    </SpoilerContent>
    <p className="notice">Manual relationships describe the selected connection only. No watch order or adaptation-unit mapping is inferred.</p>
    {linking&&<Dialog title="Link related titles" onClose={()=>setLinking(false)}>
      <form onSubmit={async e=>{e.preventDefault();const fields={expected_revision:group.revision??1,from_title_id:from,to_title_id:to,relation_type:relationType};
        if(await organize("franchise.link",[id,fields],operation_id=>coreApi.addRelation(id,{operation_id,...fields}),"Relationship saved."))setLinking(false);}}>
        <label className="field">From title<select aria-label="From title" required value={from} onChange={e=>setFrom(e.target.value)}><option value="">Choose title</option>{data?.titles.filter(item=>contentVisible(item,profile?.preferences?.mature_filter)).map(item=><option key={item.title_id} value={item.title_id}>{item.display_title}</option>)}</select></label>
        <label className="field">Related title<select aria-label="Related title" required value={to} onChange={e=>setTo(e.target.value)}><option value="">Choose title</option>{data?.titles.filter(item=>item.title_id!==from&&contentVisible(item,profile?.preferences?.mature_filter)).map(item=><option key={item.title_id} value={item.title_id}>{item.display_title}</option>)}</select></label>
        <label className="field">Relationship type<select aria-label="Relationship type" value={relationType} onChange={e=>setRelationType(e.target.value as typeof relationType)}>{relationTypes.map(value=><option key={value} value={value}>{label(value)}</option>)}</select></label>
        <p>Save a private manual assertion: {getTitle(from)} → {label(relationType)} → {data?.titles.find(item=>item.title_id===to)?.display_title??"Related title"}.</p>
        <div className="actions"><button className="btn" type="button" onClick={()=>setLinking(false)}>Cancel</button><button className="btn primary" disabled={pending||loading||!from||!to||from===to}>Confirm link</button></div>
      </form>
    </Dialog>}
    {rename&&<Dialog title="Rename franchise" onClose={()=>setRename(false)}><form onSubmit={async e=>{e.preventDefault();const fields={name,expected_revision:group.revision??1};if(await organize("franchise.rename",[id,fields],operation_id=>coreApi.renameFranchise(id,{operation_id,...fields}),"Franchise renamed."))setRename(false);}}><label className="field">Franchise name<input required value={name} maxLength={100} onChange={e=>setName(e.target.value)}/></label><button className="btn primary" disabled={pending}>Save name</button></form></Dialog>}
    {editing&&<Dialog title="Correct relationship" onClose={()=>setEditing(null)}><p>Replace the manual relationship between {getTitle(editing.from_title_id)} and {getTitle(editing.to_title_id)}. Tracking records stay separate.</p><form onSubmit={async e=>{e.preventDefault();if(!editing.relation_id)return;const fields={relationship_type:relationType,expected_revision:group.revision??1};if(await organize("franchise.correct",[id,editing.relation_id,fields],operation_id=>coreApi.patchRelation(id,editing.relation_id!,{operation_id,relation_type:relationType,expected_revision:fields.expected_revision}),"Relationship corrected."))setEditing(null);}}>
      <label className="field">Relationship type<select aria-label="Relationship type" value={relationType} onChange={e=>setRelationType(e.target.value as typeof relationType)}>{relationTypes.map(value=><option value={value} key={value}>{label(value)}</option>)}</select></label><button className="btn primary" disabled={pending}>Confirm correction</button></form></Dialog>}
    {removal&&<Dialog title="Remove private relationship?" onClose={()=>setRemoval(null)}><p>{removal.label} will be unlinked. Related titles, library entries and tracking history remain.</p><div className="actions"><button className="btn" onClick={()=>setRemoval(null)}>Cancel</button><button className="btn danger" disabled={pending} onClick={async()=>{const fields={expected_revision:group.revision??1};if(await organize("franchise.unlink",[id,removal,fields],operation_id=>removal.type==="title"?coreApi.removeFranchiseTitle(id,removal.id,{operation_id,...fields}):coreApi.deleteRelation(id,removal.id,{operation_id,...fields}),"Private relationship removed."))setRemoval(null);}}>Confirm unlink</button></div></Dialog>}
  </>;
}
