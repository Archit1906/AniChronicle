import Link from "next/link";
import { authConfig } from "../../lib/auth/config";
import { Brand } from "../../components/ui";
import { ThemeSwitcher } from "../../components/theme";
import AuthForm from "../../components/auth-form";

export const dynamic = "force-dynamic";
const messages: Record<string, string> = {
  invalid:
    "Enter a valid email and password. New passwords must contain at least 8 characters.",
  failed: "Authentication failed. Check your details and try again.",
  unavailable: "Authentication is temporarily unavailable.",
  verify: "Registration received. Check your email if confirmation is enabled.",
  "signed-out": "Signed out successfully.",
};

export default async function Login({
  searchParams,
}: {
  searchParams: Promise<{ status?: string; mode?: string }>;
}) {
  const { status, mode } = await searchParams;
  const register = mode === "register";
  const message =
    typeof status === "string" && Object.hasOwn(messages, status)
      ? messages[status]
      : undefined;
  let configured = false;
  try {
    configured = authConfig() !== null;
  } catch {
    configured = false;
  }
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
            <h2 className="cinematic">Your stories, in one place.</h2>
            <p>
              A private collection of the anime you watch and the stories you
              read.
            </p>
          </div>
          <section className="auth-form" aria-label="Authentication">
            <h1>
              {register ? "Create your account" : "Sign in to AniChronicles"}
            </h1>
            <p>Your library and activity stay private.</p>
            {message && (
              <div className="notice" role="status">
                {message}
              </div>
            )}
            {configured ? (
              <AuthForm register={register} />
            ) : (
              <p className="notice" role="status">
                Authentication setup is pending. Configure Supabase Auth before
                signing in.
              </p>
            )}
            <p className="auth-switch">
              <Link href={register ? "/login" : "/login?mode=register"}>
                {register
                  ? "Already have an account? Sign in"
                  : "New here? Create account"}
              </Link>
            </p>
            <p className="meta">
              Password recovery is unavailable until email delivery is
              configured.
            </p>
          </section>
        </div>
      </main>
    </>
  );
}
