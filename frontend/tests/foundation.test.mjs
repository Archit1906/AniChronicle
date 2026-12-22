import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
test("foundation has no pretend account or catalogue controls", async () => {
  const page = await readFile(new URL("../app/page.tsx", import.meta.url), "utf8");
  assert.match(page, /Automatic catalogue discovery is unavailable/);
  assert.match(page, /fetchBackendStatus/);
  assert.doesNotMatch(page, /password|mockToken|fixtureUser/);
});
