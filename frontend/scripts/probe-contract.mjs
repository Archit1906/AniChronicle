/** Real typed browser-client proof against the isolated local Auth stack. */
import assert from "node:assert/strict";
import { randomUUID, randomBytes } from "node:crypto";
import { apiClient, fetchOrBootstrapProfile, ApiClientError } from "../lib/api-client.ts";

if (process.env.ANI_RUN_AUTH_PROOF !== "true" || process.env.APP_ENV !== "local")
  throw new Error("Explicit local proof opt-in is required");
const origin = "http://127.0.0.1:3304";
const jar = new Map();
const requests = [];
async function fetcher(path, options = {}) {
  const url = new URL(path, origin);
  assert.equal(url.origin, origin);
  const headers = new Headers(options.headers);
  if (jar.size) headers.set("Cookie", [...jar].map(([key, value]) => key + "=" + value).join("; "));
  if (options.method === "POST") {
    headers.set("Origin", origin);
    headers.set("Sec-Fetch-Site", "same-origin");
  }
  const response = await fetch(url, { ...options, headers });
  for (const cookie of response.headers.getSetCookie()) {
    const first = cookie.split(";")[0];
    const equals = first.indexOf("=");
    const name = first.slice(0, equals);
    const value = first.slice(equals + 1);
    if (!value || /Max-Age=0/i.test(cookie)) jar.delete(name);
    else jar.set(name, value);
  }
  requests.push({ path: url.pathname, status: response.status, sentId: headers.get("x-request-id"), returnedId: response.headers.get("x-request-id") });
  return response;
}

const email = "phase35-" + randomUUID() + "@example.com";
const password = randomBytes(24).toString("hex");
const signup = await fetcher("/auth/register", {
  method: "POST", body: new URLSearchParams({ email, password }), redirect: "manual",
});
assert.equal(signup.status, 303);
assert.equal(signup.headers.get("location"), "/account");
const profile = await fetchOrBootstrapProfile({ fetcher });
assert.equal(profile.revision, 1);
assert.equal((await apiClient.getMe({ fetcher })).user_id, profile.user_id);
assert.ok(requests.some(request => request.path.endsWith("/me") && request.status === 409));
assert.ok(requests.some(request => request.path.endsWith("/bootstrap") && request.status === 200));
for (const request of requests.filter(request => request.path.startsWith("/api/v1/"))) {
  assert.ok(request.sentId && request.sentId === request.returnedId);
}
assert.equal((await fetcher("/auth/logout", { method: "POST", redirect: "manual" })).status, 303);
await assert.rejects(apiClient.getMe({ fetcher }), error => error instanceof ApiClientError && error.kind === "authentication");
console.log("Real generated-type API client: registration, typed bootstrap, correlation, reads and logout PASS");
