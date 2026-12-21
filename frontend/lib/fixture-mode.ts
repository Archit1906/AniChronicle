export function fixtureMode(env: NodeJS.ProcessEnv = process.env): boolean {
  if (env.DEV_FIXTURE_MODE !== "true") return false;
  if (!(env.APP_ENV === "local" || env.APP_ENV === "test") || env.NODE_ENV === "production") {
    throw new Error("Synthetic fixtures are restricted to explicitly opted-in dev/test environments");
  }
  return true;
}
