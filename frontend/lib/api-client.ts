/** Typed same-origin client for actual gateway endpoints only. */

import { accountProfile, isRecord, isUuid, type AccountProfile, type ApiError } from "./contracts/types.ts";
import { readBoundedBody } from "./bounded-body.ts";
import type { components } from "./contracts/foundation.generated";

export type ApiFailureKind = "authentication" | "permission" | "validation" | "conflict" | "rate-limit" | "unavailable" | "request" | "network" | "invalid-response";
const messages: Record<ApiFailureKind, string> = {
  authentication: "Sign in to continue.",
  permission: "Request is not permitted.",
  validation: "Check the request and try again.",
  conflict: "The request conflicts with the current resource state.",
  "rate-limit": "Too many requests. Try again later.",
  unavailable: "The service is temporarily unavailable.",
  request: "The request failed.",
  network: "Could not contact the service.",
  "invalid-response": "The service returned an unexpected response.",
};

function kind(status: number): ApiFailureKind {
  if (status === 401) return "authentication";
  if (status === 403) return "permission";
  if (status === 422 || status === 400 || status === 413) return "validation";
  if (status === 409) return "conflict";
  if (status === 429) return "rate-limit";
  if (status >= 500 || status === 408) return "unavailable";
  return "request";
}

export class ApiClientError extends Error {
  readonly kind: ApiFailureKind;
  readonly status: number;
  readonly error: ApiError;
  readonly retryAfter: number | null;
  constructor(
    kind: ApiFailureKind,
    status: number,
    error: ApiError,
    retryAfter: number | null = null,
  ) {
    super(messages[kind]);
    this.name = "ApiClientError";
    this.kind = kind;
    this.status = status;
    this.error = error;
    this.retryAfter = retryAfter;
  }
}

function safeCode(value: unknown): value is string {
  return typeof value === "string" && /^[A-Z0-9_]{1,80}$/.test(value);
}

function errorFrom(value: unknown, status: number, id: string): ApiError {
  const raw = isRecord(value) && isRecord(value.error) ? value.error : {};
  const field_errors = Array.isArray(raw.field_errors) ? raw.field_errors.slice(0, 20).flatMap(field => {
    if (!isRecord(field) || typeof field.field !== "string" || typeof field.code !== "string" ||
        !/^[a-zA-Z_0-9.]{1,200}$/.test(field.field) || !/^[a-z_0-9]{1,80}$/.test(field.code)) return [];
    return [{ field: field.field, code: field.code, message: "Invalid field." }];
  }) : null;
  const details = raw.details;
  const conflict = isRecord(details) && typeof details.resource_type === "string" &&
    /^[a-z_]{1,80}$/.test(details.resource_type) &&
    typeof details.expected_revision === "number" && Number.isSafeInteger(details.expected_revision) && details.expected_revision > 0 &&
    typeof details.current_revision === "number" && Number.isSafeInteger(details.current_revision) && details.current_revision > 0 &&
    (details.retry_mode === "review" || details.retry_mode === "refresh")
    ? { resource_type: details.resource_type, expected_revision: details.expected_revision,
      current_revision: details.current_revision, retry_mode: details.retry_mode as "review" | "refresh" } : null;
  return {
    code: safeCode(raw.code) ? raw.code : "REQUEST_FAILED",
    message: messages[kind(status)], request_id: id, field_errors, details: conflict,
  };
}

export type ApiOptions = { signal?: AbortSignal; timeoutMs?: number; fetcher?: typeof fetch };
async function profileRequest(method: "GET" | "POST", options: ApiOptions): Promise<AccountProfile> {
  const id = crypto.randomUUID();
  const signal = AbortSignal.any([AbortSignal.timeout(options.timeoutMs ?? 8000), ...(options.signal ? [options.signal] : [])]);
  const path = method === "GET" ? "/api/v1/me" : "/api/v1/me/bootstrap";
  const headers: Record<string, string> = { Accept: "application/json", "X-Request-ID": id };
  if (method === "POST") headers["X-Ani-CSRF"] = "1";
  let response: Response;
  try {
    response = await (options.fetcher ?? fetch)(path, { method, headers, cache: "no-store", credentials: "same-origin", redirect: "error", signal });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiClientError("network", 0, { code: "NETWORK_ERROR", message: messages.network, request_id: id, field_errors: null, details: null });
  }
  const returnedId = response.headers.get("x-request-id");
  const requestId = isUuid(returnedId) ? returnedId : id;
  let data: unknown;
  try {
    const content = await readBoundedBody(response.body, 65536, options.timeoutMs ?? 8000);
    data = content === null ? null : JSON.parse(content);
  } catch { data = null; }
  if (options.signal?.aborted) throw options.signal.reason;
  if (!response.ok) {
    const retry = response.headers.get("retry-after");
    const retryAfter = retry !== null && /^\d{1,6}$/.test(retry) ? Number(retry) : null;
    throw new ApiClientError(kind(response.status), response.status, errorFrom(data, response.status, requestId), retryAfter);
  }
  const profile = accountProfile(data);
  if (!profile) throw new ApiClientError("invalid-response", response.status, { code: "INVALID_RESPONSE", message: messages["invalid-response"], request_id: requestId, field_errors: null, details: null });
  return profile;
}

export const apiClient = {
  getMe: (options: ApiOptions = {}) => profileRequest("GET", options),
  bootstrapMe: (options: ApiOptions = {}) => profileRequest("POST", options),
};

export async function fetchOrBootstrapProfile(options: ApiOptions = {}): Promise<AccountProfile> {
  try { return await apiClient.getMe(options); }
  catch (error) {
    if (error instanceof ApiClientError && error.status === 409 && error.error.code === "BOOTSTRAP_REQUIRED")
      return await apiClient.bootstrapMe(options);
    throw error;
  }
}

type Schema = components["schemas"];
type Query = Record<string,string|number|boolean|undefined|null>;

async function domainRequest<T>(path:string, method:"GET"|"POST"|"PATCH"|"DELETE", body?:unknown, query:Query={}, signal?:AbortSignal):Promise<T>{
  const url = new URLSearchParams();
  for(const [key,value] of Object.entries(query))if(value!==null&&value!==undefined&&value!=="")url.set(key,String(value));
  const requestId=crypto.randomUUID();
  const headers:Record<string,string>={Accept:"application/json","X-Request-ID":requestId};
  if(method!=="GET")headers["X-Ani-CSRF"]="1";
  if(body!==undefined)headers["Content-Type"]="application/json";
  let response:Response;
  try{
    response=await fetch("/api/v1"+path+(url.size?"?"+url:""),{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:"no-store",credentials:"same-origin",redirect:"error",signal:AbortSignal.any([AbortSignal.timeout(20000),...(signal?[signal]:[])])});
  }catch(error){
    if(signal?.aborted)throw error;
    throw new ApiClientError("network",0,{code:"NETWORK_ERROR",message:messages.network,request_id:requestId,field_errors:null,details:null});
  }
  const responseId=response.headers.get("x-request-id");const id=isUuid(responseId)?responseId:requestId;
  let value:unknown;
  try{const raw=await readBoundedBody(response.body,2_000_000,15000);value=raw===null?null:JSON.parse(raw);}catch{value=null;}
  if(!response.ok)throw new ApiClientError(kind(response.status),response.status,errorFrom(value,response.status,id));
  if(!isRecord(value))throw new ApiClientError("invalid-response",response.status,{code:"INVALID_RESPONSE",message:messages["invalid-response"],request_id:id,field_errors:null,details:null});
  return value as T;
}
export const coreApi={
  candidates: (query: Query, signal?: AbortSignal) => domainRequest<Schema["CandidatePage"]>(
    "/catalog/candidates", "GET", undefined, query, signal
  ),
  candidate: (source: Schema["SourceReference-Output"], signal?: AbortSignal) => domainRequest<Schema["CatalogueCandidate"]>(
    "/catalog/candidates/" + [source.provider, source.source_type, source.source_id].map(encodeURIComponent).join("/"),
    "GET", undefined, {}, signal
  ),
  catalogue:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_TitleSummary_"]>("/catalog/search","GET",undefined,query,signal),
  title:(id:string,signal?:AbortSignal)=>domainRequest<Schema["TitleDetail"]>(`/catalog/titles/${id}`,"GET",undefined,{},signal),
  units:(id:string,query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_Unit_"]>(`/catalog/titles/${id}/units`,"GET",undefined,query,signal),
  createUnit:(titleId:string,body:Schema["UnitCreate"])=>domainRequest<Schema["Unit"]>(`/catalog/titles/${titleId}/units`,"POST",body),
  patchUnit:(titleId:string,unitId:string,body:Schema["UnitPatch"])=>domainRequest<Schema["Unit"]>(`/catalog/titles/${titleId}/units/${unitId}`,"PATCH",body),
  rangePreview:(id:string,body:Schema["RangePreview"])=>domainRequest<Schema["RangePreviewResult"]>(`/sessions/${id}/progress/preview`,"POST",body),
  manual:(body:Schema["ManualCreate"])=>domainRequest<Schema["ManualResult"]>("/catalog/manual","POST",body),
  editManual:(id:string,body:Schema["ManualPatch"])=>domainRequest<Schema["ManualResult"]>(`/catalog/manual/${id}`,"PATCH",body),
  library:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_LibraryEntry_"]>("/library","GET",undefined,query,signal),
  add:(body:Schema["LibraryAdd"])=>domainRequest<Schema["LibraryResult"]>("/library","POST",body),
  edit:(id:string,body:Schema["LibraryPatch"])=>domainRequest<Schema["LibraryResult"]>(`/library/${id}`,"PATCH",body),
  remove:(id:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["OperationReceipt"]>(`/library/${id}`,"DELETE",undefined,{...body,confirm:true}),
  sessions:(id:string,query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_Session_"]>(`/library/${id}/sessions`,"GET",undefined,query,signal),
  start:(id:string,body:Schema["SessionStart"])=>domainRequest<Schema["Session"]>(`/library/${id}/sessions`,"POST",body),
  progress:(id:string,query:Query={},signal?:AbortSignal)=>domainRequest<Schema["SessionProgress"]>(`/sessions/${id}/progress`,"GET",undefined,query,signal),
  log:(id:string,body:Schema["ProgressCommand"])=>domainRequest<Schema["ProgressResult"]>(`/sessions/${id}/progress`,"POST",body),
  complete:(id:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["Session"]>(`/sessions/${id}/complete`,"POST",body),
  dashboard:(signal?:AbortSignal)=>domainRequest<Schema["Dashboard"]>("/dashboard","GET",undefined,{},signal),
  activity:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_ActivityEvent_"]>("/activity","GET",undefined,query,signal),
  collections:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_CollectionSummary_"]>("/collections","GET",undefined,query,signal),
  collection:(id:string,signal?:AbortSignal)=>domainRequest<Schema["Collection"]>(`/collections/${id}`,"GET",undefined,{},signal),
  createCollection:(body:Schema["CollectionCreate"])=>domainRequest<Schema["Collection"]>("/collections","POST",body),
  patchCollection:(id:string,body:Schema["CollectionPatch"])=>domainRequest<Schema["Collection"]>(`/collections/${id}`,"PATCH",body),
  deleteCollection:(id:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["OperationReceipt"]>(`/collections/${id}`,"DELETE",undefined,{...body,confirm:true}),
  tags:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_Tag_"]>("/tags","GET",undefined,query,signal),
  createTag:(body:Schema["NamedCreate"])=>domainRequest<Schema["Tag"]>("/tags","POST",body),
  patchTag:(id:string,body:Schema["NamedPatch"])=>domainRequest<Schema["Tag"]>(`/tags/${id}`,"PATCH",body),
  deleteTag:(id:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["OperationReceipt"]>(`/tags/${id}`,"DELETE",undefined,{...body,confirm:true}),
  bulk:(body:Schema["BulkLibraryCommand"])=>domainRequest<Schema["BulkLibraryResult"]>("/library/bulk","POST",body),
  franchises:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_FranchiseSummary_"]>("/franchises","GET",undefined,query,signal),
  franchise:(id:string,signal?:AbortSignal)=>domainRequest<Schema["Franchise"]>(`/franchises/${id}`,"GET",undefined,{},signal),
  createFranchise:(body:Schema["FranchiseCreate"])=>domainRequest<Schema["Franchise"]>("/franchises","POST",body),
  renameFranchise:(id:string,body:Schema["NamedPatch"])=>domainRequest<Schema["Franchise"]>(`/franchises/${id}`,"PATCH",body),
  addRelation:(id:string,body:Schema["RelationCreate"])=>domainRequest<Schema["Franchise"]>(`/franchises/${id}/relations`,"POST",body),
  patchRelation:(id:string,rid:string,body:Schema["RelationPatch"])=>domainRequest<Schema["Franchise"]>(`/franchises/${id}/relations/${rid}`,"PATCH",body),
  deleteRelation:(id:string,rid:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["Franchise"]>(`/franchises/${id}/relations/${rid}`,"DELETE",undefined,{...body,confirm:true}),
  removeFranchiseTitle:(id:string,tid:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["Franchise"]>(`/franchises/${id}/titles/${tid}`,"DELETE",undefined,{...body,confirm:true}),
  releases:(query:Query={},signal?:AbortSignal)=>domainRequest<Schema["Page_Release_"]>("/releases","GET",undefined,query,signal),
  createRelease:(body:Schema["ReleaseCreate"])=>domainRequest<Schema["Page_Release_"]["items"][number]>("/releases","POST",body),
  patchRelease:(id:string,body:Schema["ReleasePatch"])=>domainRequest<Schema["Page_Release_"]["items"][number]>(`/releases/${id}`,"PATCH",body),
  metadataStatus:(id:string,signal?:AbortSignal)=>domainRequest<Schema["MetadataRefreshResult"]>(`/catalog/titles/${id}/refresh`,"GET",undefined,{},signal),
  refreshMetadata:(id:string,body:Schema["RevisionCommand"])=>domainRequest<Schema["MetadataRefreshResult"]>(`/catalog/titles/${id}/refresh`,"POST",body),
  profile:(body:Schema["PreferencesPatch"])=>domainRequest<AccountProfile>("/me","PATCH",body),
};
