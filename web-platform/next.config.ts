import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,

  // Required for the Docker multi-stage build (creates .next/standalone)
  output: 'standalone',

  // Proxy /api/v1/* → FastAPI backend.
  // Works for relative fetch() calls used in admin pages and anywhere
  // the browser sends requests through Next.js instead of directly.
  async redirects() {
    return [
      // Redirect root /dashboard to /dashboard (no-op, keeps structure consistent)
      // All /dashboard/* paths work directly without redirects
    ];
  },

  async rewrites() {
    const backendUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    return [
      {
        source: '/api/v1/:path*',
        destination: `${backendUrl}/api/v1/:path*`,
      },
      {
        source: '/health',
        destination: `${backendUrl}/health`,
      },
      {
        source: '/metrics',
        destination: `${backendUrl}/metrics`,
      },
      {
        source: '/metrics/performance',
        destination: `${backendUrl}/metrics/performance`,
      },
    ];
  },

  async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'X-XSS-Protection', value: '1; mode=block' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          {
            key: 'Content-Security-Policy',
            value: "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self' http://localhost:8000 https:;",
          },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
    ];
  },
};

export default nextConfig;
