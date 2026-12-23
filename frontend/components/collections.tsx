"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Folder, Heart, Tags, Network } from "lucide-react";
import { coreApi } from "../lib/api-client";
import type { components } from "../lib/contracts/foundation.generated";
import { contentVisible, kindLabel, type PreviewEntry } from "../lib/workspace-model";
import { PreviewBoundary, useWorkspace } from "./workspace-state";
import { ButtonLink, Dialog, EmptyState, PageHeading, Poster, ProgressDisplay, SearchField, SelectField, StatusLabel } from "./ui";
import { FavoriteToggle } from "./organization-controls";

type Schema=components["schemas"];
type Named={id:string;name:string;revision:number;description?:string|null};

function NamedEditor({kind,item,onClose}:{kind:"collection"|"tag";item?:Named;onClose:()=>void}){
  const {organize,pending}=useWorkspace();
  const [name,setName]=useState(item?.name??"");
  const [description,setDescription]=useState(item?.description??"");
  return <Dialog title={item?"Edit "+kind:"Create "+kind} onClose={onClose}>
    <form onSubmit={async e=>{
      e.preventDefault();
      const fields={name:name.trim(),description:description.trim()||null};
      if(!fields.name)return;
      const ok=await organize(kind+(item?".patch":".create"),[item?.id,item?.revision,fields],operation_id=>{
        if(kind==="collection")return item?coreApi.patchCollection(item.id,{operation_id,expected_revision:item.revision,...fields}):coreApi.createCollection({operation_id,...fields});
        return item?coreApi.patchTag(item.id,{operation_id,expected_revision:item.revision,name:fields.name}):coreApi.createTag({operation_id,name:fields.name});
      },item?"Changes saved.":kind==="collection"?"Collection created.":"Tag created.");
      if(ok)onClose();
    }}>
      <label className="field">Name<input required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>
      {kind==="collection"&&<label className="field">Description<textarea maxLength={10000} value={description} onChange={e=>setDescription(e.target.value)}/></label>}
      <div className="actions"><button className="btn" type="button" onClick={onClose}>Cancel</button><button className="btn primary" type="submit" disabled={pending}>{item?"Save changes":"Create "+kind}</button></div>
    </form>
  </Dialog>;
}
function DeleteNamed({kind,item,onClose,after}:{kind:"collection"|"tag";item:Named;onClose:()=>void;after?:()=>void}){
  const {organize,pending}=useWorkspace();
  return <Dialog title={"Delete "+kind+"?"} onClose={onClose}>
    <p>Delete {item.name} and its memberships? Your library entries, ratings and tracking history are kept.</p>
    <div className="actions"><button className="btn" onClick={onClose}>Cancel</button><button className="btn danger" disabled={pending} onClick={async()=>{
      if(await organize(kind+".delete",[item.id,item.revision],operation_id=>kind==="collection"?coreApi.deleteCollection(item.id,{operation_id,expected_revision:item.revision}):coreApi.deleteTag(item.id,{operation_id,expected_revision:item.revision}),"Private "+kind+" deleted.",after))onClose();
    }}>Confirm delete {kind}</button></div>
  </Dialog>;
}
export default function Collections(){
  const {data}=useWorkspace();
  const [query,setQuery]=useState("");
  const [editor,setEditor]=useState<{kind:"collection"|"tag";item?:Named}|null>(null);
  const [deleting,setDeleting]=useState<{kind:"collection"|"tag";item:Named}|null>(null);
  const [franchise,setFranchise]=useState(false);
  const matches=(name:string)=>name.toLowerCase().includes(query.trim().toLowerCase());
  const favorites=data?.entries.filter(entry=>entry.favorite).length??0;
  return <>
    <PageHeading title="Collections" subtitle="Organize your private library." action={<button className="btn primary" onClick={()=>setEditor({kind:"collection"})}>Create collection</button>}/>
    <PreviewBoundary>
      <SearchField value={query} onChange={setQuery} placeholder="Search collections, tags and franchises"/>
      <div className="section-title"><h2>Favorites and collections</h2></div>
      <div className="organization-grid">
        {matches("Favorites")&&<Link className="detail-card organization-tile" href="/collections/favorites"><Heart size={34}/><h3>Favorites</h3><p className="meta">{favorites} titles</p></Link>}
        {data?.collections?.filter(item=>matches(item.name)).map(item=><article className="detail-card organization-tile" key={item.collection_id}>
          <Link href={"/collections/"+item.collection_id}><Folder size={32}/><h3>{item.name}</h3></Link>
          <p className="meta">{item.entry_count} titles</p>{item.description&&<p>{item.description}</p>}
          <div className="actions"><button className="btn" onClick={()=>setEditor({kind:"collection",item:{id:item.collection_id,...item}})}>Edit</button><button className="btn" onClick={()=>setDeleting({kind:"collection",item:{id:item.collection_id,...item}})}>Delete</button></div>
        </article>)}
      </div>
      {!data?.collections?.length&&<p className="muted">Create a named collection and add any titles from your library.</p>}
      <div className="section-title"><h2>Tags</h2><button className="btn" onClick={()=>setEditor({kind:"tag"})}>Create tag</button></div>
      {data?.tags?.length?<div className="list-box">{data.tags.filter(item=>matches(item.name)).map(item=><div className="unit-row" key={item.tag_id}><div><Link href={"/library/all?tag="+item.tag_id}><Tags size={16}/> {item.name}</Link><p className="meta">{item.entry_count} titles</p></div>
        <div className="actions"><button className="btn" onClick={()=>setEditor({kind:"tag",item:{id:item.tag_id,...item}})}>Rename</button><button className="btn" onClick={()=>setDeleting({kind:"tag",item:{id:item.tag_id,...item}})}>Delete tag</button></div></div>)}</div>:<p className="muted">Create a tag to label titles independently of genres.</p>}
      <div className="section-title"><h2>Franchises</h2><button className="btn" onClick={()=>setFranchise(true)}>Create franchise</button></div>
      {data?.franchises?.length?<div className="organization-grid">{data.franchises.filter(item=>matches(item.name)).map(item=><Link className="detail-card organization-tile" key={item.franchise_id} href={"/franchise/"+item.franchise_id}><Network size={32}/><h3>{item.name}</h3><p className="meta">{item.title_count} titles · Manual</p></Link>)}</div>:<p className="muted">Group related titles with explicitly created private relationships.</p>}
    </PreviewBoundary>
    {editor&&<NamedEditor key={editor.item?.revision??"create"} {...editor} onClose={()=>setEditor(null)}/>}
    {deleting&&<DeleteNamed {...deleting} onClose={()=>setDeleting(null)}/>}
    {franchise&&<CreateFranchise onClose={()=>setFranchise(false)}/>}
  </>;
}

export function CreateFranchise({titleId,onClose}:{titleId?:string;onClose:()=>void}){
  const {data,organize,pending}=useWorkspace();
  const router=useRouter();
  const [name,setName]=useState("");
  const [title,setTitle]=useState(titleId??data?.titles[0]?.title_id??"");
  return <Dialog title="Create private franchise" onClose={onClose}>
    <form onSubmit={async e=>{
      e.preventDefault();let id="";
      if(await organize("franchise.create",[name,title],async operation_id=>{id=(await coreApi.createFranchise({operation_id,name,title_id:title})).franchise_id;},"Franchise created.",()=>router.push("/franchise/"+id)))onClose();
    }}>
      <label className="field">Franchise name<input required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>
      <label className="field">Starting title<select aria-label="Starting title" required value={title} onChange={e=>setTitle(e.target.value)}><option value="">Choose a catalogue title</option>{data?.titles.map(item=><option key={item.title_id} value={item.title_id}>{item.display_title}</option>)}</select></label>
      <p className="meta">Relationships will be added manually. Title identities and tracking sessions stay separate.</p>
      <div className="actions"><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn primary" type="submit" disabled={pending||!title||!name.trim()}>Create franchise</button></div>
    </form>
  </Dialog>;
}

export function CollectionDetail({id}:{id:string}){
  const {data,profile,organize,pending}=useWorkspace();
  const router=useRouter();
  const [collection,setCollection]=useState<Schema["Collection"]|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");
  const [attempt,setAttempt]=useState(0);
  const [query,setQuery]=useState("");
  const [sort,setSort]=useState("title");
  const [view,setView]=useState("grid");
  const [medium,setMedium]=useState("");
  const [adding,setAdding]=useState("");
  const [edit,setEdit]=useState(false);
  const [deleting,setDeleting]=useState(false);
  const [removing,setRemoving]=useState<PreviewEntry|null>(null);
  useEffect(()=>{
    const controller=new AbortController();
    const timer=setTimeout(()=>{setLoading(true);setError("");coreApi.collection(id,controller.signal).then(value=>{
      if(!controller.signal.aborted){setCollection(value);setLoading(false);}
    }).catch(()=>{if(!controller.signal.aborted){setCollection(null);setLoading(false);setError("Collection unavailable.");}});},0);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[id,data,attempt]);
  const members=(data?.entries??[]).filter(item=>collection?.entry_ids.includes(item.entry_id));
  const results=members.filter(item=>contentVisible(item.title,profile?.preferences?.mature_filter)&&(!medium||item.title.medium===medium)&&item.title.display_title.toLowerCase().includes(query.trim().toLowerCase())).sort((a,b)=>sort==="rating"?(b.rating??-1)-(a.rating??-1):sort==="recent"?(b.updated_at??"").localeCompare(a.updated_at??""):a.title.display_title.localeCompare(b.title.display_title));
  async function membership(item:PreviewEntry,add:boolean){
    if(!collection)return false;
    const fields={entries:[{entry_id:item.entry_id,expected_revision:item.revision}],action:add?"add_collection" as const:"remove_collection" as const,target_id:id,target_revision:collection.revision};
    return organize("collection.membership",fields,operation_id=>coreApi.bulk({...fields,operation_id}),add?"Title added to collection.":"Title removed from collection.");
  }
  if(!collection)return <><PageHeading title="Collection"/>{loading?<p role="status">Loading collection…</p>:<EmptyState title={error||"Collection unavailable"} action={<button className="btn" onClick={()=>setAttempt(n=>n+1)}>Retry</button>}>This private collection is unavailable.</EmptyState>}<ButtonLink href="/collections">Back to collections</ButtonLink></>;
  const item={id:collection.collection_id,...collection};
  return <>
    <Link href="/collections">← Collections</Link>
    <PageHeading title={collection.name} subtitle={collection.entry_count+" titles"} action={<div className="actions"><button className="btn" onClick={()=>setEdit(true)}>Edit collection</button><button className="btn danger" onClick={()=>setDeleting(true)}>Delete collection</button></div>}/>
    {collection.description&&<p>{collection.description}</p>}
    <div className="detail-card actions"><label className="field">Add existing library title<select aria-label="Add existing library title" value={adding} onChange={e=>setAdding(e.target.value)}><option value="">Choose title</option>{data?.entries.filter(entry=>!collection.entry_ids.includes(entry.entry_id)).map(entry=><option key={entry.entry_id} value={entry.entry_id}>{entry.title.display_title}</option>)}</select></label><button className="btn primary" disabled={!adding||pending||loading} onClick={async()=>{const entry=data?.entries.find(item=>item.entry_id===adding);if(entry&&await membership(entry,true))setAdding("");}}>Add to collection</button></div>
    <div className="filters"><SearchField value={query} onChange={setQuery} placeholder="Search collection"/><SelectField label="Medium" value={medium} onChange={setMedium} options={[["","All media"],["anime","Anime"],["reading","Reading"]]}/><SelectField label="Sort collection" value={sort} onChange={setSort} options={[["title","Title"],["rating","Rating"],["recent","Recent"]]}/><SelectField label="Collection view" value={view} onChange={setView} options={[["grid","Grid"],["list","List"]]}/></div>
    {loading&&<p role="status">Refreshing collection…</p>}
    {results.length?<div className={view==="grid"?"grid":"list-box"}>{results.map(entry=>view==="grid"?<Poster key={entry.entry_id} title={entry.title} entry={entry} action={<button className="btn" onClick={()=>setRemoving(entry)}>Remove from collection</button>}/>:<article className="unit-row" key={entry.entry_id}><div><Link href={"/title/"+entry.title.title_id}>{entry.title.display_title}</Link><p className="meta">{kindLabel(entry.title)}</p><StatusLabel entry={entry}/><ProgressDisplay progress={entry.progress}/></div><div className="actions"><FavoriteToggle entry={entry}/><button className="btn" onClick={()=>setRemoving(entry)}>Remove from collection</button></div></article>)}</div>:<EmptyState title="No matching titles">Add a library title or change the filters.</EmptyState>}
    {edit&&<NamedEditor kind="collection" item={item} onClose={()=>setEdit(false)}/>}
    {deleting&&<DeleteNamed kind="collection" item={item} onClose={()=>setDeleting(false)} after={()=>router.push("/collections")}/>}
    {removing&&<Dialog title="Remove from collection?" onClose={()=>setRemoving(null)}><p>{removing.title.display_title} will remain in your library.</p><div className="actions"><button className="btn" onClick={()=>setRemoving(null)}>Cancel</button><button className="btn primary" disabled={pending} onClick={async()=>{if(await membership(removing,false))setRemoving(null);}}>Confirm removal</button></div></Dialog>}
  </>;
}
