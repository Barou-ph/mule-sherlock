import type { NextConfig } from "next";

const internalApiUrl = process.env.MULE_INTERNAL_API_URL;

const nextConfig: NextConfig = {
  ...(internalApiUrl && {
    output: "standalone",
    async rewrites() {
      return [{ source: "/api/v1/:path*", destination: `${internalApiUrl}/api/v1/:path*` }];
    },
  }),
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
};

export default nextConfig;
