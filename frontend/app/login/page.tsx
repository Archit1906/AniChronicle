import Link from "next/link";
import { authConfig } from "../../lib/auth/config";

export const dynamic = "force-dynamic";
const messages: Record<string, string> = {
  invalid: "Enter a valid email and password. New passwords must contain at least 8 characters.",
  failed: "Authentication failed. Check your details and try again.",
  unavailable: "Authentication is temporarily unavailable.",
  verify: "Registration received. Check your email if confirmation is enabled.",
  "signed-out": "Signed out successfully.",
};

export default async function Login({ searchParams }: { searchParams: Promise<{ status?: string }> }) {
  const status = (await searchParams).status;
  const message = typeof status === "string" && Object.hasOwn(messages, status) ? messages[status] : undefined;
  let configured = false;
  try { configured = authConfig() !== null; } catch { configured = false; }
  return (
    <main className="auth-shell">
      <nav aria-label="Main navigation"><Link href="/">AniChronicles</Link></nav>
      <h1>Welcome to AniChronicles</h1>
      <p>Your private collection of anime and manga.</p>
      <section aria-label="Authentication">
        <h2>Sign in or register</h2>
        {message && <p role="status">{message}</p>}
        {configured ? (
          <form method="post" action="/auth/login">
            <label htmlFor="email">Email</label>
            <input id="email" name="email" type="email" autoComplete="email" maxLength={254} required />
            <label htmlFor="password">Password</label>
            <input id="password" name="password" type="password" autoComplete="current-password" maxLength={256} required />
            <button type="submit">Sign in</button>
            <button type="submit" formAction="/auth/register" className="secondary">Create account</button>
          </form>
        ) : <p role="status">Authentication setup is pending.</p>}
      </section>
    </main>
  );
}
