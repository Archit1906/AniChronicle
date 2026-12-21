import { NextRequest, NextResponse } from "next/server";
import { authConfig, privateHeaders } from "../../../lib/auth/config";
import { serverAuth } from "../../../lib/auth/server";

function redirect(path: string) {
  const headers = privateHeaders();
  headers.set("Location", path);
  return new NextResponse(null, { status: 303, headers });
}

export async function GET(request: NextRequest) {
  try {
    const config = authConfig();
    const code = request.nextUrl.searchParams.get("code");
    if (!config || !code || code.length > 1024 || request.nextUrl.searchParams.getAll("code").length !== 1)
      return redirect("/login?status=failed");
    const client = await serverAuth(config);
    const result = await client?.auth.exchangeCodeForSession(code);
    return redirect(result && !result.error ? "/account" : "/login?status=failed");
  } catch { return redirect("/login?status=unavailable"); }
}
