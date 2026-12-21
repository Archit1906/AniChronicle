import { NextRequest, NextResponse } from "next/server";
import { authConfig, privateHeaders, sameOrigin } from "../../../lib/auth/config";
import { serverAuth } from "../../../lib/auth/server";

async function readForm(request: Request) {
  if (!request.headers.get("content-type")?.startsWith("application/x-www-form-urlencoded")) return null;
  const reader = request.body?.getReader();
  if (!reader) return null;
  const decoder = new TextDecoder();
  let size = 0;
  let data = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 16384) { await reader.cancel(); return null; }
    data += decoder.decode(value, { stream: true });
  }
  return new URLSearchParams(data + decoder.decode());
}

function redirect(path: string) {
  return new NextResponse(null, { status: 303, headers: { ...Object.fromEntries(privateHeaders()), Location: path } });
}

export async function POST(request: NextRequest, context: { params: Promise<{ action: string }> }) {
  const { action } = await context.params;
  if (!["login", "register", "logout"].includes(action)) return new NextResponse(null, { status: 404, headers: privateHeaders() });
  try {
    const config = authConfig();
    if (!config) return redirect("/login?status=unavailable");
    if (!sameOrigin(request.headers, config.appOrigin)) return new NextResponse(null, { status: 403, headers: privateHeaders() });
    const client = await serverAuth(config);
    if (!client) return redirect("/login?status=unavailable");
    if (action === "logout") {
      const { error } = await client.auth.signOut({ scope: "local" });
      return redirect(error ? "/account?status=logout-error" : "/login?status=signed-out");
    }
    const form = await readForm(request);
    const email = form?.get("email")?.trim();
    const password = form?.get("password");
    if (!email || email.length > 254 || !password || password.length > 256 ||
        (action === "register" && password.length < 8)) return redirect("/login?status=invalid");
    const result = action === "register"
      ? await client.auth.signUp({ email, password, options: { emailRedirectTo: config.appOrigin + "/auth/callback" } })
      : await client.auth.signInWithPassword({ email, password });
    if (result.error) return redirect("/login?status=failed");
    if (!result.data.session) return redirect("/login?status=verify");
    return redirect("/account");
  } catch { return redirect("/login?status=unavailable"); }
}
