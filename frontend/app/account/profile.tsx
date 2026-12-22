"use client";
import { useEffect, useState } from "react";
import { ApiClientError, fetchOrBootstrapProfile } from "../../lib/api-client";
import type { AccountProfile } from "../../lib/contracts/types";

type State = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; profile: AccountProfile };

export default function ProfileFoundation() {
  const [state, setState] = useState<State>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const checkRestoredPage = (event: PageTransitionEvent) => { if (event.persisted) window.location.reload(); };
    window.addEventListener("pageshow", checkRestoredPage);
    async function load() {
      try {
        const profile = await fetchOrBootstrapProfile({ signal: controller.signal });
        if (!controller.signal.aborted) setState({ status: "ready", profile });
      } catch (error) {
        if (!controller.signal.aborted) setState({ status: "error", message: error instanceof ApiClientError ? error.message : "Unable to load your profile." });
      }
    }
    void load();
    return () => { controller.abort(); window.removeEventListener("pageshow", checkRestoredPage); };
  }, [attempt]);
  if (state.status === "loading") return <p role="status">Loading your profile…</p>;
  if (state.status === "error") return <div role="alert"><p>{state.message}</p><button className="btn" onClick={() => { setState({ status: "loading" }); setAttempt(n => n + 1); }}>Retry</button></div>;
  return <dl><dt>Display name</dt><dd>{state.profile.display_name}</dd><dt>Time zone</dt><dd>{state.profile.time_zone}</dd><dt>Theme</dt><dd>{state.profile.theme}</dd></dl>;
}
