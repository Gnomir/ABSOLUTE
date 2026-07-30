'use client';

import { useEffect, useRef, useState } from 'react';
import {
    AlertCircle,
    Clock,
    Loader2,
    Play,
    XCircle,
    Zap,
    Cpu,
    Activity,
    CheckCircle,
} from 'lucide-react';
import {
    ComputeService,
    EngineStatus,
    JobRequest,
    JobStatus,
} from '@/lib/services/compute-service';

const PROBLEM_TYPES = [
    { label: 'Portfolio Optimization', value: 'finance' },
    { label: 'Drug Screening',         value: 'pharma'   },
    { label: 'Route Optimization',     value: 'logistics' },
    { label: 'Risk Analysis',          value: 'finance'   },
    { label: 'Defense / Intelligence', value: 'defense'   },
    { label: 'Chemistry / VQE',        value: 'chemistry' },
    { label: 'Custom Algorithm',       value: 'custom'    },
];

const ENGINE_SPECS = [
    {
        id: 'rust_native',
        label: 'RUST NATIVE',
        range: '1 – 1,023',
        peak: '363.6M ops/sec',
        avg: '197.8M ops/sec',
        tier: 'STARTER+',
        complexity: 'O(1)',
    },
    {
        id: 'wasm',
        label: 'WASM LOG-SCALAR',
        range: '1 – 5,000,000,000',
        peak: '14.6M ops/sec',
        avg: '7.8M ops/sec',
        tier: 'PROFESSIONAL+',
        complexity: 'O(1)',
    },
    {
        id: 'sovereign',
        label: 'UNLIMITED SOVEREIGN',
        range: '> 5,000,000,000',
        peak: '~4.0M ops/sec',
        avg: '~4.0M ops/sec',
        tier: 'ENTERPRISE/UNLIMITED',
        complexity: 'O(1)',
    },
];

function jobStatusColor(status: string) {
    switch (status) {
        case 'running':   return 'var(--cyan)';
        case 'queued':    return 'var(--amber)';
        case 'completed': return 'var(--mint)';
        case 'failed':    return 'var(--red)';
        case 'cancelled': return 'var(--text-dim)';
        default:          return 'var(--text-dim)';
    }
}

function JobStatusTag({ status }: { status: string }) {
    const color = jobStatusColor(status);
    return (
        <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.55rem',
            fontWeight: 700,
            letterSpacing: '0.12em',
            padding: '0.15rem 0.45rem',
            border: `1px solid ${color}`,
            color,
            background: status === 'running' ? 'var(--cyan-dim)' : 'transparent',
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.3rem',
        }}>
            {status === 'running' && <Loader2 size={8} style={{ animation: 'spin 1s linear infinite' }} />}
            {status === 'queued'  && <Clock size={8} />}
            {status === 'completed' && <CheckCircle size={8} />}
            {status === 'failed'  && <AlertCircle size={8} />}
            {status === 'cancelled' && <XCircle size={8} />}
            {status.toUpperCase()}
        </span>
    );
}

function engineLabel(name: string) {
    const n = name.toLowerCase();
    if (n.includes('rust') || n.includes('native')) return 'RUST NATIVE';
    if (n.includes('sovereign') || n.includes('unlimited')) return 'UNLIMITED SOVEREIGN';
    return 'WASM LOG-SCALAR';
}

function formatTime(iso?: string) {
    if (!iso) return '—';
    const diff = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
    if (diff < 60) return `${diff}s ago`;
    if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
    return `${Math.round(diff / 3600)}h ago`;
}

export default function ComputePage() {
    const [problemType, setProblemType]   = useState('finance');
    const [qubits, setQubits]             = useState('');
    const [paramsJson, setParamsJson]     = useState('{}');
    const [priority, setPriority]         = useState<'speed' | 'accuracy' | 'balanced'>('balanced');
    const [submitting, setSubmitting]     = useState(false);
    const [formError, setFormError]       = useState('');

    const [activeJobs, setActiveJobs]         = useState<JobStatus[]>([]);
    const [completedJobs, setCompletedJobs]   = useState<JobStatus[]>([]);
    const [engines, setEngines]               = useState<EngineStatus[]>([]);
    const [loadingJobs, setLoadingJobs]       = useState(true);
    const [flash, setFlash]                   = useState(false);
    const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

    async function loadData() {
        try {
            const [all, eng] = await Promise.all([
                ComputeService.getJobs({ limit: 50 }),
                ComputeService.getEngineStatus(),
            ]);
            setActiveJobs(all.filter(j => j.status === 'running' || j.status === 'queued'));
            setCompletedJobs(
                all.filter(j => ['completed', 'failed', 'cancelled'].includes(j.status)).slice(0, 10)
            );
            setEngines(eng);
        } catch { /* silent */ } finally {
            setLoadingJobs(false);
        }
    }

    useEffect(() => {
        loadData();
        pollRef.current = setInterval(loadData, 5000);
        return () => { if (pollRef.current) clearInterval(pollRef.current); };
    }, []);

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault();
        setFormError('');
        const qubitNum = parseInt(qubits, 10);
        if (!qubits || isNaN(qubitNum) || qubitNum < 1) {
            setFormError('INVALID QUBIT COUNT — MIN 1');
            return;
        }
        let params: Record<string, unknown> = {};
        try { params = JSON.parse(paramsJson); } catch {
            setFormError('INVALID JSON — CHECK ALGORITHM PARAMETERS');
            return;
        }
        const req: JobRequest = {
            problem_type: problemType,
            qubit_count: qubitNum,
            algorithm_params: params,
            performance_priority: priority,
            target: 1.0,
        };
        setSubmitting(true);
        try {
            await ComputeService.createJob(req);
            setQubits('');
            setParamsJson('{}');
            setFlash(true);
            setTimeout(() => setFlash(false), 450);
            await loadData();
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setFormError(err?.response?.data?.detail || 'JOB CREATION FAILED');
        } finally {
            setSubmitting(false);
        }
    }

    async function handleCancel(jobId: string) {
        try {
            await ComputeService.cancelJob(jobId);
            await loadData();
        } catch { /* silent */ }
    }

    const detectEngine = (q: string) => {
        const n = parseInt(q, 10);
        if (!n || isNaN(n)) return null;
        if (n <= 1023) return 'RUST NATIVE — 363.6M ops/sec';
        if (n <= 5_000_000_000) return 'WASM LOG-SCALAR — 14.6M ops/sec';
        return 'UNLIMITED SOVEREIGN — ~4.0M ops/sec';
    };
    const predictedEngine = detectEngine(qubits);

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minHeight: 0 }}>

            {/* ── Module Header ── */}
            <div style={{
                background: 'var(--bg-panel)',
                border: '1px solid var(--border)',
                borderLeft: '3px solid var(--cyan)',
                padding: '0.875rem 1.125rem',
                display: 'flex',
                alignItems: 'center',
                gap: '0.875rem',
            }}>
                <div style={{
                    width: '2rem', height: '2rem',
                    border: '1px solid var(--border)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    color: 'var(--cyan)', flexShrink: 0,
                }}>
                    <Cpu size={14} />
                </div>
                <div style={{ flex: 1 }}>
                    <h1 style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700,
                        letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0,
                    }}>
                        COMPUTE ENGINE
                    </h1>
                    <p style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)',
                        letterSpacing: '0.05em', marginTop: '0.2rem',
                    }}>
                        DETERMINISTIC ORACLE — O(1) · cos²(2εθ)
                    </p>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                    <span className="dot-online" />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--mint)', letterSpacing: '0.1em' }}>
                        READY
                    </span>
                </div>
            </div>

            {/* ── ENGINE STATUS MATRIX ── */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>ENGINE STATUS MATRIX</div>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {ENGINE_SPECS.map((eng, i) => {
                        const live = engines.find(e =>
                            i === 0 ? (e.engine_name.toLowerCase().includes('rust') || e.engine_name.toLowerCase().includes('native'))
                            : i === 1 ? (e.engine_name.toLowerCase().includes('wasm') && !e.engine_name.toLowerCase().includes('sovereign'))
                            : (e.engine_name.toLowerCase().includes('sovereign') || e.engine_name.toLowerCase().includes('unlimited'))
                        );
                        const online = !live || live.status === 'online';
                        return (
                            <div key={eng.id} style={{
                                flex: '1 1 200px',
                                background: 'var(--bg-void)',
                                border: `1px solid ${online ? 'var(--border)' : 'var(--red)'}`,
                                borderLeft: `2px solid ${i === 0 ? 'var(--cyan)' : i === 1 ? 'rgba(0,240,255,0.5)' : 'rgba(0,240,255,0.25)'}`,
                                padding: '0.65rem 0.75rem',
                            }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                                    <span style={{
                                        fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
                                        letterSpacing: '0.1em', color: online ? 'var(--cyan)' : 'var(--red)',
                                    }}>
                                        {i + 1 < 10 ? `0${i + 1}` : i + 1}. {eng.label}
                                    </span>
                                    <span style={{
                                        fontFamily: 'var(--font-mono)', fontSize: '0.5rem',
                                        color: online ? 'var(--mint)' : 'var(--red)',
                                        letterSpacing: '0.08em',
                                    }}>
                                        {online ? '● ONLINE' : '● OFFLINE'}
                                    </span>
                                </div>
                                <div style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700,
                                    color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)', letterSpacing: '0.04em',
                                    lineHeight: 1.1,
                                }}>
                                    {live ? `${(live.peak_ops_sec / 1e6).toFixed(1)}M` : eng.peak.split(' ')[0]}
                                    <span style={{ fontSize: '0.55rem', fontWeight: 400, color: 'var(--text-dim)', marginLeft: '0.3em' }}>
                                        ops/sec peak
                                    </span>
                                </div>
                                <div style={{ marginTop: '0.4rem', display: 'flex', gap: '0.75rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.05em' }}>
                                        RANGE: {eng.range}
                                    </span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.05em' }}>
                                        {eng.tier}
                                    </span>
                                </div>
                                {live && (
                                    <div style={{ marginTop: '0.35rem' }}>
                                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>LOAD</span>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--cyan)' }}>
                                                {live.current_load.toFixed(0)}%
                                            </span>
                                        </div>
                                        <div style={{ height: '2px', background: 'var(--border)', width: '100%' }}>
                                            <div style={{
                                                height: '100%',
                                                width: `${live.current_load}%`,
                                                background: live.current_load > 80 ? 'var(--red)' : 'var(--cyan)',
                                                transition: 'width 0.5s',
                                            }} />
                                        </div>
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </div>
            </div>

            {/* ── Two-column: Control Panel + Active Jobs ── */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }} className="lg-two-col">

                {/* ── CONTROL PANEL ── */}
                <form onSubmit={handleSubmit} style={{
                    background: 'var(--bg-panel)',
                    border: '1px solid var(--border)',
                    padding: '0.875rem 1rem',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.75rem',
                }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>CONTROL PANEL — NEW COMPUTATION</div>

                    {/* Problem Type */}
                    <div>
                        <label style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
                            letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.3rem',
                        }}>
                            PROBLEM TYPE
                        </label>
                        <select
                            value={problemType}
                            onChange={e => setProblemType(e.target.value)}
                            style={{
                                width: '100%',
                                background: 'var(--bg-void)',
                                border: '1px solid var(--border)',
                                color: 'var(--text-primary)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.68rem',
                                padding: '0.45rem 0.6rem',
                                letterSpacing: '0.04em',
                                outline: 'none',
                                cursor: 'pointer',
                            }}
                        >
                            {PROBLEM_TYPES.map(pt => (
                                <option key={pt.value + pt.label} value={pt.value} style={{ background: '#0E1322' }}>
                                    {pt.label}
                                </option>
                            ))}
                        </select>
                    </div>

                    {/* Qubit Count */}
                    <div>
                        <label style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
                            letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.3rem',
                        }}>
                            DIMENSIONALITY (QUBITS)
                        </label>
                        <input
                            type="number"
                            value={qubits}
                            onChange={e => setQubits(e.target.value)}
                            placeholder="Enter N (1 – 5,000,000,000)"
                            className="input-qubits"
                            style={{ width: '100%', boxSizing: 'border-box' }}
                            min="1"
                            max="5000000000"
                        />
                        {predictedEngine && (
                            <div style={{
                                marginTop: '0.3rem',
                                fontFamily: 'var(--font-mono)', fontSize: '0.55rem',
                                color: 'var(--cyan)', letterSpacing: '0.06em',
                            }}>
                                → AUTO-ROUTE: {predictedEngine}
                            </div>
                        )}
                    </div>

                    {/* Priority */}
                    <div>
                        <label style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
                            letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.3rem',
                        }}>
                            PERFORMANCE PRIORITY
                        </label>
                        <div style={{ display: 'flex', gap: '0.4rem' }}>
                            {(['speed', 'balanced', 'accuracy'] as const).map(p => (
                                <button
                                    key={p}
                                    type="button"
                                    onClick={() => setPriority(p)}
                                    style={{
                                        flex: 1,
                                        fontFamily: 'var(--font-mono)',
                                        fontSize: '0.6rem',
                                        fontWeight: 600,
                                        letterSpacing: '0.1em',
                                        padding: '0.4rem 0',
                                        background: priority === p ? 'var(--cyan-dim)' : 'var(--bg-void)',
                                        border: `1px solid ${priority === p ? 'var(--cyan)' : 'var(--border)'}`,
                                        color: priority === p ? 'var(--cyan)' : 'var(--text-dim)',
                                        cursor: 'pointer',
                                        textTransform: 'uppercase',
                                        transition: 'all 0.12s',
                                    }}
                                >
                                    {p}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Algorithm Params */}
                    <div>
                        <label style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
                            letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.3rem',
                        }}>
                            ALGORITHM PARAMETERS (JSON)
                        </label>
                        <textarea
                            rows={3}
                            value={paramsJson}
                            onChange={e => setParamsJson(e.target.value)}
                            placeholder='{"iterations": 1000, "learning_rate": 0.01}'
                            style={{
                                width: '100%',
                                background: 'var(--bg-void)',
                                border: '1px solid var(--border)',
                                color: 'var(--text-primary)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.65rem',
                                padding: '0.45rem 0.6rem',
                                resize: 'vertical',
                                outline: 'none',
                                boxSizing: 'border-box',
                            }}
                        />
                    </div>

                    {formError && (
                        <div style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                            color: 'var(--red)', letterSpacing: '0.06em',
                            display: 'flex', alignItems: 'center', gap: '0.4rem',
                        }}>
                            <AlertCircle size={12} /> {formError}
                        </div>
                    )}

                    <button
                        type="submit"
                        disabled={submitting}
                        className="btn-execute"
                        style={{ width: '100%', opacity: submitting ? 0.7 : 1 }}
                    >
                        {submitting
                            ? <><Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} /> EXECUTING…</>
                            : <><Zap size={13} /> EXECUTE O(1) COMPUTATION</>
                        }
                    </button>
                </form>

                {/* ── ACTIVE JOBS ── */}
                <div style={{
                    background: 'var(--bg-panel)',
                    border: '1px solid var(--border)',
                    padding: '0.875rem 1rem',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0',
                }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>ACTIVE JOBS</span>
                        {loadingJobs && <Loader2 size={11} style={{ color: 'var(--text-dim)', animation: 'spin 1s linear infinite' }} />}
                    </div>

                    {!loadingJobs && activeJobs.length === 0 && (
                        <div style={{
                            fontFamily: 'var(--font-mono)', fontSize: '0.62rem',
                            color: 'var(--text-dim)', letterSpacing: '0.06em',
                            padding: '1.5rem 0', textAlign: 'center',
                        }}>
                            NO ACTIVE JOBS — QUEUE EMPTY
                        </div>
                    )}

                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                        {activeJobs.map(job => (
                            <div key={job.job_id} style={{
                                background: 'var(--bg-void)',
                                border: '1px solid var(--border)',
                                padding: '0.55rem 0.75rem',
                            }}>
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                                    <span style={{
                                        fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                                        color: 'var(--text-primary)', letterSpacing: '0.05em',
                                    }}>
                                        {job.problem_type.toUpperCase()} #{job.job_id.slice(-6).toUpperCase()}
                                    </span>
                                    <JobStatusTag status={job.status} />
                                </div>
                                <div style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '0.55rem',
                                    color: 'var(--text-dim)', letterSpacing: '0.04em',
                                    marginBottom: '0.3rem',
                                }}>
                                    {job.engine_used ? engineLabel(job.engine_used) : 'ROUTING…'} · {job.qubit_count.toLocaleString()} QUBITS
                                </div>
                                {job.progress > 0 && (
                                    <div>
                                        <div style={{ height: '2px', background: 'var(--border)', width: '100%', marginBottom: '0.2rem' }}>
                                            <div style={{
                                                height: '100%', width: `${job.progress}%`,
                                                background: 'var(--cyan)', transition: 'width 0.5s',
                                            }} />
                                        </div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--cyan)' }}>
                                            {job.progress.toFixed(0)}%
                                        </div>
                                    </div>
                                )}
                                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.25rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>
                                        {formatTime(job.started_at ?? job.created_at)}
                                    </span>
                                    {(job.status === 'queued' || job.status === 'running') && (
                                        <button
                                            onClick={() => handleCancel(job.job_id)}
                                            style={{
                                                fontFamily: 'var(--font-mono)', fontSize: '0.5rem', fontWeight: 700,
                                                letterSpacing: '0.1em', color: 'var(--red)',
                                                background: 'none', border: 'none', cursor: 'pointer', padding: 0,
                                            }}
                                        >
                                            CANCEL
                                        </button>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>

            {/* ── OUTPUT VAULT — Completed Jobs ── */}
            <div style={{
                background: 'var(--bg-panel)',
                border: '1px solid var(--border)',
                padding: '0.875rem 1rem',
            }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>OUTPUT VAULT — RECENT RESULTS</div>

                {!loadingJobs && completedJobs.length === 0 && (
                    <div style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.62rem',
                        color: 'var(--text-dim)', letterSpacing: '0.06em',
                        padding: '1.5rem 0', textAlign: 'center',
                    }}>
                        NO COMPLETED JOBS YET
                    </div>
                )}

                <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                    {completedJobs.map((job, idx) => (
                        <div key={job.job_id} style={{
                            display: 'grid',
                            gridTemplateColumns: '1fr auto auto auto auto',
                            gap: '0.75rem',
                            alignItems: 'center',
                            padding: '0.5rem 0',
                            borderBottom: idx < completedJobs.length - 1 ? '1px solid var(--border-dim)' : 'none',
                        }}>
                            {/* ID + type */}
                            <div>
                                <span style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                                    color: 'var(--text-primary)', letterSpacing: '0.04em',
                                }}>
                                    {job.problem_type.toUpperCase()}
                                </span>
                                <span style={{
                                    fontFamily: 'var(--font-mono)', fontSize: '0.55rem',
                                    color: 'var(--text-dim)', marginLeft: '0.5em',
                                }}>
                                    #{job.job_id.slice(-6).toUpperCase()}
                                </span>
                            </div>
                            {/* Qubits */}
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)' }}>
                                {job.qubit_count.toLocaleString()} Q
                            </span>
                            {/* Duration */}
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                {job.execution_time_ms ? `${(job.execution_time_ms / 1000).toFixed(2)}s` : '—'}
                            </span>
                            {/* Result */}
                            <span style={{
                                fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                                color: job.status === 'completed' ? 'var(--mint)' : 'var(--text-dim)',
                            }}>
                                {job.error_message
                                    ? 'ERR'
                                    : job.results
                                    ? `P=${job.results.probability?.toFixed(4) ?? '—'}`
                                    : '—'}
                            </span>
                            {/* Status */}
                            <JobStatusTag status={job.status} />
                        </div>
                    ))}
                </div>
            </div>

            {/* ── MANTISSA HORIZON bar ── */}
            <div style={{
                background: 'var(--bg-panel)',
                border: '1px solid var(--border)',
                padding: '0.6rem 1rem',
                display: 'flex',
                alignItems: 'center',
                gap: '1rem',
            }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', flexShrink: 0 }}>MANTISSA HORIZON</div>
                <div style={{ flex: 1, height: '4px', background: 'var(--border)' }}>
                    <div style={{
                        height: '100%',
                        width: qubits ? `${Math.min(100, (parseInt(qubits) / 1023) * 100)}%` : '0%',
                        background: `linear-gradient(90deg, var(--cyan), var(--mint))`,
                        transition: 'width 0.3s',
                        boxShadow: '0 0 6px rgba(0,240,255,0.4)',
                    }} />
                </div>
                <span style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                    color: 'var(--text-dim)', letterSpacing: '0.06em', flexShrink: 0,
                }}>
                    {qubits && parseInt(qubits) > 1023
                        ? 'N > 1023 — WASM DOMAIN'
                        : qubits && parseInt(qubits) > 0
                        ? `N=${parseInt(qubits)} — RUST NATIVE DOMAIN`
                        : 'ENTER N TO ROUTE'}
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexShrink: 0 }}>
                    <Activity size={11} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--cyan)', letterSpacing: '0.06em' }}>
                        cos²(2εθ)
                    </span>
                </div>
            </div>

            {/* Flash overlay */}
            {flash && (
                <div style={{
                    position: 'fixed', inset: 0, pointerEvents: 'none',
                    background: 'rgba(0,240,255,0.06)',
                    animation: 'execute-flash 0.45s ease-out forwards',
                    zIndex: 9999,
                }} />
            )}
        </div>
    );
}
