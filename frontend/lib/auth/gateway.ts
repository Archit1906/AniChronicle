import { privateHeaders, sameOrigin, type AuthConfig } from "./config.ts";
import { accountProfile, isRecord, isUuid, type ErrorEnvelope } from "../contracts/types.ts";
import { readBoundedBody } from "../bounded-body.ts";

export function gatewayPath(method: string, segments: string[]): string | null {
  if (method === "GET" && segments.length === 1 && segments[0] === "me") return "/v1/me";
  if (method === "POST" && segments.length === 2 && segments[0] === "me" && segments[1] === "bootstrap") return "/v1/me/bootstrap";
  if (segments.some(segment => !/^[a-z0-9-]+$/i.test(segment))) return null;
  const path = segments.join("/");
  if (method === "PATCH" && path === "me") return "/v1/me";
  if (method === "GET" && ["catalog/search","catalog/candidates","library","dashboard","activity","collections","tags","franchises","releases"].includes(path)) return "/v1/" + path;
  if (method === "POST" && ["catalog/manual","library","library/bulk","collections","tags","franchises","releases"].includes(path)) return "/v1/" + path;
  if (method === "GET" && segments.length === 5 && segments[0] === "catalog" && segments[1] === "candidates") {
    const [, , provider, kind, sourceId] = segments;
    const validKitsu = provider === "kitsu" && ["anime","manga"].includes(kind) && /^[1-9][0-9]{0,15}$/.test(sourceId);
    const validWiki = provider === "wikidata" && ["anime","manga","manhwa","manhua"].includes(kind) && /^Q[1-9][0-9]{0,15}$/.test(sourceId);
    return validKitsu || validWiki ? "/v1/" + path : null;
  }
  if (segments.length === 3 && segments[0] === "catalog" && isUuid(segments[2]) &&
    ((segments[1] === "titles" && method === "GET") || (segments[1] === "manual" && method === "PATCH"))) return "/v1/" + path;
  if (segments.length === 4 && segments[0] === "catalog" && segments[1] === "titles" && isUuid(segments[2]) && segments[3] === "units" && ["GET","POST"].includes(method)) return "/v1/" + path;
  if (segments.length === 5 && segments[0] === "catalog" && segments[1] === "titles" && isUuid(segments[2]) && segments[3] === "units" && isUuid(segments[4]) && method === "PATCH") return "/v1/" + path;
  if (segments[0] === "sessions" && isUuid(segments[1]) && segments.length === 4 && segments[2] === "progress" && segments[3] === "preview" && method === "POST") return "/v1/" + path;
  if (segments.length===4 && segments[0]==="catalog" && segments[1]==="titles" && isUuid(segments[2]) && segments[3]==="refresh" && ["GET","POST"].includes(method)) return "/v1/"+path;
  if (segments[0]==="collections" && isUuid(segments[1])) {
    if (segments.length===2 && ["GET","PATCH","DELETE"].includes(method)) return "/v1/"+path;
    if (segments.length===4 && segments[2]==="items" && isUuid(segments[3]) && ["POST","DELETE"].includes(method)) return "/v1/"+path;
  }
  if (segments[0]==="tags" && isUuid(segments[1]) && segments.length===2 && ["PATCH","DELETE"].includes(method)) return "/v1/"+path;
  if (segments[0]==="franchises" && isUuid(segments[1])) {
    if (segments.length===2 && ["GET","PATCH"].includes(method)) return "/v1/"+path;
    if (segments.length===3 && segments[2]==="relations" && method==="POST") return "/v1/"+path;
    if (segments.length===4 && isUuid(segments[3]) && ((segments[2]==="relations" && ["PATCH","DELETE"].includes(method)) || (segments[2]==="titles" && method==="DELETE"))) return "/v1/"+path;
  }
  if (segments[0]==="releases" && isUuid(segments[1]) && segments.length===2 && method==="PATCH") return "/v1/"+path;
  if (segments[0] === "library" && isUuid(segments[1])) {
    if (segments.length === 2 && ["GET","PATCH","DELETE"].includes(method)) return "/v1/" + path;
    if (segments.length === 3 && segments[2] === "sessions" && ["GET","POST"].includes(method)) return "/v1/" + path;
    if (segments.length===4 && segments[2]==="tags" && isUuid(segments[3]) && ["POST","DELETE"].includes(method)) return "/v1/"+path;
  }
  if (segments[0] === "sessions" && isUuid(segments[1]) && segments.length === 3 &&
    ((segments[2] === "progress" && ["GET","POST"].includes(method)) || (segments[2] === "complete" && method === "POST"))) return "/v1/" + path;
  return null;
}

export function gatewayRequestAllowed(request: Request, config: AuthConfig): boolean {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api\/v1\//, "");
  const page = ["limit","cursor"];
  let allowed: string[] = [];
  if (request.method === "GET") {
    if (path === "catalog/search") allowed = [...page,"query","medium","reading_type","sort"];
    else if (path === "catalog/candidates") allowed = ["query","media_type","offset","limit"];
    else if (path === "library") allowed = [...page,"query","medium","reading_type","status","genre","sort","favorite","tag_id","collection_id"];
    else if (["collections","tags","franchises"].includes(path)) allowed = page;
    else if (path === "releases") allowed = [...page,"from_date","to_date","medium","tracked_only","include_unknown","title_id"];
    else if (path === "activity") allowed = [...page,"from_date","to_date","medium","title_id","session_id","action","unknown_date"];
    else if (/(\/units|\/sessions|\/progress)$/.test(path)) allowed = page;
  } else if (request.method === "DELETE") {
    allowed=["operation_id","expected_revision","confirm"];
    if (path.startsWith("collections/") && path.includes("/items/")) allowed=["operation_id","expected_revision","entry_revision"];
    if (path.startsWith("library/") && path.includes("/tags/")) allowed=["operation_id","expected_revision","tag_revision"];
  }
  if (url.search.length > 2048 || [...url.searchParams].some(([name,value]) => !allowed.includes(name) || value.length > 512 || url.searchParams.getAll(name).length !== 1)) return false;
  return request.method === "GET" || (
    ["POST","PATCH","DELETE"].includes(request.method) && sameOrigin(request.headers, config.appOrigin) &&
    request.headers.get("x-ani-csrf") === "1"
  );
}

export async function emptyRequestBody(request: Request): Promise<boolean> {
  return await readBoundedBody(request.body, 0) === "";
}

export function safeError(status: number, id: string, code?: string, retryAfter?: string | null): Response {
  const errors: Record<number, [string, string]> = {
    401: ["UNAUTHENTICATED", "Sign in to continue."],
    403: ["FORBIDDEN", "Request is not permitted."],
    404: ["NOT_FOUND", "Requested endpoint is unavailable."],
    405: ["METHOD_NOT_ALLOWED", "Request method is not permitted."],
    408: ["REQUEST_TIMEOUT", "The request timed out."],
    409: ["BOOTSTRAP_REQUIRED", "Create your profile to continue."],
    422: ["INVALID_REQUEST", "Invalid profile request."],
    413: ["PAYLOAD_TOO_LARGE", "The request exceeds the allowed size."],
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
  const data = await readBoundedBody(response.body, 65536);
  if (data === null) throw new Error("Invalid or oversized response body");
  return JSON.parse(data);
}

export async function forwardProfile(
  config: AuthConfig, path: string, method: string, session: { subject: string; accessToken: string }, id: string,
  fetcher: typeof fetch = fetch,
): Promise<Response> {
  // Defense in depth: only fixed foundation routes may reach the upstream.
  if (!((method==="GET"&&path==="/v1/me")||(method==="POST"&&path==="/v1/me/bootstrap"))) return safeError(404, id);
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

const domainMessages: Record<string,string> = {
  BOOTSTRAP_REQUIRED: "Create your profile to continue.",
  REVISION_CONFLICT: "This record changed. Refresh and review your edits.",
  OPERATION_ID_REUSED: "This operation ID belongs to another request.",
  PROVIDER_DISABLED: "Automatic discovery is unavailable. Add a manual title.",
  SESSION_ALREADY_OPEN: "This title already has an open session.",
  SESSION_CLOSED: "This tracking pass is closed.",
  START_SESSION_REQUIRED: "Start another viewing or reading pass.",
  STALE_CORRECTION: "This unit has changed. Review its latest history.",
  INVALID_REQUEST: "Check the requested fields or unit.",
};

export async function forwardCore(config: AuthConfig, path: string, request: Request,
  session: {subject:string;accessToken:string}, id: string, fetcher: typeof fetch = fetch): Promise<Response> {
  if(gatewayPath(request.method,path.replace(/^\/v1\//,"").split("/"))!==path || !gatewayRequestAllowed(request,config)) return safeError(403,id);
  try {
    const upstream=new URL(path,config.backendOrigin);
    upstream.search=new URL(request.url).search;
    const headers:Record<string,string>={Authorization:"Bearer "+session.accessToken,"X-Request-ID":id,Accept:"application/json"};
    let body:string|undefined;
    if(request.method==="POST"||request.method==="PATCH"){
      if(request.headers.get("content-type")?.split(";")[0].trim()!=="application/json")return safeError(422,id);
      const raw=await readBoundedBody(request.body,65536);
      if(raw===null)return safeError(413,id);
      try{if(!isRecord(JSON.parse(raw)))return safeError(422,id);}catch{return safeError(422,id);}
      body=raw;headers["Content-Type"]="application/json";
    }else if(!await emptyRequestBody(request))return safeError(422,id);
    const response=await fetcher(upstream,{method:request.method,headers,body,cache:"no-store",redirect:"error",signal:AbortSignal.timeout(15000)});
    const raw=await readBoundedBody(response.body,2_000_000,15000);
    if(raw===null)return safeError(503,id);
    let value:unknown;
    try{value=JSON.parse(raw);}catch{return safeError(503,id);}
    if(!response.ok){
      const error=isRecord(value)&&isRecord(value.error)?value.error:{};
      const code=typeof error.code==="string"&&Object.hasOwn(domainMessages,error.code)?error.code:undefined;
      if(code){
        const d=error.details;
        const details=isRecord(d)&&typeof d.resource_type==="string"&&/^[a-z_]{1,80}$/.test(d.resource_type)&&typeof d.expected_revision==="number"&&Number.isSafeInteger(d.expected_revision)&&d.expected_revision>0&&typeof d.current_revision==="number"&&Number.isSafeInteger(d.current_revision)&&d.current_revision>0&&["review","refresh"].includes(String(d.retry_mode))?d:null;
        return Response.json({error:{code,message:domainMessages[code],request_id:id,details,field_errors:null}},{status:response.status,headers:privateHeaders(id)});
      }
      return safeError(response.status,id,undefined,response.headers.get("retry-after"));
    }
    if(!isRecord(value))return safeError(503,id);
    if(path==="/v1/me"){
      const profile=accountProfile(value,session.subject);
      if(!profile)return safeError(503,id);
      return Response.json(profile,{status:response.status,headers:privateHeaders(id)});
    }
    return Response.json(value,{status:response.status,headers:privateHeaders(id)});
  }catch{return safeError(503,id);}
}
