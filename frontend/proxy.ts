import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { authConfig, privateHeaders } from "./lib/auth/config";
import { cookieOptions, verifiedIdentity } from "./lib/auth/server";

export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });
  let trustedOrigin: string | null = null;
  try {
    const config = authConfig();
    if (!config) {
      // With no trusted origin, the protected server page/layout performs its
      // own relative redirect after rejecting the missing identity.
      for (const [name, value] of privateHeaders())
        response.headers.set(name, value);
      return response;
    }
    trustedOrigin = config.appOrigin;
    const client = createServerClient(
      config.supabaseUrl,
      config.publishableKey,
      {
        cookieOptions: cookieOptions(config),
        cookies: {
          getAll: () => request.cookies.getAll(),
          setAll: (updates) => {
            for (const { name, value } of updates)
              request.cookies.set(name, value);
            response = NextResponse.next({ request });
            for (const { name, value, options } of updates) {
              response.cookies.set(name, value, {
                ...options,
                ...cookieOptions(config),
              });
            }
          },
        },
        global: {
          fetch: (input, init) =>
            fetch(input, {
              ...init,
              cache: "no-store",
              redirect: "error",
              signal: AbortSignal.timeout(8000),
            }),
        },
      },
    );
    if (!(await verifiedIdentity(client))) {
      const redirected = NextResponse.redirect(
        new URL("/login", config.appOrigin),
      );
      for (const cookie of response.cookies.getAll())
        redirected.cookies.set(cookie);
      response = redirected;
    }
  } catch {
    // Next's production Proxy requires an absolute redirect URL. Use only a
    // validated configured origin; otherwise the protected server guard rejects access.
    response = trustedOrigin
      ? NextResponse.redirect(new URL("/login?status=unavailable", trustedOrigin), 303)
      : NextResponse.next({ request });
  }
  for (const [name, value] of privateHeaders())
    response.headers.set(name, value);
  // A strict no-referrer document policy causes Chromium form POSTs to send Origin: null.
  // Keep the existing exact-origin auth check and allow same-origin document referrers.
  response.headers.set("Referrer-Policy", "same-origin");
  return response;
}

export const config = {
  matcher: [
    "/account/:path*",
    "/dashboard/:path*",
    "/discover/:path*",
    "/library/:path*",
    "/title/:path*",
    "/onboarding/:path*",
    "/settings/:path*",
    "/calendar/:path*",
    "/collections/:path*",
    "/franchise/:path*",
    "/activity/:path*",
    "/statistics/:path*",
    "/recommendations/:path*",
  ],
};
