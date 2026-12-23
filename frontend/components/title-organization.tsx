"use client";

import Link from "next/link";
import { useEffect,useState } from "react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import type { PreviewEntry,Title } from "../lib/workspace-model";
import { CreateFranchise } from "./collections";
import { ManualReleaseButton } from "./calendar";
import { SpoilerContent } from "./spoiler";
import { useWorkspace } from "./workspace-state";

type Schema=components["schemas"];
export function TitleOrganization({title,entry}:{title:Title;entry?:PreviewEntry}){
  const {data,organize,pending}=useWorkspace();
  const [target,setTarget]=useState("");
  const [franchise,setFranchise]=useState(false);
  const groups=data?.franchises?.filter(group=>group.title_ids?.includes(title.title_id))??[];
  async function membership(action:"add_collection"|"apply_tag"|"remove_tag",id:string,revision:number){
    if(!entry)return;
    const fields={entries:[{entry_id:entry.entry_id,expected_revision:entry.revision}],action,target_id:id,target_revision:revision};
    if(await organize("title.membership",fields,operation_id=>coreApi.bulk({operation_id,...fields}),"Library organization saved."))setTarget("");
  }
  return <section className="title-organization">
    <h2>Library organization</h2>
    {entry&&<>
      <div className="actions"><label className="field">Add to collection<select aria-label="Add to collection" value={target} onChange={e=>setTarget(e.target.value)}><option value="">Choose collection</option>{data?.collections?.map(item=><option key={item.collection_id} value={item.collection_id}>{item.name}</option>)}</select></label><button className="btn" disabled={!target||pending} onClick={()=>{const collection=data?.collections?.find(item=>item.collection_id===target);if(collection)void membership("add_collection",target,collection.revision);}}>Add to collection</button></div>
      <h3>Private tags</h3>
      <div className="actions">{data?.tags?.map(item=>{const attached=entry.tag_ids?.includes(item.tag_id)??false;return <button key={item.tag_id} className={"btn"+(attached?" selected":"")} aria-pressed={attached} disabled={pending} onClick={()=>void membership(attached?"remove_tag":"apply_tag",item.tag_id,item.revision)}>{attached?"✓ ":""}{item.name}</button>;})}</div>
      <Link className="small" href="/collections">Manage collections and tags →</Link>
    </>}
    <h3>Franchise</h3>
    <SpoilerContent label="related-media information">
      {groups.length?<ul>{groups.map(group=><li key={group.franchise_id}><Link href={"/franchise/"+group.franchise_id}>{group.name}</Link></li>)}</ul>:<p>No private franchise relationship recorded.</p>}
    </SpoilerContent>
    <div className="actions"><button className="btn" onClick={()=>setFranchise(true)}>Create franchise</button><ManualReleaseButton titleId={title.title_id}/></div>
    {franchise&&<CreateFranchise titleId={title.title_id} onClose={()=>setFranchise(false)}/>}
  </section>;
}

export function MetadataAvailability({title}:{title:Title}){
  const {organize,pending}=useWorkspace();
  const [report,setReport]=useState<Schema["MetadataRefreshResult"]|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    const controller=new AbortController();
    coreApi.metadataStatus(title.title_id,controller.signal).then(value=>{if(!controller.signal.aborted){setReport(value);setError("");}}).catch(()=>{if(!controller.signal.aborted)setError("Metadata status is unavailable.");});
    return ()=>controller.abort();
  },[title.title_id,title.revision]);
  return <section className="metadata-availability">
    <h3>Metadata availability</h3>
    <p className="meta">Last provider refresh: {report?.last_refreshed_at?new Date(report.last_refreshed_at).toLocaleString():"Never verified"} · {title.source_attribution??"Manual catalogue"}</p>
    {report&&<><p>{report.status==="manual_title"?"This is a private manual title. Live metadata refresh is unavailable.":"Provider refresh is disabled pending authorization."}</p>
      {!!report.missing_fields.length&&<p className="meta">Unavailable fields: {report.missing_fields.map(field=>field.replaceAll("_"," ")).join(", ")}</p>}
      {report.metadata_mismatch&&<p className="notice">The declared total differs from recorded progress. Historical units are retained.</p>}</>}
    {error&&<p role="alert">{error}</p>}
    <button type="button" className="btn" disabled={pending} onClick={()=>void organize("metadata.refresh",[title.title_id,title.revision],async operation_id=>{const result=await coreApi.refreshMetadata(title.title_id,{operation_id,expected_revision:title.revision});setReport(result);setError("");},"Refresh unavailable. Metadata and personal history were retained.")}>Check metadata refresh</button>
  </section>;
}
