import type { NextConfig } from "next";

const production = process.env.NODE_ENV === "production";

// Production is a static site that the API server delivers. In development, Next.js forwards API calls to it.
const config: NextConfig = production
  ? { output: "export", reactStrictMode: true, poweredByHeader: false }
  : {
      reactStrictMode: true,
      rewrites: async () => [
        {
          source: "/api/:path*",
          destination: `${process.env.API_URL ?? "http://127.0.0.1:8000"}/api/:path*`,
        },
      ],
    };

export default config;
