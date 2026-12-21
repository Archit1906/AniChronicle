export type AuthConfig = {
  supabaseUrl: string;
  publishableKey: string;
  appOrigin: string;
  backendOrigin: string;
  secureCookies: boolean;
};

function trustedOrigin(value: string, allowLoopback: boolean): string {
  const url = new URL(value);
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
  if (url.username || url.password || url.pathname !== "/" || url.search || url.hash ||
      url.origin !== value || (url.protocol !== "https:" &&
      !(allowLoopback && local && url.protocol === "http:"))) {
    throw new Error("Invalid trusted origin");
  }
  return url.origin;
}

function isPublicKey(key: string): boolean {
  if (key.startsWith("sb_publishable_")) return true;
  try {
    // Legacy API key format check only. It cannot establish a user identity.
    return JSON.parse(Buffer.from(key.split(".")[1], "base64url").toString()).role === "anon";
  } catch { return false; }
}

export function authConfig(env: NodeJS.ProcessEnv = process.env): AuthConfig | null {
  if ((env.APP_ENV === "preview" || env.APP_ENV === "production") && env.DEV_FIXTURE_MODE === "true") {
    throw new Error("Fixture mode is forbidden in deployed environments");
  }
  const url = env.NEXT_PUBLIC_SUPABASE_URL;
  const key = env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url && !key) return null;
  if (!url || !key || !env.APP_ORIGIN || !env.BACKEND_API_BASE_URL || !isPublicKey(key)) {
    throw new Error("Invalid Supabase authentication configuration");
  }
  const local = env.APP_ENV === "local" || env.APP_ENV === "test";
  if (!local && (env.DEV_FIXTURE_MODE === "true" || env.APP_ENV !== "preview" && env.APP_ENV !== "production")) {
    throw new Error("Invalid deployment configuration");
  }
  // Hosted deployments remain gated until the acceptance proof is complete.
  if (!local) throw new Error("Hosted authentication is disabled pending verification");
  const appOrigin = trustedOrigin(env.APP_ORIGIN, local);
  const backendOrigin = trustedOrigin(env.BACKEND_API_BASE_URL, local);
  if (![appOrigin, backendOrigin].every(origin => ["localhost", "127.0.0.1", "[::1]"].includes(new URL(origin).hostname))) {
    throw new Error("Local authentication requires loopback application and backend origins");
  }
  return {
    supabaseUrl: trustedOrigin(url, local),
    publishableKey: key,
    appOrigin,
    backendOrigin,
    secureCookies: appOrigin.startsWith("https:"),
  };
}

export function sameOrigin(headers: Headers, origin: string): boolean {
  const site = headers.get("sec-fetch-site");
  return headers.get("origin") === origin && (!site || site === "same-origin");
}

export function privateHeaders(id?: string): Headers {
  const headers = new Headers({
    "Cache-Control": "private, no-store, max-age=0",
    "Vary": "Cookie",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
  });
  if (id) headers.set("X-Request-ID", id);
  return headers;
}
