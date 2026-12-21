import { authConfig } from "../../../../lib/auth/config";
import { gatewayPath, gatewayRequestAllowed, emptyRequestBody, forwardProfile, safeError } from "../../../../lib/auth/gateway";
import { serverAuth, verifiedSession } from "../../../../lib/auth/server";
import { isUuid } from "../../../../lib/contracts/types";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: Request, context: Context) {
  const suppliedId = request.headers.get("x-request-id");
  const id = isUuid(suppliedId) ? suppliedId : crypto.randomUUID();
  const path = gatewayPath(request.method, (await context.params).path);
  if (!path) return safeError(404, id);
  try {
    const config = authConfig();
    if (!config) return safeError(503, id);
    if (!gatewayRequestAllowed(request, config)) return safeError(403, id);
    if (request.method === "POST" && !await emptyRequestBody(request)) return safeError(422, id);
    const client = await serverAuth(config);
    const session = client && await verifiedSession(client);
    if (!session) return safeError(401, id);
    return await forwardProfile(config, path, request.method, session, id);
  } catch { return safeError(503, id); }
}
export const dynamic = "force-dynamic";
export const GET = handle;
export const POST = handle;
export function HEAD() { return safeError(405, crypto.randomUUID()); }
export const PATCH = HEAD;
export const DELETE = HEAD;
export const PUT = HEAD;
export const OPTIONS = HEAD;
