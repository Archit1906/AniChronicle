import Link from "next/link";
import { fetchBackendStatus } from "../lib/status";
import { serverAuth, verifiedIdentity } from "../lib/auth/server";
import { redirect } from "next/navigation";
import { Brand, ButtonLink } from "../components/ui";
import { ThemeSwitcher } from "../components/theme";
export const dynamic = "force-dynamic";
export default async function Home() {
  let subject: string | null = null;
  let configured = false;
  try {
    const client = await serverAuth();
    configured = client !== null;
    subject = client && (await verifiedIdentity(client));
  } catch {
    subject = null;
  }
  if (subject) redirect("/dashboard");
  const status = await fetchBackendStatus();
  return (
    <>
      <header className="auth-header">
        <Brand />
        <ThemeSwitcher compact />
      </header>
      <main className="auth-outer">
        <div className="auth-page">
          <div className="auth-art">
            <Brand />
            <h1>Your stories, in one place.</h1>
            <p>A private collection of anime, manga, manhwa and manhua.</p>
          </div>
          <div className="auth-form">
            <h1>Welcome to AniChronicles</h1>
            <p>Sign in to access your personal workspace.</p>
            <div className="profile-actions">
              <ButtonLink primary href="/login">
                Sign in or register
              </ButtonLink>
            </div>
            {!configured && (
              <div className="notice">
                Authentication setup is pending. Configure the local Supabase
                Auth proof to use your workspace.
              </div>
            )}
            <section aria-label="Backend status" className="detail-card">
              <h2>Service status</h2>
              <dl className="facts">
                <div>
                  <dt>Backend connection</dt>
                  <dd>{status.available ? "Connected" : "Not connected"}</dd>
                </div>
                <div>
                  <dt>API version</dt>
                  <dd>{status.available ? status.version : "Unavailable"}</dd>
                </div>
                <div>
                  <dt>Database readiness</dt>
                  <dd>
                    {status.available
                      ? status.readiness === "ready"
                        ? "Ready"
                        : "Not ready"
                      : "Unknown"}
                  </dd>
                </div>
              </dl>
              <p>
                <Link href="/">Refresh status</Link>
              </p>
            </section>
            <p className="meta">
              Connected tracking and automatic catalogue features are not
              enabled. Development fixtures require explicit local
              configuration.
            </p>
          </div>
        </div>
      </main>
    </>
  );
}
