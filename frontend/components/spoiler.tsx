"use client";

import { useState, type ReactNode } from "react";
import { useWorkspace } from "./workspace-state";

export function SpoilerContent({label,children}:{label:string;children:ReactNode}){
  const {profile}=useWorkspace();
  const [revealed,setRevealed]=useState(false);
  if(profile?.preferences?.spoiler_protection===false||revealed)return <>
    {children}{profile?.preferences?.spoiler_protection!==false&&<button type="button" className="btn" onClick={()=>setRevealed(false)}>Hide {label}</button>}
  </>;
  return <div className="notice"><span>{label[0].toUpperCase()+label.slice(1)} hidden by spoiler protection.</span> <button type="button" className="btn" onClick={()=>setRevealed(true)}>Reveal {label}</button></div>;
}
