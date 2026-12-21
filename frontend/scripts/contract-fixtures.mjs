import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";

const snapshot = new URL("../contracts/", import.meta.url);
const backend = new URL("../../backend/contracts/", import.meta.url);
const read = name => readFileSync(new URL(name, snapshot));
const manifestBytes = read("backend-version.json");
const manifest = JSON.parse(manifestBytes);
const artifactNames = ["openapi.json", "draft-openapi.json", "fixtures.json"];

if (manifest.api_major_version !== "v1" || !manifest.backend_revision?.startsWith("refs/tags/api-contract-") ||
    Object.keys(manifest.sha256).sort().join(",") !== [...artifactNames].sort().join(",")) {
  throw new Error("Invalid contract manifest");
}
for (const name of artifactNames) {
  const bytes = read(name);
  if (createHash("sha256").update(bytes).digest("hex") !== manifest.sha256[name])
    throw new Error("Contract checksum mismatch: " + name);
}
if (existsSync(backend)) {
  for (const name of [...artifactNames, "backend-version.json"]) {
    if (!read(name).equals(readFileSync(new URL(name, backend))))
      throw new Error("Backend and frontend contract pins differ: " + name);
  }
}
const foundation = JSON.parse(read("openapi.json"));
const draft = JSON.parse(read("draft-openapi.json"));
if (foundation.info.version !== manifest.contract_version || draft.info.version !== manifest.contract_version ||
    draft["x-implementation-status"] !== "draft" || foundation["x-implementation-status"] !== "implemented")
  throw new Error("Contract version/status mismatch");

const examples = JSON.parse(read("fixtures.json"));
const fixtureValues = Object.fromEntries(Object.entries(examples).map(([name, entry]) => [name, entry.value]));
const fields = Object.entries(examples).map(([name, entry]) => {
  if (!draft.components.schemas[entry.schema]) throw new Error("Unknown fixture schema: " + entry.schema);
  return "  " + JSON.stringify(name) + ': Draft["schemas"][' + JSON.stringify(entry.schema) + "];";
}).join("\n");
const content = [
  "// Generated from backend-validated fixture examples. Do not edit.",
  'import type { components as Draft } from "./draft.generated";',
  'import type { components as Live } from "./foundation.generated";',
  "",
  "export type FixtureData = {", fields, "};",
  "export const fixtureData: FixtureData = " + JSON.stringify(fixtureValues, null, 2) + ";",
  "export const fixtureCapabilities: Live[\"schemas\"][\"Capabilities\"] = " +
    JSON.stringify(foundation.paths["/v1/capabilities"].get.responses["200"].content["application/json"].example, null, 2) + ";",
  "",
].join("\n");
const output = new URL("../lib/contracts/fixtures.generated.ts", import.meta.url);
if (process.argv.includes("--check")) {
  if (!existsSync(output) || readFileSync(output, "utf8") !== content)
    throw new Error("Generated fixture types are stale");
} else writeFileSync(output, content);
console.log("Contract checksums, snapshot and fixtures verified.");
