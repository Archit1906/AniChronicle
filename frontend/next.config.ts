import type { NextConfig } from "next";
import { fixtureMode } from "./lib/fixture-mode.ts";
fixtureMode();
const config: NextConfig = {
  devIndicators: false,
  poweredByHeader: false,
  reactStrictMode: true,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          {
            key: "Content-Security-Policy",
            value:
              "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",
          },
          { key: "X-Content-Type-Options", value: "nosniff" },
          // Browser forms need a same-origin Origin header for CSRF verification.
          // Cross-origin referrers are still suppressed; API responses retain no-referrer.
          { key: "Referrer-Policy", value: "same-origin" },
        ],
      },
    ];
  },
};
export default config;
