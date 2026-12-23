import { test } from "node:test";
import assert from "node:assert/strict";
import { authConfig, sameOrigin } from "../lib/auth/config.ts";
import { gatewayPath, gatewayRequestAllowed, emptyRequestBody, forwardProfile } from "../lib/auth/gateway.ts";

const token = "synthetic-access-token";
const subject = "123e4567-e89b-12d3-a456-426614174000";
const env = {
  APP_ENV: "test", APP_ORIGIN: "http://localhost:3000",
  BACKEND_API_BASE_URL: "http://127.0.0.1:8000",
  NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:54321",
  NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_synthetic",
};
const config = authConfig(env);

test("origin configuration and credential boundaries", () => {
  assert.equal(config.secureCookies, false);
  assert.equal(authConfig({}), null);
  for (const change of [
    { NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: "sb_secret_synthetic" },
    { NEXT_PUBLIC_SUPABASE_URL: "http://malicious.invalid" },
    { BACKEND_API_BASE_URL: "http://127.0.0.1:8000/path" },
    { APP_ORIGIN: "http://user:pass@localhost:3000" },
    { APP_ENV: "production", DEV_FIXTURE_MODE: "true" },
    { APP_ENV: "production" },
  ]) assert.throws(() => authConfig({ ...env, ...change }));
});

test("unsafe methods need exact origin, fetch metadata and a same-origin header", () => {
  const request = (headers, url = env.APP_ORIGIN + "/api/v1/me/bootstrap") => new Request(url, { method: "POST", headers });
  const allowed = { Origin: env.APP_ORIGIN, "Sec-Fetch-Site": "same-origin", "X-Ani-CSRF": "1" };
  assert.equal(gatewayRequestAllowed(request(allowed), config), true);
  assert.equal(sameOrigin(new Headers(allowed), config.appOrigin), true);
  for (const changed of [
    { ...allowed, Origin: "https://attacker.invalid" },
    { ...allowed, Origin: "null" },
    { ...allowed, "Sec-Fetch-Site": "cross-site" },
    { ...allowed, "X-Ani-CSRF": "" },
    {},
  ]) assert.equal(gatewayRequestAllowed(request(changed), config), false);
  assert.equal(gatewayRequestAllowed(request(allowed, env.APP_ORIGIN + "/api/v1/me/bootstrap?url=x"), config), false);
});

test("only the exact authorized route and method combinations resolve", () => {
  assert.equal(gatewayPath("GET", ["me"]), "/v1/me");
  assert.equal(gatewayPath("POST", ["me", "bootstrap"]), "/v1/me/bootstrap");
  for (const [method, path] of [
    ["GET", ["me", "bootstrap"]], ["POST", ["me"]], ["DELETE", ["me"]],
    ["GET", ["https://attacker.invalid"]], ["GET", ["me", ".."]], ["GET", ["dev", "metadata", "search"]],
  ]) assert.equal(gatewayPath(method, path), null);
});

test("bootstrap rejects browser-supplied ownership or other request body", async () => {
  const url = config.appOrigin + "/api/v1/me/bootstrap";
  assert.equal(await emptyRequestBody(new Request(url, { method: "POST" })), true);
  assert.equal(await emptyRequestBody(new Request(url, { method: "POST", body: '{"user_id":"someone-else"}' })), false);
});

test("gateway forwards verified bearer only to fixed origin and strips upstream fields", async () => {
  const response = await forwardProfile(config, "/v1/me", "GET", { subject, accessToken: token }, "test-id", async (url, init) => {
    assert.equal(String(url), env.BACKEND_API_BASE_URL + "/v1/me");
    assert.equal(init.headers.Authorization, "Bearer " + token);
    assert.equal(init.headers["X-Request-ID"], "test-id");
    assert.equal(init.cache, "no-store");
    assert.equal(init.redirect, "error");
    return Response.json({ user_id: subject, display_name: "Fictional user", theme: "system", time_zone: "UTC", account_state: "active", revision: 1, extra_private: token });
  });
  assert.equal(response.status, 200);
  assert.match(response.headers.get("cache-control"), /private, no-store/);
  assert.equal(response.headers.get("x-request-id"), "test-id");
  const data = await response.json();
  assert.equal(data.user_id, subject);
  assert.equal("extra_private" in data, false);
  assert.doesNotMatch(JSON.stringify(data), new RegExp(token));
});

test("gateway rejects upstream redirects, mismatched identities and private errors", async () => {
  const session = { subject, accessToken: token };
  const payloads = [
    new Response(null, { status: 302, headers: { Location: "https://attacker.invalid" } }),
    Response.json({ user_id: "another", display_name: token }, { status: 200 }),
    new Response(token, { status: 500 }),
  ];
  for (const payload of payloads) {
    const response = await forwardProfile(config, "/v1/me", "GET", session, "id", async () => payload);
    assert.equal(response.status, 503);
    assert.doesNotMatch(await response.text(), new RegExp(token));
    assert.match(response.headers.get("cache-control"), /no-store/);
    assert.equal(response.headers.get("location"), null);
  }
  let called = false;
  const response = await forwardProfile(config, "https://attacker.invalid", "GET", session, "id", async () => { called = true; throw Error(); });
  assert.equal(response.status, 404);
  assert.equal(called, false);
});

test("only typed bootstrap-required conflict is forwarded safely", async () => {
  const response = await forwardProfile(config, "/v1/me", "GET", { subject, accessToken: token }, "id",
    async () => Response.json({ error: { code: "BOOTSTRAP_REQUIRED", message: token } }, { status: 409 }));
  assert.equal(response.status, 409);
  const data = await response.json();
  assert.equal(data.error.code, "BOOTSTRAP_REQUIRED");
  assert.doesNotMatch(JSON.stringify(data), new RegExp(token));
});


test("candidate query forwarding accepts only bounded search parameters", () => {
  const root=env.APP_ORIGIN + "/api/v1/catalog/candidates";
  assert.equal(gatewayRequestAllowed(new Request(root + "?query=Garden&media_type=anime&offset=10&limit=5"), config), true);
  for (const invalid of ["?query=Garden&url=https://evil.invalid", "?query=one&query=two", "?limit="+"x".repeat(513)]) {
    assert.equal(gatewayRequestAllowed(new Request(root+invalid), config), false);
  }
});

test("advanced unit, range and activity requests use the bounded authenticated allowlist", () => {
  const title = ["catalog","titles",subject,"units"];
  const preview = ["sessions",subject,"progress","preview"];
  assert.equal(gatewayPath("POST",title),"/v1/"+title.join("/"));
  assert.equal(gatewayPath("PATCH",[...title,subject]),"/v1/"+[...title,subject].join("/"));
  assert.equal(gatewayPath("POST",preview),"/v1/"+preview.join("/"));
  assert.equal(gatewayPath("GET",preview),null);
  assert.equal(gatewayPath("DELETE",[...title,subject]),null);
  const url = config.appOrigin+"/api/v1/activity";
  assert.equal(gatewayRequestAllowed(new Request(url+"?medium=reading&title_id="+subject+"&action=complete&unknown_date=true"),config),true);
  assert.equal(gatewayRequestAllowed(new Request(url+"?user_id="+subject),config),false);
  assert.equal(gatewayRequestAllowed(new Request(url+"?action=complete&action=skip"),config),false);
  const unsafe = config.appOrigin+"/api/v1/"+preview.join("/");
  assert.equal(gatewayRequestAllowed(new Request(unsafe,{method:"POST"}),config),false);
});

test("Phase 6B organization and release routes preserve exact path and query boundaries", () => {
  assert.equal(gatewayPath("POST",["library","bulk"]),"/v1/library/bulk");
  assert.equal(gatewayPath("DELETE",["collections",subject,"items",subject]),"/v1/collections/"+subject+"/items/"+subject);
  assert.equal(gatewayPath("DELETE",["library",subject,"tags",subject]),"/v1/library/"+subject+"/tags/"+subject);
  assert.equal(gatewayPath("POST",["franchises",subject,"relations"]),"/v1/franchises/"+subject+"/relations");
  assert.equal(gatewayPath("DELETE",["library","bulk"]),null);
  assert.equal(gatewayPath("POST",["reminders"]),null);
  assert.equal(gatewayPath("PATCH",["releases","invalid"]),null);
  assert.equal(gatewayRequestAllowed(new Request(config.appOrigin+"/api/v1/releases?medium=reading&tracked_only=true&include_unknown=true"),config),true);
  assert.equal(gatewayRequestAllowed(new Request(config.appOrigin+"/api/v1/releases?owner_user_id="+subject),config),false);
  assert.equal(gatewayRequestAllowed(new Request(config.appOrigin+"/api/v1/library?favorite=true&tag_id="+subject),config),true);
});
