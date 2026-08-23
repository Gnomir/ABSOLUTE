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
      // Settings → API & Keys links to "OPEN DOCUMENTATION" (/docs) — this
      // route has never existed in medicine-portal's own Next.js app (no
      // page, no prior rewrite), so the link 404'd. FastAPI already serves
      // real interactive Swagger docs at /docs (and /redoc, /openapi.json)
      // on the backend itself; proxy those through instead of building a
      // duplicate docs page.
      { source: '/docs', destination: `${backendUrl}/docs` },
      { source: '/redoc', destination: `${backendUrl}/redoc` },
      { source: '/openapi.json', destination: `${backendUrl}/openapi.json` },
    ];
  },

  async headers() {
    return [
      {
        // Excludes /docs and /redoc — FastAPI's default Swagger/ReDoc UI
        // loads its JS/CSS from cdn.jsdelivr.net, which this strict CSP
        // does not allow; those two paths get their own looser policy
        // below instead of loosening the whole site.
        source: '/((?!docs|redoc).*)',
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
      {
        // 2026-08-23: /docs was proxied to FastAPI's Swagger UI (see
        // rewrites() above) but the site-wide CSP still applied to it —
        // Swagger UI's default build loads its JS/CSS bundle from
        // cdn.jsdelivr.net, which script-src/style-src 'self' silently
        // blocked, leaving a blank page despite a successful 200 proxy.
        source: '/(docs|redoc)',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          {
            key: 'Content-Security-Policy',
            value: "default-src 'self'; script-src 'self' 'unsafe-inline' cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' cdn.jsdelivr.net; img-src 'self' data: fastapi.tiangolo.com; connect-src 'self' http://localhost:8000 https:; font-src 'self' data:;",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
