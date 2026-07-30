'use client';

import Link from 'next/link';
import { ShieldAlert } from 'lucide-react';

export default function AccessDeniedPage() {
    return (
        <div className="min-h-screen flex items-center justify-center bg-zinc-50 dark:bg-black">
            <div className="text-center p-8 max-w-md">
                <div className="flex justify-center mb-6">
                    <div className="w-16 h-16 bg-red-100 dark:bg-red-900/30 rounded-full flex items-center justify-center">
                        <ShieldAlert className="w-8 h-8 text-red-600" />
                    </div>
                </div>
                <h1 className="text-2xl font-bold text-zinc-900 dark:text-white mb-2">
                    Access Denied
                </h1>
                <p className="text-zinc-600 dark:text-zinc-400 mb-6">
                    You don&apos;t have permission to access this resource.
                </p>
                <Link
                    href="/login"
                    className="inline-flex items-center px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg transition-colors"
                >
                    Back to Login
                </Link>
            </div>
        </div>
    );
}
