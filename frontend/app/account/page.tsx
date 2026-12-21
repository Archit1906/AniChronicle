import Link from "next/link";
import { redirect } from "next/navigation";
import { serverAuth, verifiedIdentity } from "../../lib/auth/server";
import ProfileFoundation from "./profile";

export const dynamic = "force-dynamic";
export default async function Account({ searchParams }: { searchParams: Promise<{ status?: string }> }) {
  const status = (await searchParams).status;
  let subject: string | null = null;
  try {
    const client = await serverAuth();
    subject = client && await verifiedIdentity(client);
  } catch { subject = null; }
  if (!subject) redirect("/login");
  return (
    <main className="auth-shell">
      <nav aria-label="Main navigation"><Link href="/">AniChronicles</Link></nav>
      <h1>Your account</h1>
      <section aria-label="Profile">
        {status === "logout-error" && <p role="alert">Sign-out failed. Try again.</p>}
        <ProfileFoundation />
        <form action="/auth/logout" method="post"><button className="secondary" type="submit">Sign out</button></form>
      </section>
      <p>Tracking and catalogue features are not enabled.</p>
    </main>
  );
}
