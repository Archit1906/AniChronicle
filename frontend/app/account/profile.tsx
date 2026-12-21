"use client";
import { useEffect, useState } from "react";

type Profile = { display_name: string; time_zone: string; theme: string };
type State = { status: "loading" } | { status: "error" } | { status: "ready"; profile: Profile };

export default function ProfileFoundation() {
  const [state, setState] = useState<State>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const checkRestoredPage = (event: PageTransitionEvent) => { if (event.persisted) window.location.reload(); };
    window.addEventListener("pageshow", checkRestoredPage);
    async function load() {
      try {
        let response = await fetch("/api/v1/me", { cache: "no-store", signal: controller.signal });
        if (response.status === 409 && (await response.json()).error?.code === "BOOTSTRAP_REQUIRED") {
          response = await fetch("/api/v1/me/bootstrap", {
            method: "POST", headers: { "X-Ani-CSRF": "1" }, cache: "no-store", signal: controller.signal,
          });
        }
        if (!response.ok) throw new Error("Profile unavailable");
        const profile: Profile = await response.json();
        if (!controller.signal.aborted) setState({ status: "ready", profile });
      } catch { if (!controller.signal.aborted) setState({ status: "error" }); }
    }
    void load();
    return () => { controller.abort(); window.removeEventListener("pageshow", checkRestoredPage); };
  }, [attempt]);
  if (state.status === "loading") return <p role="status">Loading your profile…</p>;
  if (state.status === "error") return <div role="alert"><p>Unable to load your profile.</p><button onClick={() => { setState({ status: "loading" }); setAttempt(n => n + 1); }}>Retry</button></div>;
  return <dl><dt>Display name</dt><dd>{state.profile.display_name}</dd><dt>Time zone</dt><dd>{state.profile.time_zone}</dd><dt>Theme</dt><dd>{state.profile.theme}</dd></dl>;
}
