"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { applyTheme, type Theme } from "./theme";
import { ButtonLink, PageHeading, SelectField } from "./ui";
import { useWorkspace, PreviewBoundary } from "./workspace-state";

export default function Settings({onboarding=false}:{onboarding?:boolean}) {
  const {profile,saveProfile,pending}=useWorkspace();
  const router=useRouter();
  const [name,setName]=useState("");
  const [zone,setZone]=useState("UTC");
  const [theme,setTheme]=useState<Theme>("system");
  const [language,setLanguage]=useState<"default"|"english"|"japanese">("default");
  const [motion,setMotion]=useState<"system"|"reduce">("system");
  const [spoiler,setSpoiler]=useState(true);
  useEffect(()=>{
    if(!profile)return;
    const update = () => { setName(profile.display_name); setZone(profile.time_zone); setTheme(profile.theme);
    const prefs=profile.preferences;
    setLanguage(prefs?.title_language==="english"||prefs?.title_language==="japanese"?prefs.title_language:"default");
    setMotion(prefs?.reduced_motion==="reduce"?"reduce":"system");
    setSpoiler(prefs?.spoiler_protection!==false); };
    const timer = setTimeout(update,0);
    const prefs=profile.preferences;
    applyTheme(profile.theme);
    document.documentElement.dataset.motion=prefs?.reduced_motion==="reduce"?"reduce":"system";
    return ()=>clearTimeout(timer);
  },[profile]);
  return <>
    <PageHeading title={onboarding?"Welcome to AniChronicles":"Settings"} subtitle="Manage your private profile and account preferences."/>
    <PreviewBoundary>
      <form className="detail-card" onSubmit={async event=>{
        event.preventDefault();
        if(await saveProfile({display_name:name,time_zone:zone,theme,title_language:language,reduced_motion:motion,spoiler_protection:spoiler})){
          applyTheme(theme);
          if(onboarding)router.push("/dashboard");
        }
      }}>
        <h2>Account and appearance</h2>
        <label className="field">Display name<input required maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></label>
        <label className="field">Time zone<input required value={zone} onChange={e=>setZone(e.target.value)} placeholder="Asia/Kolkata"/></label>
        <div className="settings-row"><p>Theme</p><SelectField label="Theme" value={theme} onChange={v=>setTheme(v as Theme)} options={[["system","System"],["light","Light"],["dark","Dark"]]}/></div>
        <div className="settings-row"><p>Reduced motion</p><SelectField label="Reduced motion" value={motion} onChange={v=>setMotion(v as typeof motion)} options={[["system","System"],["reduce","Reduce motion"]]}/></div>
        <div className="settings-row"><p>Title language</p><SelectField label="Title language" value={language} onChange={v=>setLanguage(v as typeof language)} options={[["default","Source default"],["english","English"],["japanese","Japanese"]]}/></div>
        <label className="settings-row">Spoiler protection<input type="checkbox" checked={spoiler} onChange={e=>setSpoiler(e.target.checked)}/></label>
        <div className="actions"><button type="submit" className="btn primary" disabled={pending||!profile}>Save preferences</button>{onboarding&&<ButtonLink href="/dashboard">Skip to dashboard</ButtonLink>}</div>
      </form>
      {!onboarding&&<section className="detail-card"><h2>Privacy and synchronization</h2><p>Your manual library and history are private and saved to your account. Provider synchronization, import, export and account deletion are unavailable.</p><div className="actions"><ButtonLink href="/account">Account page</ButtonLink><form action="/auth/logout" method="post"><button className="btn" type="submit">Sign out</button></form></div></section>}
    </PreviewBoundary>
  </>;
}
