import { privateHeaders, sameOrigin, type AuthConfig } from "./config.ts";
import { accountProfile, isRecord, type ErrorEnvelope } from "../contracts/types.ts";

export function gatewayPath(method: string, segments: string[]): string | null {
  if (method === "GET" && segments.length === 1 && segments[0] === "me") return "/v1/me";
  if (method === "POST" && segments.length === 2 && segments[0] === "me" && segments[1] === "bootstrap") return "/v1/me/bootstrap";
  return null;
}

export function gatewayRequestAllowed(request: Request, config: AuthConfig): boolean {
  if (new URL(request.url).search) return false;
  return request.method === "GET" || (
    request.method === "POST" && sameOrigin(request.headers, config.appOrigin) &&
    request.headers.get("x-ani-csrf") === "1"
  );
}

export async function emptyRequestBody(request: Request): Promise<boolean> {
  const reader = request.body?.getReader();
  if (!reader) return true;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return true;
      if (value.byteLength) { await reader.cancel(); return false; }
    }
  } catch { return false; }
}

export function safeError(status: number, id: string, code?: string, retryAfter?: string | null): Response {
  const errors: Record<number, [string, string]> = {
    401: ["UNAUTHENTICATED", "Sign in to continue."],
    403: ["FORBIDDEN", "Request is not permitted."],
    404: ["NOT_FOUND", "Requested endpoint is unavailable."],
    405: ["METHOD_NOT_ALLOWED", "Request method is not permitted."],
    409: ["BOOTSTRAP_REQUIRED", "Create your profile to continue."],
    422: ["INVALID_REQUEST", "Invalid profile request."],
    429: ["RATE_LIMITED", "Too many requests. Try again later."],
    503: ["SERVICE_UNAVAILABLE", "Profile service is unavailable."],
  };
  if (!(status in errors)) status = 503;
  const [standardCode, message] = errors[status];
  // Only the expected typed bootstrap conflict is acted on by the UI.
  const resultCode = status === 409 && code !== "BOOTSTRAP_REQUIRED" ? "CONFLICT" : standardCode;
  const body: ErrorEnvelope = { error: { code: resultCode, message, request_id: id, field_errors: null, details: null } };
  const headers = privateHeaders(id);
  if ((status === 429 || status === 503) && retryAfter && /^\d{1,6}$/.test(retryAfter)) headers.set("Retry-After", retryAfter);
  return Response.json(body, { status, headers });
}

async function readJson(response: Response): Promise<unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new Error("Missing response body");
  const decoder = new TextDecoder();
  let size = 0;
  let data = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 65536) { await reader.cancel(); throw new Error("Response too large"); }
    data += decoder.decode(value, { stream: true });
  }
  return JSON.parse(data + decoder.decode());
}

export async function forwardProfile(
  config: AuthConfig, path: string, method: string, session: { subject: string; accessToken: string }, id: string,
  fetcher: typeof fetch = fetch,
): Promise<Response> {
  // Defense in depth: only fixed foundation routes may reach the upstream.
  if (gatewayPath(method, path.replace(/^\/v1\//, "").split("/")) !== path) return safeError(404, id);
  try {
    const response = await fetcher(new URL(path, config.backendOrigin), {
      method, headers: { Authorization: "Bearer " + session.accessToken, "X-Request-ID": id, Accept: "application/json" },
      cache: "no-store", redirect: "error", signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) {
      if (response.status === 409) {
        const value = await readJson(response);
        const code = isRecord(value) && isRecord(value.error) ? String(value.error.code) : undefined;
        return safeError(409, id, code);
      }
      await response.body?.cancel();
      return safeError(response.status, id, undefined, response.headers.get("retry-after"));
    }
    const value = accountProfile(await readJson(response), session.subject);
    if (!value) return safeError(503, id);
    return Response.json(value, { headers: privateHeaders(id) });
  } catch { return safeError(503, id); }
}
