import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

// Routes that don't require authentication
const publicRoutes = ['/login', '/register', '/2fa/verify', '/verify-email'];

// Routes that redirect to dashboard if already authenticated
const authRoutes = ['/login', '/register'];

export function middleware(request: NextRequest) {
    const { pathname } = request.nextUrl;

    // Check if route is an auth route (login/register)
    const isAuthRoute = authRoutes.some(route => pathname.startsWith(route));

    // Get tokens from cookies (set by login page for SSR)
    // Note: Primary token storage is localStorage (client-side)
    // Cookies are only used for initial SSR route protection
    const accessToken = request.cookies.get('access_token')?.value;

    // If trying to access auth routes while logged in, redirect to dashboard
    if (isAuthRoute && accessToken) {
        return NextResponse.redirect(new URL('/dashboard', request.url));
    }

    // IMPORTANT: Don't block routes without cookies
    // Client-side pages handle auth via localStorage
    // The actual auth check happens in React components

    // Allow all other requests to proceed
    // (Client-side routing will handle auth checks)
    return NextResponse.next();
}

// Configure which routes to run middleware on
export const config = {
    matcher: [
        /*
         * Match all request paths except for the ones starting with:
         * - api (API routes)
         * - _next/static (static files)
         * - _next/image (image optimization files)
         * - favicon.ico (favicon file)
         * - public files (public/*)
         */
        '/((?!api|_next/static|_next/image|favicon.ico|.*\\..*|_next).*)',
    ],
};
