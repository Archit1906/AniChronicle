import { redirect } from "next/navigation";
import { serverAuth, verifiedIdentity } from "../../lib/auth/server";
import ProfileFoundation from "./profile";
import { Brand, ButtonLink } from "../../components/ui";
import { ThemeSwitcher } from "../../components/theme";

export const dynamic = "force-dynamic";
export default async function Account({
  searchParams,
}: {
  searchParams: Promise<{ status?: string }>;
}) {
  const status = (await searchParams).status;
  let subject: string | null = null;
  try {
    const client = await serverAuth();
    subject = client && (await verifiedIdentity(client));
  } catch {
    subject = null;
  }
  if (!subject) redirect("/login");
  return (
    <>
      <header className="auth-header">
        <Brand />
        <ThemeSwitcher compact />
      </header>
      <main className="account-page">
        <h1>Your account</h1>
        <section className="detail-card" aria-label="Profile">
          {status === "logout-error" && (
            <p role="alert">Sign-out failed. Try again.</p>
          )}
          <ProfileFoundation />
          <div className="profile-actions">
            <ButtonLink href="/dashboard" primary>
              Open dashboard
            </ButtonLink>
            <ButtonLink href="/onboarding">Optional onboarding</ButtonLink>
            <form action="/auth/logout" method="post">
              <button className="btn" type="submit">
                Sign out
              </button>
            </form>
          </div>
        </section>
        <p className="meta">
          Connected tracking and catalogue features are not enabled.
        </p>
      </main>
    </>
  );
}
