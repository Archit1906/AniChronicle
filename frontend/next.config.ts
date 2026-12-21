import type { NextConfig } from "next";
import { fixtureMode } from "./lib/fixture-mode.ts";
fixtureMode();
const config: NextConfig = {
  poweredByHeader: false, reactStrictMode: true,
  async headers() {
    return [{ source: "/:path*", headers: [
      { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'" },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "no-referrer" },
    ] }];
  },
};
export default config;
