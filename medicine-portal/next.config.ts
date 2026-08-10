import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,

  // Required for the Docker multi-stage build (creates .next/standalone)
  output: 'standalone',

  // Proxy /api/v1/* → the shared A.B.S.O.L.U.T.E. FastAPI backend.
  async rewrites() {
    const backendUrl = process.env.API_INTERNAL_URL || 'http://localhost:8000';
    return [
      { source: '/api/v1/:path*', destination: `${backendUrl}/api/v1/:path*` },
      { source: '/health', destination: `${backendUrl}/health` },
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
            // 2026-08-10: img-src was never set, so it fell back to default-src
            // 'self' — which does NOT cover blob: URLs. MoleculeStructure
            // (components/MoleculeStructure.tsx) fetches real PNG structure
            // images via XHR (governed by connect-src, already permitted —
            // hence the network tab showed a clean 200) and renders them via
            // URL.createObjectURL()/<img src="blob:...">, which CSP's img-src
            // silently blocked — confirmed live: broken-image icon in the
            // library compound-comparison panel despite a successful fetch.
            value: "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' http://localhost:8000 https:;",
          },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
    ];
  },
};

export default nextConfig;
