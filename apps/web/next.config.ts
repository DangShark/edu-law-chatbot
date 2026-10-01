import type { NextConfig } from "next";

const apiPort = process.env.EDU_LAW_API_PORT ?? "8000";
if (!/^\d{2,5}$/.test(apiPort)) {
  throw new Error("EDU_LAW_API_PORT must be a numeric loopback port");
}

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `http://127.0.0.1:${apiPort}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
