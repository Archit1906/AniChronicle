"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { AccountProfile } from "../lib/contracts/types";
import type { Theme } from "./theme";
import { ButtonLink, PageHeading, SelectField } from "./ui";
import { useWorkspace, PreviewBoundary } from "./workspace-state";

const mediaTypes = ["anime", "manga", "manhwa", "manhua"] as const;
type MediaType = typeof mediaTypes[number];

function PreferenceForm({ profile, onboarding }: { profile: AccountProfile; onboarding: boolean }) {
  const { saveProfile, pending } = useWorkspace();
  const router = useRouter();
  const prefs = profile.preferences;
  const [name, setName] = useState(profile.display_name);
  const [zone, setZone] = useState(profile.time_zone);
  const [theme, setTheme] = useState<Theme>(profile.theme);
  const [language, setLanguage] = useState<"default" | "english" | "japanese">(
    prefs?.title_language === "english" || prefs?.title_language === "japanese" ? prefs.title_language : "default"
  );
  const [motion, setMotion] = useState<"system" | "reduce">(prefs?.reduced_motion === "reduce" ? "reduce" : "system");
  const [spoiler, setSpoiler] = useState(prefs?.spoiler_protection !== false);
  const [mature,setMature]=useState<"show"|"hide_mature"|"known_general_only">(prefs?.mature_filter==="hide_mature"||prefs?.mature_filter==="known_general_only"?prefs.mature_filter:"show");
  const [media, setMedia] = useState<MediaType[]>(mediaTypes.filter(value =>
    Array.isArray(prefs?.preferred_media) && prefs.preferred_media.includes(value)
  ));
  const [genres, setGenres] = useState(Array.isArray(prefs?.favorite_genres)
    ? prefs.favorite_genres.filter(value => typeof value === "string").join(", ") : "");
  const [error, setError] = useState("");

  return (
    <form className="detail-card" onSubmit={async event => {
      event.preventDefault();
      const favoriteGenres = [...new Set(genres.split(",").map(value => value.trim()).filter(Boolean))];
      if (favoriteGenres.length > 30 || favoriteGenres.some(value => value.length > 100)) {
        setError("Enter at most 30 genres of up to 100 characters each.");
        return;
      }
      setError("");
      if (await saveProfile({
        display_name: name, time_zone: zone, theme, title_language: language,
        reduced_motion: motion, spoiler_protection: spoiler, mature_filter:mature, preferred_media: media,
        favorite_genres: favoriteGenres,
      }) && onboarding) router.push("/dashboard");
    }}>
      <h2>Account and appearance</h2>
      <label className="field">Display name<input required maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></label>
      <label className="field">Time zone<input required value={zone} onChange={e=>setZone(e.target.value)} placeholder="Asia/Kolkata"/></label>
      <div className="settings-row"><p>Theme</p><SelectField label="Theme" value={theme} onChange={v=>setTheme(v as Theme)} options={[["system","System"],["light","Light"],["dark","Dark"]]}/></div>
      <div className="settings-row"><p>Reduced motion</p><SelectField label="Reduced motion" value={motion} onChange={v=>setMotion(v as typeof motion)} options={[["system","System"],["reduce","Reduce motion"]]}/></div>
      <div className="settings-row"><p>Title language</p><SelectField label="Title language" value={language} onChange={v=>setLanguage(v as typeof language)} options={[["default","Source default"],["english","English"],["japanese","Japanese"]]}/></div>
      <label className="settings-row">Spoiler protection<input type="checkbox" checked={spoiler} onChange={e=>setSpoiler(e.target.checked)}/></label>
      <label className="field">Content visibility<select aria-label="Content visibility" value={mature} onChange={e=>setMature(e.target.value as typeof mature)}><option value="show">Show all ratings, including unknown</option><option value="hide_mature">Hide known mature content</option><option value="known_general_only">Show only known general content</option></select></label><p className="meta">An unknown content rating is not a general-content classification.</p>
      <fieldset className="field">
        <legend>Preferred media</legend>
        <div className="actions">{mediaTypes.map(value => <label key={value}><input type="checkbox" checked={media.includes(value)} onChange={event=>setMedia(previous=>event.target.checked?[...previous,value]:previous.filter(item=>item!==value))}/> {value[0].toUpperCase()+value.slice(1)}</label>)}</div>
      </fieldset>
      <label className="field">Favorite genres (comma separated)<input value={genres} maxLength={3000} onChange={e=>setGenres(e.target.value)}/></label>
      {error && <p role="alert" className="danger">{error}</p>}
      <div className="actions">
        <button type="submit" className="btn primary" disabled={pending}>Save preferences</button>
        {onboarding && <ButtonLink href="/dashboard">Skip to dashboard</ButtonLink>}
      </div>
    </form>
  );
}

export default function Settings({ onboarding = false }: { onboarding?: boolean }) {
  const { profile } = useWorkspace();
  return (
    <>
      <PageHeading title={onboarding ? "Welcome to AniChronicles" : "Settings"} subtitle="Manage your private profile and account preferences." />
      <PreviewBoundary>
        {profile && <PreferenceForm key={profile.revision} profile={profile} onboarding={onboarding} />}
        {!onboarding && <section className="detail-card">
          <h2>Privacy and synchronization</h2>
          <p>Your manual library and history are private and saved to your account. Provider synchronization, import, export and account deletion are unavailable.</p>
          <div className="actions">
            <ButtonLink href="/account">Account page</ButtonLink>
            <form action="/auth/logout" method="post"><button className="btn" type="submit">Sign out</button></form>
          </div>
        </section>}
      </PreviewBoundary>
    </>
  );
}
