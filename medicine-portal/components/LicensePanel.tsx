'use client';

import { useEffect, useState } from 'react';
import { AlertTriangle, Calendar, CheckCircle, Cpu, Key, Loader2, Shield, XCircle } from 'lucide-react';
import { LicenseService, LicenseInfo, UsageStats, ComplianceScore, SessionInfo } from '@/lib/services/license-service';
import { HelpLink } from '@/components/HelpLink';

const TIER_QUBIT_LABEL: Record<string, string> = {
    starter: '1,023', professional: '5 МІЛЬЯРДІВ', enterprise: '5 МІЛЬЯРДІВ', unlimited: '∞',
};
// K-307 (19.09.2026, audit/findings/K.md): these prices were stale by
// ~34-172x -- last matched api/routes/subscriptions.py's PLANS before
// K-243's re-pricing (06.09.2026, $500/mo starter -> $29/mo, etc.).
// Real self-service prices (PLANS[tier]["price_monthly"] / 100). "unlimited"
// is never self-service (excluded from SubscribeRequest/PLANS' public
// list, see test_unlimited_also_excluded_from_self_service) -- shown as
// "CUSTOM" rather than a specific number a customer could click and
// expect to buy at.
const TIER_PRICE: Record<string, string> = {
    starter: '$29/міс', professional: '$49/міс', enterprise: '$79/міс', unlimited: 'ІНДИВІДУАЛЬНО',
};
const ALL_TIERS = ['starter', 'professional', 'enterprise', 'unlimited'];
const TIER_ACCENT: Record<string, string> = {
    starter: 'var(--cyan)', professional: 'var(--mint)', enterprise: 'var(--amber)', unlimited: 'var(--red)',
};

function formatDate(iso: string) {
    if (!iso) return '—';
    return new Date(iso).toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
}
function daysUntil(iso: string): number {
    return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}

function InfoRow({ label, value, accent, title }: { label: string; value: string; accent?: string; title?: string }) {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.15rem' }} title={title}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>{label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: accent || 'var(--text-primary)' }}>{value}</div>
        </div>
    );
}

export function LicensePanel() {
    const [info, setInfo]           = useState<LicenseInfo | null>(null);
    const [usage, setUsage]         = useState<UsageStats | null>(null);
    const [compliance, setCompliance] = useState<ComplianceScore | null>(null);
    const [sessions, setSessions]   = useState<SessionInfo[]>([]);
    const [loading, setLoading]     = useState(true);
    const [error, setError]         = useState('');
    const [revokingId, setRevokingId] = useState<string | null>(null);
    const [hwChangePending, setHwChangePending] = useState(false);

    useEffect(() => {
        async function load() {
            try {
                const [i, u, c, s] = await Promise.allSettled([
                    LicenseService.getLicenseInfo(),
                    LicenseService.getUsageStats(),
                    LicenseService.getComplianceScore(),
                    LicenseService.getActiveSessions(),
                ]);
                if (i.status === 'fulfilled') setInfo(i.value);
                else setError(i.reason?.response?.data?.detail || 'ЛІЦЕНЗІЮ НЕ ЗНАЙДЕНО — ВКАЖІТЬ X-LICENSE-KEY У НАЛАШТУВАННЯХ.');
                if (u.status === 'fulfilled' && u.value) setUsage(u.value);
                if (c.status === 'fulfilled' && c.value) setCompliance(c.value);
                if (s.status === 'fulfilled') setSessions(s.value);
            } catch (e: any) {
                setError(e?.response?.data?.detail || 'НЕ ВДАЛОСЯ ЗАВАНТАЖИТИ ДАНІ ЛІЦЕНЗІЇ');
            } finally { setLoading(false); }
        }
        load();
    }, []);

    async function handleRevokeSession(sessionId: string) {
        setRevokingId(sessionId);
        try {
            await LicenseService.revokeSession(sessionId);
            setSessions(prev => prev.filter(s => s.session_id !== sessionId));
        } catch (e: any) { alert(e?.response?.data?.detail || 'Не вдалося відкликати сесію'); }
        finally { setRevokingId(null); }
    }

    async function handleHardwareChange() {
        const reason = prompt('Причина запиту на зміну обладнання:');
        if (!reason) return;
        setHwChangePending(true);
        try {
            const res = await LicenseService.requestHardwareChange(reason);
            alert(res.message || 'Запит надіслано');
        } catch (e: any) { alert(e?.response?.data?.detail || 'Запит не вдався'); }
        finally { setHwChangePending(false); }
    }

    if (loading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem', gap: '0.5rem' }}>
                <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>ЗАВАНТАЖЕННЯ ДАНИХ ЛІЦЕНЗІЇ…</span>
            </div>
        );
    }

    if (error || !info) {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>КЕРУВАННЯ ЛІЦЕНЗІЄЮ</h1>
                </div>
                <div style={{ background: 'rgba(239,68,68,0.06)', border: '1px solid var(--red)', padding: '0.75rem 1rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.06em' }}>
                    {error || 'НЕМАЄ ЛІЦЕНЗІЙНОГО КЛЮЧА — ВКАЖІТЬ ЙОГО В НАЛАШТУВАННЯХ.'}
                </div>
            </div>
        );
    }

    const daysLeft = daysUntil(info.expires_at);
    const usagePct = usage && usage.requests_limit
        ? Math.min((usage.requests_this_month / usage.requests_limit) * 100, 100)
        : null;
    const tierAccent = TIER_ACCENT[info.tier] || 'var(--cyan)';

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* Header */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Key size={14} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>КЕРУВАННЯ ЛІЦЕНЗІЄЮ</h1>
                    <span style={{ marginLeft: 'auto' }}>
                        <HelpLink anchor="license" />
                    </span>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    ІНФО ПРО ЛІЦЕНЗІЮ — СТАТИСТИКА ВИКОРИСТАННЯ — ПРИВ'ЯЗКА ДО ОБЛАДНАННЯ — СЕСІЇ
                </p>
            </div>

            {/* License Overview */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${tierAccent}`, padding: '1rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: tierAccent, letterSpacing: '0.06em', textTransform: 'uppercase' }}>
                        {info.tier}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', border: `1px solid ${info.status === 'active' ? 'var(--mint)' : 'var(--red)'}`, color: info.status === 'active' ? 'var(--mint)' : 'var(--red)', padding: '0.1rem 0.35rem', letterSpacing: '0.06em' }}>
                        {info.status === 'active' ? '● АКТИВНА' : `● ${info.status.toUpperCase()}`}
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.875rem' }}>
                    {info.license_key}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                    <InfoRow
                        label="МАКС. КУБІТІВ"
                        value={TIER_QUBIT_LABEL[info.tier] || '—'}
                        accent={tierAccent}
                        title="Ліцензійна межа масштабу для A.B.S.O.L.U.T.E.'s O(1) амплітудної формули (K-187, 01.09.2026) — математичний параметр розмірності, не кількість фізичних кубітів."
                    />
                    <InfoRow label="ЗАПИТІВ/МІСЯЦЬ" value={info.max_validations_per_month ? info.max_validations_per_month.toLocaleString() : '∞'} />
                    <InfoRow label="СПЛИВАЄ" value={formatDate(info.expires_at)} accent={daysLeft <= 30 ? 'var(--red)' : undefined} />
                    <InfoRow label="ЗАЛИШИЛОСЬ ДНІВ" value={`${daysLeft}д`} accent={daysLeft <= 60 ? 'var(--amber)' : 'var(--mint)'} />
                </div>
            </div>

            {/* Expiry warning */}
            {daysLeft <= 60 && (
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(245,158,11,0.06)', border: '1px solid var(--amber)', padding: '0.6rem 0.875rem' }}>
                    <AlertTriangle size={12} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.05rem' }} />
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--amber)', letterSpacing: '0.04em' }}>
                        ЛІЦЕНЗІЯ СПЛИВАЄ ЧЕРЕЗ {daysLeft} ДН. — ЗВЕРНІТЬСЯ ДО ПІДТРИМКИ ДЛЯ ПРОДОВЖЕННЯ
                    </div>
                </div>
            )}

            {/* Stats Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>

                {/* Hardware Binding */}
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                        <Cpu size={11} style={{ color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>ПРИВ'ЯЗКА ДО ОБЛАДНАННЯ</span>
                    </div>
                    <InfoRow label="ID ОБЛАДНАННЯ" value={info.hardware_id ? `${info.hardware_id.slice(0, 8)}…${info.hardware_id.slice(-4)}` : 'НЕ ПРИВ\'ЯЗАНО'} />
                    <div style={{ marginTop: '0.5rem' }}>
                        <InfoRow label="ОЦІНКА ВІДПОВІДНОСТІ" value={compliance ? `${compliance.hardware_binding_score}/100` : '—'} accent="var(--mint)" />
                    </div>
                    <button
                        onClick={handleHardwareChange} disabled={hwChangePending}
                        style={{ marginTop: '0.75rem', width: '100%', padding: '0.4rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.04em', cursor: 'pointer', opacity: hwChangePending ? 0.5 : 1 }}
                    >
                        {hwChangePending ? 'НАДСИЛАННЯ…' : 'ЗАПИТАТИ ЗМІНУ ОБЛАДНАННЯ'}
                    </button>
                </div>

                {/* Usage Stats */}
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                        <Shield size={11} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>СТАТИСТИКА ПЕРЕВІРОК</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        <InfoRow label="ВСЬОГО ПЕРЕВІРОК" value={info.validation_count.toLocaleString()} />
                        <div>
                            <InfoRow label="ЦЬОГО МІСЯЦЯ" value={usage ? usage.requests_this_month.toLocaleString() : '—'} />
                            {usagePct !== null && (
                                <div style={{ marginTop: '0.3rem' }}>
                                    <div style={{ height: '3px', background: 'var(--border)' }}>
                                        <div style={{ height: '100%', width: `${usagePct}%`, background: usagePct > 80 ? 'var(--amber)' : 'var(--mint)', transition: 'width 0.5s' }} />
                                    </div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>{usagePct.toFixed(1)}% ВІД МІСЯЧНОГО ЛІМІТУ</div>
                                </div>
                            )}
                        </div>
                        <InfoRow label="РІВЕНЬ УСПІШНОСТІ" value={usage ? `${usage.success_rate}%` : '—'} accent="var(--mint)" />
                    </div>
                </div>

                {/* Important Dates */}
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                        <Calendar size={11} style={{ color: 'var(--amber)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>ІНФО ПРО ОБЛІКОВИЙ ЗАПИС</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        <InfoRow label="EMAIL" value={info.customer_email || '—'} />
                        <InfoRow label="СПЛИВАЄ" value={`${formatDate(info.expires_at)} (${daysLeft}д)`} accent={daysLeft <= 30 ? 'var(--red)' : undefined} />
                        <div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>МОДУЛІ</div>
                            {info.modules.length > 0 ? (
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                                    {info.modules.map(m => (
                                        <span key={m} style={{ background: 'rgba(6,182,212,0.1)', border: '1px solid rgba(6,182,212,0.35)', borderRadius: '0.25rem', padding: '0.1rem 0.4rem', fontSize: '0.58rem', fontFamily: 'var(--font-mono)', color: 'var(--cyan)', letterSpacing: '0.05em' }}>{m.toUpperCase()}</span>
                                    ))}
                                </div>
                            ) : (
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--mint)' }}>УСІ ВКЛЮЧЕНО</span>
                            )}
                        </div>
                    </div>
                </div>
            </div>

            {/* Compliance */}
            {compliance && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                        <Shield size={11} style={{ color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>БЕЗПЕКА ТА ВІДПОВІДНІСТЬ</span>
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }} className="lg-two-col">
                        <div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>ЗАГАЛЬНА ОЦІНКА</div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.6rem' }}>
                                <div style={{ flex: 1, height: '4px', background: 'var(--border)' }}>
                                    <div style={{
                                        height: '100%', width: `${compliance.overall_score}%`,
                                        background: compliance.overall_score >= 80 ? 'var(--mint)' : compliance.overall_score >= 50 ? 'var(--amber)' : 'var(--red)',
                                        transition: 'width 0.5s',
                                    }} />
                                </div>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: compliance.overall_score >= 80 ? 'var(--mint)' : 'var(--amber)' }}>
                                    {compliance.overall_score}/100
                                </span>
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                                    ГЕОГРАФІЧНА ПОСЛІДОВНІСТЬ:{' '}
                                    <span style={{ color: compliance.geographic_consistency ? 'var(--mint)' : 'var(--red)' }}>
                                        {compliance.geographic_consistency ? 'OK' : 'ПОПЕРЕДЖЕННЯ'}
                                    </span>
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                                    АКТИВНІСТЬ СЕСІЇ:{' '}
                                    <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>
                                        {compliance.session_activity_status.toUpperCase()}
                                    </span>
                                </div>
                            </div>
                        </div>
                        <div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>РЕКОМЕНДАЦІЇ</div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                                {compliance.recommendations.map((r, i) => (
                                    <div key={i} style={{ display: 'flex', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)' }}>
                                        <CheckCircle size={10} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.05rem' }} />
                                        {r}
                                    </div>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Active Sessions */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <span style={{ display: 'inline-block', width: '7px', height: '7px', borderRadius: '50%', background: sessions.length > 0 ? 'var(--mint)' : 'var(--text-dim)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>АКТИВНІ СЕСІЇ ({sessions.length})</span>
                </div>
                {sessions.length === 0 ? (
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>НЕМАЄ АКТИВНИХ СЕСІЙ</div>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                        {sessions.map((s, idx) => (
                            <div key={s.session_id} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.5rem 0.25rem', borderBottom: idx < sessions.length - 1 ? '1px solid var(--border)' : 'none' }}>
                                <div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.ip_address}</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                                        ПРИСТРІЙ: {s.device} · З: {s.first_seen}
                                    </div>
                                    {s.is_suspicious && (
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--red)', border: '1px solid var(--red)', padding: '0.05rem 0.3rem', letterSpacing: '0.06em', marginTop: '0.15rem', display: 'inline-block' }}>ПІДОЗРІЛА</span>
                                    )}
                                </div>
                                <button
                                    onClick={() => handleRevokeSession(s.session_id)} disabled={revokingId === s.session_id}
                                    style={{ padding: '0.35rem 0.6rem', background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.04em', cursor: 'pointer', opacity: revokingId === s.session_id ? 0.5 : 1 }}
                                >
                                    {revokingId === s.session_id ? <Loader2 size={10} style={{ animation: 'spin 1s linear infinite' }} /> : 'ВІДКЛИКАТИ'}
                                </button>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Plan Comparison */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>ПОРІВНЯТИ ТАРИФИ</div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                    {ALL_TIERS.map(tier => {
                        const isCurrent = info.tier === tier;
                        const accent = TIER_ACCENT[tier] || 'var(--text-dim)';
                        return (
                            <div key={tier} style={{ background: 'var(--bg-void)', border: `1px solid ${isCurrent ? accent : 'var(--border)'}`, borderTop: `3px solid ${accent}`, padding: '0.65rem 0.75rem' }}>
                                {isCurrent && (
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: accent, border: `1px solid ${accent}`, padding: '0.05rem 0.3rem', letterSpacing: '0.06em', display: 'inline-block', marginBottom: '0.3rem' }}>ПОТОЧНИЙ</div>
                                )}
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: accent, letterSpacing: '0.06em', marginBottom: '0.3rem', textTransform: 'uppercase' }}>{tier}</div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem' }}>{TIER_PRICE[tier]}</div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>≤ {TIER_QUBIT_LABEL[tier]} КУБІТІВ</div>
                            </div>
                        );
                    })}
                </div>
            </div>
        </div>
    );
}
