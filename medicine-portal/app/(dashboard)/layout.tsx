'use client';

import Sidebar from '@/components/Sidebar';
import { LicenseBanner } from '@/components/LicenseBanner';
import { ErrorReportWidget } from '@/components/ErrorReportWidget';
import { FloatingAssistant } from '@/components/FloatingAssistant';
import { useAuth } from '@/lib/context/auth-context';
import apiClient from '@/lib/api-client';
import { usePathname } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { Menu } from 'lucide-react';

// Deliberately small — 4 destinations total, matching the sidebar.
const PAGE_META: Record<string, { title: string; module: string }> = {
    '/cabinet':         { title: 'КАБІНЕТ',       module: 'ВАША АКТИВНІСТЬ ТА РЕЗУЛЬТАТИ' },
    '/ask':             { title: 'ЗАПИТАТИ',      module: 'МИТТЄВИЙ ПРОФІЛЬ СПОЛУКИ ЧИ БІЛКА' },
    '/screen':          { title: 'ДОСЛІДИТИ',     module: 'СКРИНІНГ ПРОТИ БІЛКА-МІШЕНІ + ADMET' },
    '/discover':        { title: 'DISCOVERY',     module: 'O(1) ОРАКУЛ → √N-СЕМПЛІНГ → ADMET → СЕРТИФІКАТ' },
    '/library':         { title: 'БІБЛІОТЕКА',    module: 'ВАШІ ВЛАСНІ СПОЛУКИ' },
    '/prefilter':       { title: 'ПРЕФІЛЬТР',      module: '3-ЕТАПНИЙ КАСКАДНИЙ СКРИНІНГ CSV' },
    '/unified':         { title: 'КОНВЕЄР',        module: "ОБ'ЄДНАНИЙ 9-ЕТАПНИЙ КОНВЕЄР — ПРЕФІЛЬТР + DISCOVERY" },
    '/chem':            { title: 'ХІМІЯ',          module: 'ЗГОРТАННЯ БІЛКА · VQE · ЗВ\'ЯЗКИ · КІНЕТИКА' },
    '/genomics':        { title: 'ГЕНОМІКА',       module: 'КОДОНИ · ЗГОРТАННЯ РНК · CRISPR-СКРИНІНГ' },
    '/sufficiency':     { title: 'ДОСТАТНІСТЬ',  module: 'СКІЛЬКИ СПУСКІВ 1-OPT ПОТРЕБУЄ ЦЯ ЗАДАЧА' },
    '/reports':         { title: 'СЕРТИФІКАТИ',    module: 'EU AI ACT ARTICLE 9 · ОЦІНКА ТА СЕРТИФІКАЦІЯ' },
    '/history':         { title: 'ІСТОРІЯ ДІЙ',    module: 'УСІ ОБЧИСЛЕННЯ — З САЙТУ ТА ВІД AI-АГЕНТІВ' },
    '/integrations':    { title: 'ІНТЕГРАЦІЇ',     module: 'SDK · ЛАБОРАТОРНІ ПЛАГІНИ · ІНСТРУМЕНТИ' },
    '/integrations/cli': { title: 'CLI ТА АГЕНТИ', module: 'AQOE CLI · ЛАБОРАТОРНІ ІНТЕГРАЦІЇ · MCP' },
    '/developer':        { title: 'РОЗРОБНИКАМ',    module: 'API-КЛЮЧІ · ПАРТНЕРСЬКА ПРОГРАМА' },
    '/assistant':       { title: 'AI-ПОМІЧНИК',   module: 'ЗАПИТАЙТЕ ПРОСТОЮ МОВОЮ' },
    '/billing':         { title: 'ПАКЕТИ',        module: 'ЗАМОВЛЕННЯ ТА ІСТОРІЯ ОПЛАТ' },
    '/billing/credits': { title: 'QUANTUM CREDITS', module: 'БАЛАНС ТА ІСТОРІЯ СПИСАНЬ' },
    '/compliance':      { title: 'DRY RUN',        module: 'PRE-COMPLIANCE DRY RUN TOOLKIT — 11 ПЕРЕВІРОК' },
    '/admin/contracts': { title: 'КОНТРАКТНІ ПАКЕТИ', module: 'АДМІН · КОРПОРАТИВНІ УГОДИ' },
    '/admin/monitoring': { title: 'СТАТИСТИКА ЯДРА', module: 'АДМІН · СТАН ОБЧИСЛЮВАЛЬНИХ ДВИГУНІВ' },
    '/license':         { title: 'ЛІЦЕНЗІЯ',      module: 'ВАШ ДОСТУП' },
    '/settings':        { title: 'НАЛАШТУВАННЯ',  module: 'ОБЛІКОВИЙ ЗАПИС' },
    // K-347 (21.09.2026): /help переїхав на власний публічний маршрут
    // (app/help/page.tsx, поза (dashboard)) -- цей layout більше його не
    // рендерить, запис тут нічого б не робив.
};

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
    const { user, isAuthenticated, isLoading, isLoggingOut } = useAuth();
    const pathname = usePathname();
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const contentRef = useRef<HTMLDivElement>(null);

    const pageKey = Object.keys(PAGE_META)
        .sort((a, b) => b.length - a.length)
        .find(k => pathname.startsWith(k)) ?? '/cabinet';
    const { title: pageTitle, module: pageModule } = PAGE_META[pageKey];

    useEffect(() => {
        if (!isLoading && !isAuthenticated && !isLoggingOut) {
            window.location.replace('/login');
        }
    }, [isAuthenticated, isLoading, isLoggingOut]);

    // K-322 (19.09.2026, партнер): license_key used to live ONLY in
    // localStorage (medicine-portal/app/(dashboard)/settings/page.tsx's
    // "SAVE" never called the backend) -- clearing the browser cache, or
    // logging in from a different browser, permanently lost it, with the
    // "NO LICENSE KEY" banner as the only symptom (looked like an account
    // block, not a client-side cache issue). GET /license/my-key resolves
    // it from the JWT alone (api/routes/license.py::get_my_license_key) --
    // run once per authenticated session, self-healing localStorage
    // instead of requiring the user to manually retype the raw key.
    // sessionStorage guard: attempt exactly once per tab session, so a
    // genuinely license-less free-tier account (found=false) doesn't retry
    // every navigation, and a single reload after a real recovery can't loop.
    useEffect(() => {
        if (!isAuthenticated) return;
        if (typeof window === 'undefined') return;
        if (localStorage.getItem('license_key')) return;
        if (sessionStorage.getItem('license_key_auto_sync_attempted')) return;
        sessionStorage.setItem('license_key_auto_sync_attempted', '1');

        apiClient.get('/license/my-key')
            .then(res => {
                const key = res.data?.license_key;
                if (key) {
                    localStorage.setItem('license_key', key);
                    window.location.reload();
                }
            })
            .catch(() => { /* no license row for this account — normal, nothing to recover */ });
    }, [isAuthenticated]);

    useEffect(() => { setSidebarOpen(false); }, [pathname]);

    // K-348 (21.09.2026, партнерське прохання): контент-панель має ВЛАСНИЙ
    // scroll-контейнер (overflowY: 'auto' нижче), окремий від Sidebar --
    // якщо користувач прокрутив меню вниз, клікнув пункт з самого низу
    // списку, Next.js не скидає прокрутку ЦЬОГО div на клієнтській
    // навігації (це не window-скрол, автоматичний scroll-restoration
    // браузера сюди не дотягується). Результат: нова сторінка рендериться,
    // але користувач і далі бачить стару прокручену позицію -- "порожньо"
    // або середину чужого контенту, і не розуміє, що треба гортати вгору.
    // Партнерська вимога, дослівно: рухати не меню, а сторінку -- меню
    // (і клікнутий пункт) лишається на місці, контент підтягується до
    // видимої області. Скидання scrollTop саме контент-панелі (не window)
    // на кожну зміну pathname -- точна реалізація цього запиту.
    useEffect(() => {
        contentRef.current?.scrollTo({ top: 0 });
    }, [pathname]);

    if (isLoading) {
        return (
            <div className="loading-screen">
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>
                    ЗАВАНТАЖЕННЯ...
                </span>
            </div>
        );
    }

    if (!isAuthenticated) return null;

    return (
        <div style={{ display: 'flex', height: '100vh', background: 'var(--bg-void)', overflow: 'hidden' }}>
            {sidebarOpen && (
                <div style={{ position: 'fixed', inset: 0, zIndex: 20, background: 'rgba(7,10,19,0.85)' }} onClick={() => setSidebarOpen(false)} />
            )}

            <div className={`sidebar-container ${sidebarOpen ? 'is-open' : 'is-closed'}`}>
                <Sidebar onClose={() => setSidebarOpen(false)} />
            </div>

            <main style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>
                <LicenseBanner />

                <header style={{
                    background: 'var(--bg-panel)', borderBottom: '1px solid var(--border)',
                    padding: '0 1.25rem', height: '52px', display: 'flex', alignItems: 'center',
                    justifyContent: 'space-between', flexShrink: 0, gap: '1rem',
                }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', minWidth: 0 }}>
                        <button onClick={() => setSidebarOpen(true)} className="hide-lg" style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.35rem', cursor: 'pointer', flexShrink: 0 }} aria-label="Відкрити меню">
                            <Menu size={14} />
                        </button>
                        <div style={{ minWidth: 0 }}>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, letterSpacing: '0.1em', color: 'var(--text-primary)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                {pageTitle}
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                {pageModule}
                            </div>
                        </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexShrink: 0 }}>
                        <div style={{ width: '1.9rem', height: '1.9rem', border: '1px solid var(--mint)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, color: 'var(--mint)' }}>
                            {(user?.user_id || 'U').charAt(0).toUpperCase()}
                        </div>
                    </div>
                </header>

                <div ref={contentRef} style={{ flex: 1, overflowY: 'auto', padding: '1.25rem' }}>
                    {children}
                </div>
            </main>

            <ErrorReportWidget />
            {/* K-310 (19.09.2026, audit/findings/K.md): mounted here, not
                inside {children} -- Next.js never remounts a layout on
                client-side navigation between pages it wraps, so this
                widget's own session/message state survives page-to-page
                navigation exactly as the partner asked for ("рухаємось
                по різним сторінках, а чат буде незмінним"). */}
            <FloatingAssistant />
        </div>
    );
}
