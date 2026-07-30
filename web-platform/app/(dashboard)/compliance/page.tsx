'use client';

import { useEffect, useState } from 'react';
import {
    AlertTriangle,
    CheckCircle,
    Clock,
    Loader2,
    MapPin,
    Shield,
    XCircle,
} from 'lucide-react';
import {
    LicenseService,
    ComplianceScore,
    SessionInfo,
} from '@/lib/services/license-service';

function formatDate(iso: string) {
    if (!iso) return '—';
    try { return new Date(iso).toLocaleString(); } catch { return iso; }
}

function auditDot(result: string): string {
    if (result === 'valid') return 'var(--mint)';
    if (result === 'invalid') return 'var(--red)';
    return 'var(--cyan)';
}

export default function CompliancePage() {
    const [compliance, setCompliance] = useState<ComplianceScore | null>(null);
    const [sessions, setSessions] = useState<SessionInfo[]>([]);
    const [auditLog, setAuditLog] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [revokingId, setRevokingId] = useState<string | null>(null);

    useEffect(() => {
        async function load() {
            try {
                const [c, s, log] = await Promise.allSettled([
                    LicenseService.getComplianceScore(),
                    LicenseService.getActiveSessions(),
                    LicenseService.getAuditLog(),
                ]);
                if (c.status === 'fulfilled') setCompliance(c.value);
                if (s.status === 'fulfilled') setSessions(s.value);
                if (log.status === 'fulfilled') setAuditLog(log.value);
            } catch (e: any) {
                setError(e?.response?.data?.detail || 'Failed to load compliance data');
            } finally {
                setLoading(false);
            }
        }
        load();
    }, []);

    async function handleRevoke(sessionId: string) {
        setRevokingId(sessionId);
        try {
            await LicenseService.revokeSession(sessionId);
            setSessions(prev => prev.filter(s => s.session_id !== sessionId));
        } catch (e: any) {
            alert(e?.response?.data?.detail || 'Failed to revoke session');
        } finally {
            setRevokingId(null);
        }
    }

    if (loading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem 0' }}>
                <Loader2 size={24} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
            </div>
        );
    }

    const score = compliance?.overall_score ?? 0;
    const scoreColor = score >= 80 ? 'var(--mint)' : score >= 50 ? 'var(--amber)' : 'var(--red)';
    const scoreLabel = score >= 80 ? 'EXCELLENT' : score >= 50 ? 'GOOD' : 'AT RISK';

    const panelStyle: React.CSSProperties = {
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        padding: '1rem 1.125rem',
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* Header */}
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Shield size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        COMPLIANCE &amp; SECURITY
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    SESSION ACTIVITY · SECURITY COMPLIANCE · AUDIT LOG
                </div>
            </div>

            {error && (
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--red)' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)' }}>▲ {error}</div>
                </div>
            )}

            {/* Score Banner */}
            <div style={{ ...panelStyle, borderLeft: `4px solid ${scoreColor}` }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem' }}>
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>
                            COMPLIANCE SCORE
                        </div>
                        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.3rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '3rem', fontWeight: 700, color: scoreColor, textShadow: `0 0 20px ${scoreColor}40`, lineHeight: 1 }}>
                                {score.toFixed(0)}
                            </span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', color: 'var(--text-dim)' }}>/100</span>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: scoreColor, letterSpacing: '0.1em', marginTop: '0.25rem' }}>
                            {scoreLabel}
                        </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                        {compliance && (
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textTransform: 'uppercase' }}>
                                STATUS: {compliance.session_activity_status}
                            </div>
                        )}
                        <div style={{ marginTop: '0.4rem', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                            <div style={{ width: '120px', height: '4px', background: 'var(--border)', position: 'relative' }}>
                                <div style={{ position: 'absolute', left: 0, top: 0, height: '100%', width: `${score}%`, background: scoreColor, transition: 'width 0.5s' }} />
                            </div>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{score.toFixed(0)}%</span>
                        </div>
                    </div>
                </div>
            </div>

            {/* Metrics Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.75rem' }}>
                {/* Hardware Binding */}
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                        <Shield size={11} style={{ color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)' }}>HARDWARE BINDING</span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: compliance && compliance.hardware_binding_score >= 50 ? 'var(--mint)' : 'var(--red)' }}>
                        {compliance ? (compliance.hardware_binding_score >= 50 ? 'COMPLIANT' : 'WARNING') : '—'}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                        SCORE: {compliance?.hardware_binding_score ?? '—'}/100
                    </div>
                </div>

                {/* Geographic Consistency */}
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                        <MapPin size={11} style={{ color: 'var(--amber)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)' }}>GEO CONSISTENCY</span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: compliance?.geographic_consistency ? 'var(--mint)' : 'var(--red)' }}>
                        {compliance ? (compliance.geographic_consistency ? 'VERIFIED' : 'INCONSISTENT') : '—'}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                        {compliance?.geographic_consistency ? 'SINGLE REGION' : 'MULTIPLE REGIONS'}
                    </div>
                </div>

                {/* Session Activity */}
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                        <Clock size={11} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)' }}>SESSION ACTIVITY</span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: compliance?.session_activity_status === 'nominal' ? 'var(--mint)' : compliance?.session_activity_status === 'warning' ? 'var(--amber)' : 'var(--red)', textTransform: 'uppercase' }}>
                        {compliance?.session_activity_status ?? '—'}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                        {sessions.length} ACTIVE SESSION{sessions.length !== 1 ? 'S' : ''}
                    </div>
                </div>
            </div>

            {/* Active Sessions */}
            <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.875rem', paddingBottom: '0.6rem', borderBottom: '1px solid var(--border)' }}>
                    <Shield size={12} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        ACTIVE SESSIONS
                    </span>
                    <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                        {sessions.length} SESSION{sessions.length !== 1 ? 'S' : ''}
                    </span>
                </div>
                {sessions.length === 0 ? (
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em', padding: '0.5rem 0' }}>
                        NO ACTIVE SESSIONS
                    </div>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                        {sessions.map((s, idx) => (
                            <div key={s.session_id} style={{
                                display: 'flex',
                                alignItems: 'flex-start',
                                justifyContent: 'space-between',
                                padding: '0.65rem 0',
                                borderBottom: idx < sessions.length - 1 ? '1px solid var(--border)' : 'none',
                                gap: '0.75rem',
                            }}>
                                <div style={{ flex: 1, minWidth: 0 }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem', flexWrap: 'wrap' }}>
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                            {s.ip_address}
                                        </span>
                                        {s.is_suspicious ? (
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '0.2rem', padding: '0.1rem 0.4rem', border: '1px solid var(--red)', background: 'rgba(239,68,68,0.08)' }}>
                                                <AlertTriangle size={9} style={{ color: 'var(--red)' }} />
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--red)', letterSpacing: '0.08em' }}>SUSPICIOUS</span>
                                            </span>
                                        ) : (
                                            <span style={{ display: 'flex', alignItems: 'center', gap: '0.2rem', padding: '0.1rem 0.4rem', border: '1px solid var(--mint)', background: 'rgba(0,255,133,0.06)' }}>
                                                <CheckCircle size={9} style={{ color: 'var(--mint)' }} />
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--mint)', letterSpacing: '0.08em' }}>VERIFIED</span>
                                            </span>
                                        )}
                                    </div>
                                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                                        {[
                                            { l: 'DEVICE', v: s.device },
                                            { l: 'FIRST SEEN', v: formatDate(s.first_seen) },
                                            { l: 'SESSION ID', v: `${s.session_id.slice(0, 12)}…` },
                                        ].map(({ l, v }) => (
                                            <div key={l}>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>{l}</div>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{v}</div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                                <button
                                    onClick={() => handleRevoke(s.session_id)}
                                    disabled={revokingId === s.session_id}
                                    style={{
                                        padding: '0.35rem 0.7rem',
                                        border: '1px solid var(--red)',
                                        background: 'transparent',
                                        color: 'var(--red)',
                                        fontFamily: 'var(--font-mono)',
                                        fontSize: '0.58rem',
                                        letterSpacing: '0.06em',
                                        cursor: revokingId === s.session_id ? 'not-allowed' : 'pointer',
                                        display: 'flex',
                                        alignItems: 'center',
                                        gap: '0.3rem',
                                        flexShrink: 0,
                                        opacity: revokingId === s.session_id ? 0.5 : 1,
                                    }}
                                >
                                    {revokingId === s.session_id ? (
                                        <Loader2 size={10} style={{ animation: 'spin 0.8s linear infinite' }} />
                                    ) : (
                                        <><XCircle size={10} />REVOKE</>
                                    )}
                                </button>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Recommendations */}
            {compliance && compliance.recommendations.length > 0 && (
                <div style={panelStyle}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                        SECURITY RECOMMENDATIONS
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        {compliance.recommendations.map((rec, i) => (
                            <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', padding: '0.5rem 0.6rem', border: '1px solid rgba(0,240,255,0.2)', background: 'rgba(0,240,255,0.04)' }}>
                                <Shield size={11} style={{ color: 'var(--cyan)', flexShrink: 0, marginTop: '0.05rem' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', letterSpacing: '0.02em' }}>{rec}</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Audit Log */}
            <div style={panelStyle}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                    RECENT AUDIT LOG
                </div>
                {auditLog.length === 0 ? (
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>NO AUDIT EVENTS YET</div>
                ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                        {auditLog.slice(0, 20).map((log: any, idx) => (
                            <div key={log.id} style={{
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'space-between',
                                padding: '0.45rem 0',
                                borderBottom: idx < Math.min(auditLog.length, 20) - 1 ? '1px solid var(--border)' : 'none',
                            }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                                    <div style={{ width: '6px', height: '6px', background: auditDot(log.validation_result), flexShrink: 0 }} />
                                    <div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)' }}>
                                            {(log.validation_result || 'event').toUpperCase()} — {log.ip_address || 'UNKNOWN'}
                                        </div>
                                        {log.threat_score > 0 && (
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--red)', marginTop: '0.1rem' }}>
                                                THREAT: {log.threat_score?.toFixed(2)}
                                            </div>
                                        )}
                                    </div>
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.04em', whiteSpace: 'nowrap', marginLeft: '0.5rem' }}>
                                    {formatDate(log.validation_timestamp)}
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}
