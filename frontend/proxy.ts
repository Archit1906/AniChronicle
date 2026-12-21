import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { authConfig, privateHeaders } from "./lib/auth/config";
import { cookieOptions, verifiedIdentity } from "./lib/auth/server";

export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });
  try {
    const config = authConfig();
    if (!config) {
      return new NextResponse(null, { status: 303, headers: { ...Object.fromEntries(privateHeaders()), Location: "/login" } });
    }
    const client = createServerClient(config.supabaseUrl, config.publishableKey, {
      cookieOptions: cookieOptions(config),
      cookies: {
        getAll: () => request.cookies.getAll(),
        setAll: (updates) => {
          for (const { name, value } of updates) request.cookies.set(name, value);
          response = NextResponse.next({ request });
          for (const { name, value, options } of updates) {
            response.cookies.set(name, value, { ...options, ...cookieOptions(config) });
          }
        },
      },
      global: { fetch: (input, init) => fetch(input, { ...init, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(8000) }) },
    });
    if (!await verifiedIdentity(client)) {
      const redirected = NextResponse.redirect(new URL("/login", config.appOrigin));
      for (const cookie of response.cookies.getAll()) redirected.cookies.set(cookie);
      response = redirected;
    }
  } catch {
    // Fail closed. Use a relative redirect instead of trusting an arbitrary host header.
    response = new NextResponse(null, { status: 303, headers: { Location: "/login?status=unavailable" } });
  }
  for (const [name, value] of privateHeaders()) response.headers.set(name, value);
  return response;
}

export const config = { matcher: ["/account/:path*"] };
