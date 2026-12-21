import Link from "next/link";
import { fetchBackendStatus } from "../lib/status";
export const dynamic = "force-dynamic";
export default async function Home() {
  const status = await fetchBackendStatus();
  return (
    <main>
      <h1>AniChronicles</h1>
      <p>Engineering foundation · Phase 3.1 / 3.2</p>
      <section aria-label="Backend status">
        <dl>
          <dt>Backend connection</dt>
          <dd>{status.available ? "Connected" : "Not connected"}</dd>
          <dt>API version</dt>
          <dd>{status.available ? status.version : "Unavailable"}</dd>
          <dt>Database readiness</dt>
          <dd>{status.available ? (status.readiness === "ready" ? "Ready" : "Not ready") : "Unknown"}</dd>
        </dl>
        <Link href="/">Refresh status</Link>
      </section>
      <p><Link href="/login">Sign in or register</Link> · <Link href="/account">Your account</Link></p>
      <p>Tracking and catalogue features are not enabled in this foundation build.</p>
    </main>
  );
}
