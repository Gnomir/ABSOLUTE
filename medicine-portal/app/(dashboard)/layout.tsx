'use client';

import Sidebar from '@/components/Sidebar';
import { LicenseBanner } from '@/components/LicenseBanner';
import { ErrorReportWidget } from '@/components/ErrorReportWidget';
import { FloatingAssistant } from '@/components/FloatingAssistant';
import { useAuth } from '@/lib/context/auth-context';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Menu } from 'lucide-react';

// Deliberately small — 4 destinations total, matching the sidebar.
const PAGE_META: Record<string, { title: string; module: string }> = {
    '/':                { title: 'КАБІНЕТ',       module: 'ВАША АКТИВНІСТЬ ТА РЕЗУЛЬТАТИ' },
    '/ask':             { title: 'ЗАПИТАТИ',      module: 'МИТТЄВИЙ ПРОФІЛЬ СПОЛУКИ ЧИ БІЛКА' },
    '/screen':          { title: 'ДОСЛІДИТИ',     module: 'СКРИНІНГ ПРОТИ БІЛКА-МІШЕНІ + ADMET' },
    '/discover':        { title: 'DISCOVERY',     module: 'O(1) ОРАКУЛ → √N-СЕМПЛІНГ → ADMET → СЕРТИФІКАТ' },
    '/library':         { title: 'БІБЛІОТЕКА',    module: 'ВАШІ ВЛАСНІ СПОЛУКИ' },
    '/chem':            { title: 'ХІМІЯ',          module: 'ЗГОРТАННЯ БІЛКА · VQE · ЗВ\'ЯЗКИ · КІНЕТИКА' },
    '/genomics':        { title: 'ГЕНОМІКА',       module: 'КОДОНИ · ЗГОРТАННЯ РНК · CRISPR-СКРИНІНГ' },
    '/reports':         { title: 'СЕРТИФІКАТИ',    module: 'EU AI ACT ARTICLE 9 · ОЦІНКА ТА СЕРТИФІКАЦІЯ' },
    '/history':         { title: 'ІСТОРІЯ ДІЙ',    module: 'УСІ ОБЧИСЛЕННЯ — З САЙТУ ТА ВІД AI-АГЕНТІВ' },
    '/integrations':    { title: 'ІНТЕГРАЦІЇ',     module: 'SDK · ЛАБОРАТОРНІ ПЛАГІНИ · ІНСТРУМЕНТИ' },
    '/integrations/cli': { title: 'CLI ТА АГЕНТИ', module: 'AQOE CLI · ЛАБОРАТОРНІ ІНТЕГРАЦІЇ · MCP' },
    '/developer':        { title: 'РОЗРОБНИКАМ',    module: 'API-КЛЮЧІ · ПАРТНЕРСЬКА ПРОГРАМА' },
    '/assistant':       { title: 'AI-ПОМІЧНИК',   module: 'ЗАПИТАЙТЕ ПРОСТОЮ МОВОЮ' },
    '/billing':         { title: 'ПАКЕТИ',        module: 'ЗАМОВЛЕННЯ ТА ІСТОРІЯ ОПЛАТ' },
    '/license':         { title: 'ЛІЦЕНЗІЯ',      module: 'ВАШ ДОСТУП' },
    '/settings':        { title: 'НАЛАШТУВАННЯ',  module: 'ОБЛІКОВИЙ ЗАПИС' },
    '/help':            { title: 'ДОВІДКА',       module: 'ІНСТРУКЦІЇ ТА ПРИКЛАДИ ДЛЯ КОЖНОГО ІНСТРУМЕНТУ' },
};

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
    const { user, isAuthenticated, isLoading, isLoggingOut } = useAuth();
    const pathname = usePathname();
    const [sidebarOpen, setSidebarOpen] = useState(false);

    const pageKey = Object.keys(PAGE_META)
        .sort((a, b) => b.length - a.length)
        .find(k => k === '/' ? pathname === '/' : pathname.startsWith(k)) ?? '/';
    const { title: pageTitle, module: pageModule } = PAGE_META[pageKey];

    useEffect(() => {
        if (!isLoading && !isAuthenticated && !isLoggingOut) {
            window.location.replace('/login');
        }
    }, [isAuthenticated, isLoading, isLoggingOut]);

    useEffect(() => { setSidebarOpen(false); }, [pathname]);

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
                        <button onClick={() => setSidebarOpen(true)} className="hide-lg" style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.35rem', cursor: 'pointer', flexShrink: 0 }} aria-label="Open menu">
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

                <div style={{ flex: 1, overflowY: 'auto', padding: '1.25rem' }}>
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
