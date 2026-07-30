'use client';

import { useEffect, useState } from 'react';
import { Activity, BarChart3, Loader2, Target, TrendingUp, Zap } from 'lucide-react';
import { LicenseService, UsageStats } from '@/lib/services/license-service';
import { ComputeService, JobStatus } from '@/lib/services/compute-service';

interface EngineDistribution {
    name: string;
    count: number;
    pct: number;
}

interface ProblemDistribution {
    name: string;
    count: number;
    pct: number;
}

function capitalize(s: string) { return s.charAt(0).toUpperCase() + s.slice(1); }

function buildEngineDistribution(jobs: JobStatus[]): EngineDistribution[] {
    const counts: Record<string, number> = {};
    for (const j of jobs) {
        const key = j.engine_used || 'unknown';
        counts[key] = (counts[key] || 0) + 1;
    }
    const total = jobs.length || 1;
    return Object.entries(counts).map(([name, count]) => ({
        name,
        count,
        pct: Math.round((count / total) * 100),
    })).sort((a, b) => b.count - a.count);
}

function buildProblemDistribution(jobs: JobStatus[]): ProblemDistribution[] {
    const counts: Record<string, number> = {};
    for (const j of jobs) {
        const key = j.problem_type || 'unknown';
        counts[key] = (counts[key] || 0) + 1;
    }
    const total = jobs.length || 1;
    return Object.entries(counts).map(([name, count]) => ({
        name: capitalize(name),
        count,
        pct: Math.round((count / total) * 100),
    })).sort((a, b) => b.count - a.count).slice(0, 6);
}

function MetricCard({ icon: Icon, label, value, sub }: {
    icon: React.ComponentType<{ size?: number }>; label: string; value: string; sub?: string;
}) {
    return (
        <div style={{
            flex: '1 1 150px',
            background: 'var(--bg-void)',
            border: '1px solid var(--border)',
            padding: '0.65rem 0.875rem',
        }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                <span style={{ color: 'var(--cyan)', flexShrink: 0, display: 'flex' }}><Icon size={11} /></span>
                <span className="section-label">{label}</span>
            </div>
            <div style={{
                fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700,
                color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)',
                lineHeight: 1.1, letterSpacing: '0.04em',
            }}>
                {value}
            </div>
            {sub && (
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.06em', marginTop: '0.2rem' }}>
                    {sub}
                </div>
            )}
        </div>
    );
}

export default function AnalyticsPage() {
    const [usage, setUsage]   = useState<UsageStats | null>(null);
    const [jobs, setJobs]     = useState<JobStatus[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError]   = useState('');

    useEffect(() => {
        async function load() {
            try {
                const [usg, jobList] = await Promise.allSettled([
                    LicenseService.getUsageStats(),
                    ComputeService.getJobs({ limit: 200 }),
                ]);
                if (usg.status === 'fulfilled') setUsage(usg.value);
                if (jobList.status === 'fulfilled') setJobs(jobList.value);
            } catch (e: unknown) {
                const err = e as { response?: { data?: { detail?: string } } };
                setError(err?.response?.data?.detail || 'FAILED TO LOAD ANALYTICS');
            } finally {
                setLoading(false);
            }
        }
        load();
    }, []);

    const engineDist  = buildEngineDistribution(jobs.filter(j => j.engine_used));
    const problemDist = buildProblemDistribution(jobs);

    const completedJobs = jobs.filter(j => j.status === 'completed');
    const avgExecMs = completedJobs.length > 0
        ? completedJobs.reduce((s, j) => s + (j.execution_time_ms || 0), 0) / completedJobs.length
        : 0;
    const avgQubits = jobs.length > 0
        ? Math.round(jobs.reduce((s, j) => s + j.qubit_count, 0) / jobs.length)
        : 0;
    const trendData = usage?.qubit_usage_trend || [];

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* ── Header ── */}
            <div style={{
                background: 'var(--bg-panel)', border: '1px solid var(--border)',
                borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem',
            }}>
                <h1 style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700,
                    letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0,
                }}>
                    ANALYTICS
                </h1>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    USAGE STATISTICS & TELEMETRY
                </p>
            </div>

            {error && (
                <div style={{
                    background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)',
                    padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)',
                    fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.06em',
                }}>
                    {error}
                </div>
            )}

            {loading ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '3rem', gap: '0.5rem' }}>
                    <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>
                        LOADING TELEMETRY…
                    </span>
                </div>
            ) : (
                <>
                    {/* ── Key Metrics ── */}
                    <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <MetricCard icon={TrendingUp} label="TOTAL JOBS" value={jobs.length.toLocaleString()}
                            sub={usage ? `${usage.requests_this_month} THIS MONTH` : 'ALL TIME'} />
                        <MetricCard icon={Zap} label="AVG RESPONSE"
                            value={usage ? `${usage.avg_response_time_ms.toFixed(0)}ms` : `${avgExecMs.toFixed(0)}ms`}
                            sub="PER VALIDATION" />
                        <MetricCard icon={Activity} label="SUCCESS RATE"
                            value={usage ? `${usage.success_rate}%` : '—'}
                            sub="LAST 30 DAYS" />
                        <MetricCard icon={Target} label="AVG QUBITS/JOB"
                            value={avgQubits > 0 ? avgQubits.toLocaleString() : '—'}
                            sub="PER COMPUTATION" />
                    </div>

                    {/* ── Request Volume Trend ── */}
                    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                        <div className="section-label" style={{ marginBottom: '0.75rem' }}>REQUEST VOLUME — LAST 7 DAYS</div>
                        {trendData.length === 0 ? (
                            <div style={{
                                height: '100px', display: 'flex', alignItems: 'center', justifyContent: 'center',
                                background: 'var(--bg-void)', border: '1px solid var(--border)',
                            }}>
                                <div style={{ textAlign: 'center' }}>
                                    <BarChart3 size={20} style={{ color: 'var(--text-dim)', marginBottom: '0.4rem' }} />
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>
                                        NO TREND DATA YET
                                    </div>
                                </div>
                            </div>
                        ) : (
                            <div style={{ display: 'flex', alignItems: 'flex-end', gap: '0.25rem', height: '100px' }}>
                                {trendData.map(({ date, qubits }) => {
                                    const maxVal = Math.max(...trendData.map(d => d.qubits), 1);
                                    const pct = Math.max(Math.round((qubits / maxVal) * 100), 4);
                                    return (
                                        <div key={date} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.2rem' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)' }}>{qubits}</span>
                                            <div style={{
                                                width: '100%', height: `${pct}%`,
                                                background: 'var(--cyan)', boxShadow: '0 0 4px rgba(0,240,255,0.4)',
                                                minHeight: '4px',
                                            }} />
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)' }}>
                                                {date.slice(5)}
                                            </span>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                    </div>

                    {/* ── Engine + Problem Distribution ── */}
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }} className="lg-two-col">

                        {/* Engine Distribution */}
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                            <div className="section-label" style={{ marginBottom: '0.75rem' }}>ENGINE USAGE DISTRIBUTION</div>
                            {engineDist.length === 0 ? (
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                    NO DATA YET
                                </div>
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                                    {engineDist.map((e, i) => (
                                        <div key={e.name}>
                                            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                                                <span style={{
                                                    fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                                                    color: 'var(--text-secondary)', letterSpacing: '0.04em',
                                                    overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                                                }}>
                                                    {e.name.toUpperCase().split(' (')[0]}
                                                </span>
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--cyan)', flexShrink: 0, marginLeft: '0.5em' }}>
                                                    {e.pct}%
                                                </span>
                                            </div>
                                            <div style={{ height: '3px', background: 'var(--border)', width: '100%' }}>
                                                <div style={{
                                                    height: '100%', width: `${e.pct}%`,
                                                    background: i === 0 ? 'var(--cyan)' : i === 1 ? 'var(--mint)' : 'var(--text-dim)',
                                                    transition: 'width 0.5s',
                                                }} />
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>

                        {/* Problem Distribution */}
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                            <div className="section-label" style={{ marginBottom: '0.75rem' }}>TOP PROBLEM TYPES</div>
                            {problemDist.length === 0 ? (
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                    NO JOBS YET
                                </div>
                            ) : (
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                                    {problemDist.map(p => (
                                        <div key={p.name} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                            <div>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em' }}>
                                                    {p.name.toUpperCase()}
                                                </div>
                                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>
                                                    {p.count} JOBS
                                                </div>
                                            </div>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--mint)' }}>
                                                {p.pct}%
                                            </span>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* ── Job Status Summary ── */}
                    {jobs.length > 0 && (
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                            <div className="section-label" style={{ marginBottom: '0.75rem' }}>JOB STATUS MATRIX</div>
                            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                                {(['completed', 'running', 'queued', 'failed'] as const).map(status => {
                                    const count = jobs.filter(j => j.status === status).length;
                                    const colorMap: Record<string, string> = {
                                        completed: 'var(--mint)',
                                        running:   'var(--cyan)',
                                        queued:    'var(--amber)',
                                        failed:    'var(--red)',
                                    };
                                    return (
                                        <div key={status} style={{
                                            flex: '1 1 100px',
                                            background: 'var(--bg-void)',
                                            border: '1px solid var(--border)',
                                            padding: '0.65rem',
                                            textAlign: 'center',
                                        }}>
                                            <div style={{
                                                fontFamily: 'var(--font-mono)', fontSize: '1.6rem', fontWeight: 700,
                                                color: colorMap[status], lineHeight: 1,
                                            }}>
                                                {count}
                                            </div>
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginTop: '0.3rem' }}>
                                                {status.toUpperCase()}
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                    )}
                </>
            )}
        </div>
    );
}
