'use client';

import { ShieldAlert } from 'lucide-react';

export default function AccessDeniedPage() {
    return (
        <div className="w-full max-w-md p-8 bg-white/95 dark:bg-zinc-900/95 backdrop-blur-sm rounded-xl shadow-2xl border border-zinc-200 dark:border-zinc-800">
            <div className="text-center mb-8">
                <div className="w-16 h-16 mx-auto mb-4 bg-red-100 dark:bg-red-900/30 rounded-full flex items-center justify-center">
                    <ShieldAlert className="w-8 h-8 text-red-600" />
                </div>
                <h1 className="text-2xl font-bold mb-2">Доступ заборонено</h1>
                <p className="text-zinc-600 dark:text-zinc-400">
                    Ваш ліцензійний ключ недійсний або прострочений. Додайте дійсний ключ,
                    або продовжуйте на безкоштовному кредитному тарифі.
                </p>
            </div>

            <div className="space-y-3">
                <a
                    href="/settings"
                    className="block w-full py-3 px-4 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 text-white font-semibold rounded-lg transition-all text-center"
                >
                    Перейти в Налаштування → Ліцензійний ключ
                </a>
                <a
                    href="/billing/credits"
                    className="block w-full py-3 px-4 border border-zinc-300 dark:border-zinc-700 hover:bg-zinc-50 dark:hover:bg-zinc-800 font-semibold rounded-lg transition-all text-center"
                >
                    Поповнити кредити
                </a>
                <div className="text-center">
                    <a href="/" className="text-blue-600 hover:underline font-semibold text-sm">
                        ← До кабінету
                    </a>
                </div>
            </div>
        </div>
    );
}
