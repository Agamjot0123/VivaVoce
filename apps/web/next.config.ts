import type { NextConfig } from "next";

// The browser talks to the FastAPI server through this proxy, so the session cookie is first-party
// and no CORS is needed. Override the target with API_PROXY_TARGET.
const API = process.env.API_PROXY_TARGET ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // Docker builds set NEXT_OUTPUT=standalone (self-contained server.js); `next start` keeps the default.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API}/api/:path*` },
      { source: "/healthz", destination: `${API}/healthz` },
    ];
  },
};

export default nextConfig;
