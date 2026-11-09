'use client';

import { useCallback, useEffect, useState } from 'react';
import { Activity, AlertTriangle, Bug, CheckCircle, Clock, Cpu, Loader2, RefreshCw, ShieldAlert, XCircle, Zap } from 'lucide-react';
import { useAuth } from '@/lib/context/auth-context';
import { MonitoringService, ArchStatus, ArchEvent } from '@/lib/services/monitoring-service';
import { SupportService, ErrorReportItem } from '@/lib/services/support-service';

// Universal architecture monitoring service (28.08.2026, partner request:
// "інтегруєш цю статистику в веб сайт, тільки для адмінів, в мій
// кабінет") — live status of the three compute engines (Rust Native,
// WASM, Python fallback) + circuit breaker state + discrete
// architectural event history (backend: api/routes/architecture_monitor.py).

const REFRESH_MS = 20_000;

const ENGINE_LABEL: Record<string, string> = {
    rust_native: 'RUST NATIVE',
    wasm_log_tensor: 'WASM LOG-TENSOR',
    wasm_unlimited_sovereign: 'WASM UNLIMITED',
    python_fallback: 'PYTHON FALLBACK',
};

const SEVERITY_ACCENT: Record<string, string> = {
    info: 'var(--text-dim)',
    warning: 'var(--amber)',
    critical: 'var(--red)',
};

const CB_ACCENT: Record<string, string> = {
    CLOSED: 'var(--mint)',
    HALF_OPEN: 'var(--amber)',
    OPEN: 'var(--red)',
    'N/A': 'var(--text-dim)',
};

function formatAgo(seconds: number | null): string {
    if (seconds === null) return 'НІКОЛИ';
    if (seconds < 60) return `${Math.round(seconds)}с тому`;
    if (seconds < 3600) return `${Math.round(seconds / 60)}хв тому`;
    return `${Math.round(seconds / 3600)}год тому`;
}

function formatTimestamp(ts: number): string {
    return new Date(ts * 1000).toLocaleTimeString('uk-UA', { hour12: false });
}

export default function AdminMonitoringPage() {
    const { user, isLoading: authLoading } = useAuth();
    const [arch, setArch] = useState<ArchStatus | null>(null);
    const [events, setEvents] = useState<ArchEvent[]>([]);
    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [error, setError] = useState('');
    const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

    // K-227 (02.09.2026): browser-side error reports from the new global
    // error-catcher widget -- surfaced here so a report actually reaches
    // a reader, not a write-only queue.
    const [reports, setReports] = useState<ErrorReportItem[]>([]);
    const [reportsError, setReportsError] = useState('');

    const load = useCallback(async () => {
        setRefreshing(true);
        try {
            const [status, hist] = await Promise.all([
                MonitoringService.getArchitectureStatus(),
                MonitoringService.getArchitectureEvents({ limit: 50 }),
            ]);
            setArch(status);
            setEvents(hist);
            setLastUpdate(new Date());
            setError('');
        } catch (e: any) {
            setError(e?.response?.data?.detail || 'НЕ ВДАЛОСЯ ЗАВАНТАЖИТИ СТАТУС АРХІТЕКТУРИ');
        } finally {
            setLoading(false);
            setRefreshing(false);
        }

        try {
            const rep = await SupportService.listErrorReports({ limit: 50 });
            setReports(rep);
            setReportsError('');
        } catch (e: any) {
            setReportsError(e?.response?.data?.detail || 'НЕ ВДАЛОСЯ ЗАВАНТАЖИТИ ЗВІТИ ПРО ПОМИЛКИ');
        }
    }, []);

    async function markReviewed(id: number) {
        try {
            await SupportService.updateErrorReportStatus(id, 'reviewed');
            setReports(prev => prev.map(r => r.id === id ? { ...r, status: 'reviewed' } : r));
        } catch {
            // Non-fatal -- the list simply keeps the old status; user can retry.
        }
    }

    useEffect(() => {
        if (authLoading || user?.role !== 'admin') return;
        void load();
        const id = setInterval(() => { void load(); }, REFRESH_MS);
        return () => clearInterval(id);
    }, [authLoading, user, load]);

    if (authLoading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem', gap: '0.5rem' }}>
                <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
            </div>
        );
    }

    if (user?.role !== 'admin') {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: '50vh', gap: '0.75rem' }}>
                <ShieldAlert size={48} style={{ color: 'var(--red)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                    ПОТРІБЕН ДОСТУП АДМІНІСТРАТОРА
                </span>
            </div>
        );
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* Header */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <Cpu size={14} style={{ color: 'var(--cyan)' }} />
                        <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>
                            СТАТИСТИКА ЯДРА
                        </h1>
                    </div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                        RUST / WASM / PYTHON — CIRCUIT BREAKERS — АРХІТЕКТУРНІ ПОДІЇ · ЛИШЕ ДЛЯ АДМІНІВ
                    </p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    {lastUpdate && (
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            <Clock size={10} />
                            {lastUpdate.toLocaleTimeString('uk-UA', { hour12: false })}
                        </span>
                    )}
                    <button
                        onClick={() => { void load(); }}
                        disabled={refreshing}
                        style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.06em', cursor: 'pointer', opacity: refreshing ? 0.5 : 1 }}
                    >
                        <RefreshCw size={10} style={{ animation: refreshing ? 'spin 0.8s linear infinite' : 'none' }} />
                        ОНОВИТИ
                    </button>
                </div>
            </div>

            {loading ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem', gap: '0.5rem' }}>
                    <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>ЗАВАНТАЖЕННЯ…</span>
                </div>
            ) : error ? (
                <div style={{ background: 'rgba(239,68,68,0.06)', border: '1px solid var(--red)', padding: '0.75rem 1rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.06em' }}>
                    {error}
                </div>
            ) : (
                <>
                    {/* Engine Cards */}
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem' }}>
                        {arch?.engines.map(eng => {
                            const cbAccent = CB_ACCENT[eng.circuit_breaker_state] || 'var(--text-dim)';
                            return (
                                <div key={eng.engine_name} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${eng.online ? 'var(--mint)' : 'var(--red)'}`, padding: '0.875rem 1rem' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem' }}>
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                                            {ENGINE_LABEL[eng.engine_name] || eng.engine_name.toUpperCase()}
                                        </span>
                                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700, letterSpacing: '0.08em', color: eng.online ? 'var(--mint)' : 'var(--red)' }}>
                                            {eng.online ? <CheckCircle size={10} /> : <XCircle size={10} />}
                                            {eng.online ? 'ONLINE' : 'OFFLINE'}
                                        </span>
                                    </div>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                                        <Zap size={11} style={{ color: cbAccent }} />
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>CIRCUIT BREAKER (ЗАПОБІЖНИК):</span>
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: cbAccent }}>{eng.circuit_breaker_state}</span>
                                    </div>
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.15rem' }}>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                            ВИКЛИКІВ: <span style={{ color: 'var(--text-primary)' }}>{eng.calls_total.toLocaleString()}</span>
                                        </div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                            СЕР. ЧАС: <span style={{ color: 'var(--text-primary)' }}>{eng.avg_duration_ms !== null ? `${eng.avg_duration_ms.toFixed(2)}ms` : '—'}</span>
                                        </div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                            ОСТАННІЙ ВИКЛИК: <span style={{ color: 'var(--text-primary)' }}>{formatAgo(eng.last_used_seconds_ago)}</span>
                                        </div>
                                    </div>
                                </div>
                            );
                        })}
                    </div>

                    {/* Event History */}
                    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                            <Activity size={12} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                                АРХІТЕКТУРНІ ПОДІЇ
                            </span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>({events.length})</span>
                        </div>
                        {events.length === 0 ? (
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1.5rem 0' }}>
                                ПОДІЙ ЩЕ НЕ ЗАФІКСОВАНО
                            </div>
                        ) : (
                            <div style={{ maxHeight: '420px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                                {events.map((ev, i) => {
                                    const accent = SEVERITY_ACCENT[ev.severity] || 'var(--text-dim)';
                                    return (
                                        <div key={`${ev.timestamp}-${i}`} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.6rem', padding: '0.4rem 0.5rem', borderLeft: `2px solid ${accent}`, background: 'var(--bg-elevated)' }}>
                                            {ev.severity === 'critical'
                                                ? <AlertTriangle size={11} style={{ color: accent, flexShrink: 0, marginTop: '0.1rem' }} />
                                                : <span style={{ width: '11px', flexShrink: 0 }} />}
                                            <div style={{ flex: 1, minWidth: 0 }}>
                                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{formatTimestamp(ev.timestamp)}</span>
                                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700, color: accent, letterSpacing: '0.05em' }}>{ev.severity.toUpperCase()}</span>
                                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{ENGINE_LABEL[ev.engine] || ev.engine}</span>
                                                </div>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', marginTop: '0.1rem' }}>{ev.message}</div>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                    </div>

                    {/* K-227: Client Error Reports */}
                    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                            <Bug size={12} style={{ color: 'var(--red)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                                ЗВІТИ ПРО ПОМИЛКИ ВІД КОРИСТУВАЧІВ
                            </span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>({reports.length})</span>
                        </div>
                        {reportsError ? (
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{reportsError}</div>
                        ) : reports.length === 0 ? (
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1.5rem 0' }}>
                                ЗВІТІВ ЩЕ НЕ НАДІЙШЛО
                            </div>
                        ) : (
                            <div style={{ maxHeight: '420px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                                {reports.map(r => (
                                    <div key={r.id} style={{ padding: '0.5rem 0.6rem', borderLeft: `2px solid ${r.status === 'new' ? 'var(--red)' : 'var(--text-dim)'}`, background: 'var(--bg-elevated)' }}>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{new Date(r.created_at).toLocaleString('uk-UA', { hour12: false })}</span>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700, color: r.status === 'new' ? 'var(--red)' : 'var(--mint)' }}>{r.status.toUpperCase()}</span>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{r.user_id}</span>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{r.page_url}</span>
                                            {r.status === 'new' && (
                                                <button
                                                    onClick={() => markReviewed(r.id)}
                                                    style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.5rem', fontWeight: 700, color: 'var(--mint)', background: 'transparent', border: '1px solid var(--mint)', padding: '0.15rem 0.4rem', cursor: 'pointer' }}
                                                >
                                                    ПОЗНАЧИТИ ОПРАЦЬОВАНИМ
                                                </button>
                                            )}
                                        </div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', marginTop: '0.15rem', wordBreak: 'break-word' }}>{r.error_message}</div>
                                        {r.user_note && (
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-secondary)', marginTop: '0.2rem', fontStyle: 'italic' }}>&ldquo;{r.user_note}&rdquo;</div>
                                        )}
                                        {r.user_agent && (
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>{r.user_agent} · {r.viewport}</div>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </>
            )}
        </div>
    );
}
