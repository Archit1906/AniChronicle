import type { components, paths } from "./foundation.generated";

export type ApiError = components["schemas"]["ApiError"];
export type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];
export type Profile = paths["/v1/me"]["get"]["responses"][200]["content"]["application/json"];
export type BootstrapProfile = paths["/v1/me/bootstrap"]["post"]["responses"][200]["content"]["application/json"];
// The gateway intentionally exposes only the foundation account view.
export type AccountProfile = Pick<Profile & BootstrapProfile, "user_id" | "display_name" | "time_zone" | "theme" | "account_state" | "revision"> & { preferences?: Record<string,unknown> };
export type VersionInfo = components["schemas"]["VersionInfo"];
export type ReadyStatus = components["schemas"]["ReadyStatus"];

export function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

export function isUuid(value: unknown): value is string {
  return typeof value === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}

export function accountProfile(value: unknown, subject?: string): AccountProfile | null {
  if (!isRecord(value) || !isUuid(value.user_id) || (subject && subject !== value.user_id) ||
      typeof value.display_name !== "string" || typeof value.time_zone !== "string" ||
      (value.theme !== "system" && value.theme !== "light" && value.theme !== "dark") ||
      value.account_state !== "active" || typeof value.revision !== "number" ||
      !Number.isSafeInteger(value.revision) || value.revision < 1) return null;
  return {
    user_id: value.user_id, display_name: value.display_name, time_zone: value.time_zone,
    theme: value.theme, account_state: value.account_state, revision: value.revision,
    ...(isRecord(value.preferences)?{preferences:Object.fromEntries(Object.entries(value.preferences).filter(([key])=>["spoiler_protection","mature_filter","title_language","reduced_motion","preferred_media","favorite_genres"].includes(key)))}:{}),
  };
}
