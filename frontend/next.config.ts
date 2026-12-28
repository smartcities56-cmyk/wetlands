import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  // Bundled climate datasets, read when the backend cannot be reached.
  outputFileTracingIncludes: {
    "/**": ["./data/climate/*.json"],
  },
  experimental: {
    serverActions: {
      // Dataset uploads (backend MAX_UPLOAD_MB = 25) plus multipart overhead.
      bodySizeLimit: "26mb",
    },
  },
};

export default nextConfig;
