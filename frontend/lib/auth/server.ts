import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { authConfig, type AuthConfig } from "./config";

export function cookieOptions(config: AuthConfig) {
  return { httpOnly: true, secure: config.secureCookies, sameSite: "lax" as const, path: "/" };
}

export async function serverAuth(config = authConfig()) {
  if (!config) return null;
  const store = await cookies();
  return createServerClient(config.supabaseUrl, config.publishableKey, {
    cookieOptions: cookieOptions(config),
    cookies: {
      getAll: () => store.getAll(),
      setAll: (updates) => {
        try {
          for (const { name, value, options } of updates) {
            store.set(name, value, { ...options, ...cookieOptions(config) });
          }
        } catch {
          // Server Components cannot set cookies. The account proxy refreshes them.
        }
      },
    },
    global: { fetch: (input, init) => fetch(input, { ...init, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000) }) },
  });
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function verifiedIdentity(client: NonNullable<Awaited<ReturnType<typeof serverAuth>>>) {
  const { data, error } = await client.auth.getUser();
  const user = data.user;
  if (error || !user || !uuid.test(user.id) || user.role !== "authenticated" || user.is_anonymous !== false) return null;
  return user.id;
}

export async function verifiedSession(client: NonNullable<Awaited<ReturnType<typeof serverAuth>>>) {
  const subject = await verifiedIdentity(client);
  if (!subject) return null;
  // The session supplies a token only; FastAPI independently verifies it.
  const { data, error } = await client.auth.getSession();
  if (error || !data.session?.access_token || data.session.user.id !== subject) return null;
  return { subject, accessToken: data.session.access_token };
}
