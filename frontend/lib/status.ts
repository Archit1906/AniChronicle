import { isRecord, type VersionInfo, type ReadyStatus } from "./contracts/types";
import manifest from "../contracts/backend-version.json";
export type BackendStatus = { available: true; version: VersionInfo["version"]; readiness: ReadyStatus["status"] } | { available: false };
export async function fetchBackendStatus(): Promise<BackendStatus> {
  const origin = process.env.BACKEND_API_BASE_URL;
  if (!origin) return { available: false };
  try {
    const base = new URL(origin);
    if (!["https:", "http:"].includes(base.protocol) || base.username || base.password || base.pathname !== "/" || base.search || base.hash) return { available: false };
    const options = { cache: "no-store" as const, signal: AbortSignal.timeout(3000), redirect: "error" as const };
    const [v, r] = await Promise.all([
      fetch(new URL("/v1/version", base), options),
      fetch(new URL("/health/ready", base), options)
    ]);
    if (!v.ok) return { available: false };
    const payload: unknown = await v.json();
    if (!isRecord(payload) || typeof payload.version !== "string" || payload.api !== manifest.api_major_version || payload.contract_version !== manifest.contract_version) return { available: false };
    return { available: true, version: payload.version, readiness: r.ok ? "ready" : "not_ready" };
  } catch {
    return { available: false };
  }
}
