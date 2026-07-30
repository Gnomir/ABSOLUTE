'use client';

import { useAuth } from '@/lib/context/auth-context';
import { LayoutDashboard, LogOut, User } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

export default function LandingNavBar() {
    const { user, isAuthenticated, isLoading, logout } = useAuth();
    const [menuOpen, setMenuOpen] = useState(false);

    const handleLogout = async () => {
        await logout();
        window.location.href = '/login';
    };

    return (
        <header className="sticky top-0 z-50 border-b border-zinc-200 dark:border-zinc-800 bg-white/80 dark:bg-zinc-900/80 backdrop-blur-sm">
            <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
                <span className="text-xl font-black tracking-tight text-zinc-900 dark:text-white">
                    A.B.S.O.L.U.T.E.
                </span>

                <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-zinc-600 dark:text-zinc-400">
                    <a href="#features" className="hover:text-zinc-900 dark:hover:text-white transition">Features</a>
                    <a href="#industries" className="hover:text-zinc-900 dark:hover:text-white transition">Industries</a>
                    <a href="#pricing" className="hover:text-zinc-900 dark:hover:text-white transition">Pricing</a>
                    <a href="#mission" className="hover:text-zinc-900 dark:hover:text-white transition">Mission</a>
                </nav>

                <div className="flex items-center gap-3">
                    {isLoading ? (
                        <div className="w-24 h-8 rounded-lg bg-zinc-100 dark:bg-zinc-800 animate-pulse" />
                    ) : isAuthenticated && user ? (
                        <div className="relative">
                            <button
                                onClick={() => setMenuOpen(o => !o)}
                                className="flex items-center gap-2 rounded-lg border border-zinc-200 dark:border-zinc-700 px-3 py-2 text-sm font-medium text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 transition"
                            >
                                <div className="w-6 h-6 rounded-full bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center text-white text-xs font-bold">
                                    {(user.user_id || user.email || 'U')[0].toUpperCase()}
                                </div>
                                <span className="max-w-[120px] truncate">{user.user_id || user.email}</span>
                                <svg className="w-4 h-4 text-zinc-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                                </svg>
                            </button>

                            {menuOpen && (
                                <div className="absolute right-0 mt-2 w-48 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 shadow-lg py-1 z-50">
                                    <div className="px-4 py-2 border-b border-zinc-100 dark:border-zinc-800">
                                        <p className="text-xs text-zinc-500">Signed in as</p>
                                        <p className="text-sm font-semibold text-zinc-900 dark:text-white truncate">
                                            {user.user_id || user.email}
                                        </p>
                                        {user.role && (
                                            <span className="inline-block mt-0.5 text-xs bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 px-1.5 py-0.5 rounded">
                                                {user.role}
                                            </span>
                                        )}
                                    </div>
                                    <Link
                                        href="/dashboard"
                                        onClick={() => setMenuOpen(false)}
                                        className="flex items-center gap-2 px-4 py-2 text-sm text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 transition"
                                    >
                                        <LayoutDashboard className="w-4 h-4" />
                                        Dashboard
                                    </Link>
                                    <Link
                                        href="/settings"
                                        onClick={() => setMenuOpen(false)}
                                        className="flex items-center gap-2 px-4 py-2 text-sm text-zinc-700 dark:text-zinc-300 hover:bg-zinc-50 dark:hover:bg-zinc-800 transition"
                                    >
                                        <User className="w-4 h-4" />
                                        Profile
                                    </Link>
                                    <button
                                        onClick={handleLogout}
                                        className="flex items-center gap-2 w-full px-4 py-2 text-sm text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition"
                                    >
                                        <LogOut className="w-4 h-4" />
                                        Sign out
                                    </button>
                                </div>
                            )}

                            {menuOpen && (
                                <div className="fixed inset-0 z-40" onClick={() => setMenuOpen(false)} />
                            )}
                        </div>
                    ) : (
                        <>
                            <Link
                                href="/login"
                                className="text-sm font-medium text-zinc-600 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white transition"
                            >
                                Sign in
                            </Link>
                            <Link
                                href="/register"
                                className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 transition"
                            >
                                Get Started
                            </Link>
                        </>
                    )}
                </div>
            </div>
        </header>
    );
}
