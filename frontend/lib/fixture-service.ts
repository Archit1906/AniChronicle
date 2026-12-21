/** Explicit development fixtures. No network calls or automatic API fallback. */
import { fixtureData, fixtureCapabilities, type FixtureData } from "./contracts/fixtures.generated.ts";
import type { ApiError } from "./contracts/types.ts";
import { fixtureMode } from "./fixture-mode.ts";

export type FixtureState<T> =
  | { status: "ready"; data: T }
  | { status: "loading" }
  | { status: "error"; error: ApiError };

export type FixtureScenario = "ready" | "loading" | "error";
export const placeholderArtwork = "/fixtures/cover-placeholder.png";

export function createFixtureService(env: NodeJS.ProcessEnv = process.env) {
  if (!fixtureMode(env)) return null;
  return {
    capabilities: () => structuredClone(fixtureCapabilities),
    get<K extends keyof FixtureData>(name: K, scenario: FixtureScenario = "ready"): FixtureState<FixtureData[K]> {
      if (scenario === "loading") return { status: "loading" };
      if (scenario === "error") return {
        status: "error", error: {
          code: "PROVIDER_DISABLED", message: "Synthetic unavailable provider state.",
          request_id: "00000000-0000-0000-0000-000000000099", field_errors: null, details: null,
        },
      };
      return { status: "ready", data: structuredClone(fixtureData[name]) };
    },
  };
}
