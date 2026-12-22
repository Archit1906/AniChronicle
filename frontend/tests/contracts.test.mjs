import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { apiClient, ApiClientError, fetchOrBootstrapProfile } from "../lib/api-client.ts";
import { createFixtureService, placeholderArtwork } from "../lib/fixture-service.ts";
import { fixtureMode } from "../lib/fixture-mode.ts";
import { gatewayPath } from "../lib/auth/gateway.ts";

const subject = "123e4567-e89b-12d3-a456-426614174000";
const profile = { user_id: subject, display_name: "Fictional member", time_zone: "UTC", theme: "system", account_state: "active", revision: 1 };

test("typed client fetches and safely bootstraps an owner profile through the gateway", async () => {
  const calls = [];
  const value = await fetchOrBootstrapProfile({ fetcher: async (url, init) => {
    calls.push(url);
    assert.equal(init.credentials, "same-origin");
    assert.equal(init.cache, "no-store");
    assert.equal(init.redirect, "error");
    const id = init.headers["X-Request-ID"];
    assert.match(id, /^[a-f0-9-]{36}$/);
    if (url.endsWith("/bootstrap")) {
      assert.equal(init.method, "POST");
      assert.equal(init.headers["X-Ani-CSRF"], "1");
      return Response.json(profile, { headers: { "X-Request-ID": id } });
    }
    return Response.json({ error: { code: "BOOTSTRAP_REQUIRED", message: "ignored", request_id: id } }, { status: 409, headers: { "X-Request-ID": id } });
  } });
  assert.deepEqual(value, profile);
  assert.deepEqual(calls, ["/api/v1/me", "/api/v1/me/bootstrap"]);
});

test("typed errors retain correlation, validation, conflict and retry data without upstream messages", async () => {
  for (const [status, code, expected] of [
    [401, "UNAUTHENTICATED", "authentication"],
    [403, "FORBIDDEN", "permission"],
    [422, "INVALID_REQUEST", "validation"],
    [409, "REVISION_CONFLICT", "conflict"],
    [429, "RATE_LIMITED", "rate-limit"],
    [503, "SERVICE_UNAVAILABLE", "unavailable"],
  ]) {
    await assert.rejects(apiClient.getMe({ fetcher: async (_, init) => Response.json({
      error: { code, message: "unsafe private upstream message", request_id: init.headers["X-Request-ID"],
        field_errors: [{ field: "body.rating", code: "invalid", message: "private" }],
        details: { resource_type: "library_entry", expected_revision: 1, current_revision: 2, retry_mode: "review" } },
    }, { status, headers: { "X-Request-ID": init.headers["X-Request-ID"], "Retry-After": "20" } }) }), error => {
      assert.ok(error instanceof ApiClientError);
      assert.equal(error.kind, expected);
      assert.equal(error.error.code, code);
      assert.equal(error.status, status);
      assert.equal(error.retryAfter, 20);
      assert.equal(error.error.field_errors[0].field, "body.rating");
      assert.equal(error.error.details.current_revision, 2);
      assert.doesNotMatch(error.message, /private/);
      assert.doesNotMatch(JSON.stringify(error.error), /private/);
      return true;
    });
  }
});

test("network failure and response validation do not silently use fixtures", async () => {
  await assert.rejects(apiClient.getMe({ fetcher: async () => { throw Error("network"); } }), error => error.kind === "network");
  await assert.rejects(apiClient.getMe({ fetcher: async () => Response.json({ user_id: "fake" }) }), error => error.kind === "invalid-response");
  let called = 0;
  await assert.rejects(fetchOrBootstrapProfile({ fetcher: async () => {
    called++;
    return Response.json({ error: { code: "REVISION_CONFLICT" } }, { status: 409 });
  } }), error => error.kind === "conflict");
  assert.equal(called, 1);
});

test("fixture mode is opt-in local/test only and data covers expected states", () => {
  assert.equal(createFixtureService({}), null);
  for (const env of [
    { APP_ENV: "preview", DEV_FIXTURE_MODE: "true" },
    { APP_ENV: "production", DEV_FIXTURE_MODE: "true" },
    { APP_ENV: "local", DEV_FIXTURE_MODE: "true", NODE_ENV: "production" },
    { DEV_FIXTURE_MODE: "true" },
  ]) assert.throws(() => fixtureMode(env));
  const fixture = createFixtureService({ APP_ENV: "test", DEV_FIXTURE_MODE: "true", NODE_ENV: "test" });
  assert.ok(fixture);
  assert.equal(fixture.get("dashboard", "loading").status, "loading");
  assert.equal(fixture.get("dashboard", "error").error.code, "PROVIDER_DISABLED");
  assert.deepEqual(fixture.get("emptyLibrary").data.items, []);
  assert.equal(fixture.get("animeCatalogue").data.items[0].episode_total, 12);
  assert.equal(fixture.get("animeCatalogue").data.items[0].release_status, "completed");
  assert.deepEqual(fixture.get("readingCatalogue").data.items.map(title => title.reading_type), ["manga", "manhwa", "manhua"]);
  assert.equal(fixture.get("readingCatalogue").data.items[0].chapter_total, null);
  assert.equal(fixture.get("sessionProgress").data.items[0].display_label, "12.5");
  assert.equal(fixture.get("mediaDetail").data.cover_url, null);
  assert.match(placeholderArtwork, /^\/fixtures\//);
  assert.equal(fixture.capabilities().myanimelist, false);
  const copy = fixture.get("library").data;
  copy.items.length = 0;
  assert.equal(fixture.get("library").data.items.length, 1);
});

test("gateway allowlist matches pinned authenticated implemented routes and excludes draft endpoints", async () => {
  const foundation = JSON.parse(await readFile(new URL("../contracts/openapi.json", import.meta.url), "utf8"));
  const draft = JSON.parse(await readFile(new URL("../contracts/draft-openapi.json", import.meta.url), "utf8"));
  const implemented = [];
  for (const [path, methods] of Object.entries(foundation.paths)) {
    for (const [method, operation] of Object.entries(methods)) {
      const concrete = path.replace("{provider}","kitsu").replace("{source_type}","anime").replace("{source_id}","42").replace(/\{[^}]+\}/g, subject);
      const segments = concrete.replace(/^\/v1\//, "").split("/");
      if (operation.security?.some(scheme => "SupabaseBearer" in scheme)) {
        assert.equal(gatewayPath(method.toUpperCase(), segments), concrete);
        implemented.push([method, path]);
      } else assert.equal(gatewayPath(method.toUpperCase(), segments), null);
    }
  }
  assert.ok(implemented.some(([method,path])=>method==="post"&&path==="/v1/catalog/manual"));
  for (const [path, methods] of Object.entries(draft.paths)) {
    for (const method of Object.keys(methods))
      assert.equal(gatewayPath(method.toUpperCase(), path.replace(/^\/v1\//, "").replace(/\{[^}]+\}/g, subject).split("/")), null);
  }
});



test("Kitsu candidate routes accept only valid namespaced identities", () => {
  assert.equal(gatewayPath("GET", ["catalog","candidates"]), "/v1/catalog/candidates");
  assert.equal(gatewayPath("GET", ["catalog","candidates","kitsu","manga","42"]),
    "/v1/catalog/candidates/kitsu/manga/42");
  assert.equal(gatewayPath("GET", ["catalog","candidates","kitsu","manhwa","42"]), null);
  assert.equal(gatewayPath("GET", ["catalog","candidates","kitsu","anime","http://evil.invalid"]), null);
  assert.equal(gatewayPath("GET", ["catalog","candidates","myanimelist","anime","42"]), null);
  assert.equal(gatewayPath("POST", ["catalog","candidates","kitsu","anime","42"]), null);
});
