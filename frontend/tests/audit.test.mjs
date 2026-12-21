import { test } from "node:test";
import assert from "node:assert/strict";
import { readBoundedBody } from "../lib/bounded-body.ts";
import { apiClient, ApiClientError } from "../lib/api-client.ts";
import { safeError } from "../lib/auth/gateway.ts";

test("body reads reject oversized, invalid UTF-8 and stalled streams", async () => {
  assert.equal(await readBoundedBody(new Response("abc").body, 3), "abc");
  assert.equal(await readBoundedBody(new Response("abcd").body, 3), null);
  assert.equal(await readBoundedBody(new Response(new Uint8Array([0xff])).body, 4), null);
  let cancelled = false;
  const stalled = new ReadableStream({
    pull() { return new Promise(() => {}); },
    cancel() { cancelled = true; },
  });
  assert.equal(await readBoundedBody(stalled, 16, 10), null);
  assert.ok(cancelled);
});

test("typed profile client refuses oversized JSON without fixture fallback", async () => {
  const large = "x".repeat(65537);
  let calls = 0;
  await assert.rejects(apiClient.getMe({
    fetcher: async () => { calls++; return new Response(large, { status: 200 }); },
  }), error => error instanceof ApiClientError && error.kind === "invalid-response");
  assert.equal(calls, 1);
});

test("gateway preserves bounded timeout and oversize errors privately", async () => {
  for (const status of [408, 413]) {
    const response = safeError(status, "synthetic-id");
    assert.equal(response.status, status);
    assert.match(response.headers.get("cache-control"), /no-store/);
    assert.match((await response.json()).error.code, /REQUEST_TIMEOUT|PAYLOAD_TOO_LARGE/);
  }
});
