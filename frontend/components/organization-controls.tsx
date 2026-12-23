"use client";

import { useState } from "react";
import { Heart } from "lucide-react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import type { PreviewEntry } from "../lib/workspace-model";
import { Dialog } from "./ui";
import { useWorkspace } from "./workspace-state";

type Schema=components["schemas"];
type BulkAction=Schema["BulkLibraryCommand"]["action"];

export function FavoriteToggle({entry}:{entry:PreviewEntry}){
  const {edit,pending}=useWorkspace();
  return <button type="button" className={"btn favorite-toggle"+(entry.favorite?" selected":"")} aria-pressed={!!entry.favorite}
    aria-label={(entry.favorite?"Remove favorite: ":"Favorite: ")+entry.title.display_title}
    disabled={pending} onClick={()=>void edit(entry.entry_id,{favorite:!entry.favorite})}>
    <Heart size={16} fill={entry.favorite?"currentColor":"none"} aria-hidden="true"/>{entry.favorite?"Favorited":"Favorite"}
  </button>;
}
export function SelectionCheckbox({entry,checked,onChange,disabled}:{entry:PreviewEntry;checked:boolean;onChange:()=>void;disabled?:boolean}){
  return <label className="entry-select"><input type="checkbox" checked={checked} onChange={onChange} disabled={disabled} aria-label={"Select "+entry.title.display_title}/><span>Select</span></label>;
}

export function BulkActions({entries,onDone}:{entries:PreviewEntry[];onDone:()=>void}){
  const {data,organize,pending,notify}=useWorkspace();
  const [action,setAction]=useState<BulkAction>("status");
  const [status,setStatus]=useState<Schema["BulkLibraryCommand"]["status"]>("active");
  const [favorite,setFavorite]=useState(true);
  const [target,setTarget]=useState("");
  const [review,setReview]=useState<Omit<Schema["BulkLibraryCommand"],"operation_id">|null>(null);
  const [error,setError]=useState("");
  const targetItems=action.endsWith("collection") ? (data?.collections??[]).map(item=>({id:item.collection_id,label:item.name,revision:item.revision}))
      : (data?.tags??[]).map(item=>({id:item.tag_id,label:item.name,revision:item.revision}));
  const membership=!["status","favorite"].includes(action);
  async function save(){
    if(!review)return;
    let summary="";
    const ok=await organize("library.bulk",review,async operation_id=>{
      const result=await coreApi.bulk({...review,operation_id});
      summary=String(result.affected)+" updated, "+String(result.unchanged)+" already unchanged.";
    },"Library selection saved.",()=>{if(summary)notify(summary);});
    if(ok){setReview(null);onDone();}
  }
  return <div className="detail-card bulk-actions">
    <strong>{entries.length} selected</strong>
    <div className="actions">
      <label className="field">Bulk action<select aria-label="Bulk action" value={action} onChange={e=>{setAction(e.target.value as BulkAction);setTarget("");setError("");}}>
        <option value="status">Change status</option><option value="favorite">Set favorites</option>
        <option value="add_collection">Add to collection</option><option value="remove_collection">Remove from collection</option>
        <option value="apply_tag">Apply tag</option><option value="remove_tag">Remove tag</option>
      </select></label>
      {action==="status"&&<label className="field">New status<select aria-label="New status" value={status??"active"} onChange={e=>setStatus(e.target.value as typeof status)}>
        <option value="planned">Planned</option><option value="active">Watching / Reading</option><option value="completed">Completed</option><option value="on_hold">On hold</option><option value="dropped">Dropped</option>
      </select></label>}
      {action==="favorite"&&<label className="field">Favorite state<select aria-label="Favorite state" value={favorite?"yes":"no"} onChange={e=>setFavorite(e.target.value==="yes")}><option value="yes">Mark favorite</option><option value="no">Remove favorite</option></select></label>}
      {membership&&<label className="field">Target<select aria-label="Target" value={target} onChange={e=>setTarget(e.target.value)}><option value="">Choose {action.endsWith("collection")?"collection":"tag"}</option>{targetItems.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}</select></label>}
      <button className="btn primary" type="button" disabled={pending||!entries.length} onClick={()=>{
        const selected=targetItems.find(item=>item.id===target);
        if(membership&&!selected){setError("Choose a collection or tag. Create one from Collections first.");return;}
        setError("");setReview({entries:entries.map(item=>({entry_id:item.entry_id,expected_revision:item.revision})),action,
          status:action==="status"?status:undefined,favorite:action==="favorite"?favorite:undefined,
          target_id:membership?selected?.id:undefined,target_revision:membership?selected?.revision:undefined});
      }}>Review selection</button>
      <button className="btn" type="button" onClick={onDone}>Clear selection</button>
    </div>
    {error&&<p className="danger" role="alert">{error}</p>}
    {review&&<Dialog title="Confirm library batch" onClose={()=>setReview(null)}>
      <p>{review.entries.length} titles will be checked. All changes commit together; if a revision has changed the batch is rejected for review.</p>
      <p>{action.replaceAll("_"," ")}{action==="status"?" · "+status:action==="favorite"?(favorite?" · Mark":" · Remove"):membership?" · "+targetItems.find(item=>item.id===target)?.label:""}</p>
      <ul className="batch-preview">{entries.map(item=><li key={item.entry_id}>{item.title.display_title}</li>)}</ul>
      <div className="actions"><button className="btn" onClick={()=>setReview(null)}>Cancel</button><button className="btn primary" disabled={pending} onClick={()=>void save()}>Confirm batch</button></div>
    </Dialog>}
  </div>;
}
