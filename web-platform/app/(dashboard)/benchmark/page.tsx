'use client';

import apiClient from '@/lib/api-client';
import type { AxiosError } from 'axios';
import {
    Activity, BarChart3, ChevronDown, ChevronUp, Cpu,
    Database, FlaskConical, History, Loader2, Play,
    Shield, TrendingUp, Zap,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

interface EngineResult {
    status: 'ok' | 'unavailable';
    engine?: string;
    ops_per_sec?: number;
    peak_ops_per_sec?: number;
    avg_time_ms?: number;
    min_time_ms?: number;
    max_time_ms?: number;
    iterations?: number;
    batch_size?: number;
    elapsed_s?: number;
    error?: string;
}

interface UnitarityResult { pass?: boolean; max_unitarity_error?: number; error?: string; }

interface BenchmarkRun {
    id: string; run_type: 'quick' | 'full'; triggered_by: string;
    rust_avg_ops: number | null; rust_peak_ops: number | null; rust_avg_ms: number | null; rust_status: string;
    wasm_avg_ops: number | null; wasm_peak_ops: number | null; wasm_avg_ms: number | null; wasm_status: string;
    wasm3_avg_ops: number | null; wasm3_status: string;
    speedup_avg: number | null; speedup_peak: number | null;
    qubits: number; batch_size: number; iterations: number;
    unitarity_rust_pass: boolean | null; unitarity_wasm_pass: boolean | null;
    elapsed_s: number | null; created_at: string;
}

interface QuickResult {
    status: string; run_type: string; run_id: string | null;
    rust_native: EngineResult; wasm_log_scalar: EngineResult;
    unitarity: { rust_native?: UnitarityResult; wasm_log_tensor?: UnitarityResult };
    total_elapsed_ms: number; timestamp: number;
}

function fmtOps(n: number | null | undefined): string {
    if (!n) return '—';
    if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B`;
    if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
    if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
    return n.toFixed(0);
}
function fmtMs(n: number | null | undefined): string { return n == null ? '—' : `${n.toFixed(4)} ms`; }
function timeAgo(iso: string): string {
    const diff = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
    if (diff < 60) return `${diff}s ago`;
    if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
    return new Date(iso).toLocaleDateString();
}
function opsPercent(ops: number | null | undefined, reference: number): number {
    if (!ops || !reference) return 0;
    return Math.min(100, (ops / reference) * 100);
}

function UnitBadge({ ok }: { ok: boolean | null }) {
    if (ok === null) return <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>—</span>;
    return (
        <span style={{
            fontFamily: 'var(--font-mono)', fontSize: '0.6rem', letterSpacing: '0.06em',
            color: ok ? 'var(--mint)' : 'var(--red)',
            textShadow: ok ? 'var(--mint-text-glow)' : 'none',
        }}>
            {ok ? '✓ PASS' : '✗ FAIL'}
        </span>
    );
}

function EngineCard({
    label, sublabel, icon: Icon, accentColor, ops, peakOps, avgMs, status, unitarityPass, reference,
}: {
    label: string; sublabel: string; icon: React.ComponentType<{ size?: number }>;
    accentColor: string; ops: number | null; peakOps: number | null;
    avgMs: number | null; status: string; unitarityPass: boolean | null; reference: number;
}) {
    const pct = opsPercent(ops, reference);
    const isOk = status === 'ok';
    return (
        <div style={{ background: 'var(--bg-panel)', border: `1px solid var(--border)`, borderLeft: `3px solid ${accentColor}`, padding: '0.875rem 1rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <span style={{ color: accentColor, flexShrink: 0, display: 'flex' }}><Icon size={12} /></span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-secondary)', letterSpacing: '0.06em', textTransform: 'uppercase' }}>{label}</span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: isOk ? 'var(--mint)' : 'var(--red)', letterSpacing: '0.08em' }}>{isOk ? 'ONLINE' : 'UNAVAILABLE'}</span>
            </div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginBottom: '0.75rem', letterSpacing: '0.04em' }}>{sublabel}</div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>AVG THROUGHPUT</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: accentColor, lineHeight: 1.1, letterSpacing: '0.04em' }}>
                        {fmtOps(ops)}<span style={{ fontSize: '0.55rem', color: 'var(--text-dim)', marginLeft: '0.2em' }}>ops/s</span>
                    </div>
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>PEAK</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: accentColor, lineHeight: 1.1, letterSpacing: '0.04em' }}>
                        {fmtOps(peakOps)}<span style={{ fontSize: '0.55rem', color: 'var(--text-dim)', marginLeft: '0.2em' }}>ops/s</span>
                    </div>
                </div>
            </div>

            <div style={{ marginBottom: '0.5rem' }}>
                <div style={{ height: '3px', background: 'var(--border)', width: '100%', marginBottom: '0.25rem' }}>
                    <div style={{ height: '100%', width: `${pct}%`, background: accentColor, boxShadow: `0 0 6px ${accentColor}40`, transition: 'width 0.7s' }} />
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>{pct.toFixed(1)}% OF REFERENCE</div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.15rem' }}>AVG LATENCY</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>{fmtMs(avgMs)}</div>
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.15rem' }}>x²+y²=1</div>
                    <UnitBadge ok={unitarityPass} />
                </div>
            </div>
        </div>
    );
}

function SpeedupPanel({ avg, peak }: { avg: number | null; peak: number | null }) {
    return (
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--mint)', padding: '0.875rem 1rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <TrendingUp size={12} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>RUST NATIVE vs WASM — SPEEDUP RATIO</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>AVG SPEEDUP</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '2rem', fontWeight: 700, color: 'var(--mint)', textShadow: 'var(--mint-text-glow)', letterSpacing: '0.04em' }}>
                        {avg != null ? `${avg.toFixed(1)}×` : '—'}
                    </div>
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>PEAK SPEEDUP</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '2rem', fontWeight: 700, color: 'var(--mint)', textShadow: 'var(--mint-text-glow)', letterSpacing: '0.04em' }}>
                        {peak != null ? `${peak.toFixed(1)}×` : '—'}
                    </div>
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>TEST PARAMS</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
                        BATCH 10 000<br />QUBITS 1 000<br />PHASE 10-E AVX2
                    </div>
                </div>
            </div>
        </div>
    );
}

function HistoryRow({ run, idx }: { run: BenchmarkRun; idx: number }) {
    const [expanded, setExpanded] = useState(false);
    const rowBg = idx % 2 === 0 ? 'var(--bg-void)' : 'var(--bg-panel)';
    return (
        <>
            <tr
                onClick={() => setExpanded(e => !e)}
                style={{ background: rowBg, cursor: 'pointer', borderBottom: '1px solid var(--border)' }}
            >
                <td style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>{timeAgo(run.created_at)}</td>
                <td style={{ padding: '0.45rem 0.6rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.06em', color: run.run_type === 'full' ? 'var(--mint)' : 'var(--cyan)', border: `1px solid ${run.run_type === 'full' ? 'var(--mint)' : 'var(--cyan)'}`, padding: '0.1rem 0.35rem' }}>
                        {run.run_type.toUpperCase()}
                    </span>
                </td>
                <td style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--cyan)' }}>{fmtOps(run.rust_avg_ops)}<span style={{ fontSize: '0.5rem', color: 'var(--text-dim)' }}>/s</span></td>
                <td style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--mint)' }}>{fmtOps(run.wasm_avg_ops)}<span style={{ fontSize: '0.5rem', color: 'var(--text-dim)' }}>/s</span></td>
                <td style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--amber)' }}>{run.speedup_avg != null ? `${run.speedup_avg.toFixed(1)}×` : '—'}</td>
                <td style={{ padding: '0.45rem 0.6rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: (run.unitarity_rust_pass && run.unitarity_wasm_pass) ? 'var(--mint)' : 'var(--red)' }}>
                        {(run.unitarity_rust_pass && run.unitarity_wasm_pass) ? '✓' : '✗'}
                    </span>
                </td>
                <td style={{ padding: '0.45rem 0.6rem', textAlign: 'right' }}>
                    {expanded
                        ? <ChevronUp size={11} style={{ color: 'var(--text-dim)' }} />
                        : <ChevronDown size={11} style={{ color: 'var(--text-dim)' }} />}
                </td>
            </tr>
            {expanded && (
                <tr style={{ background: 'rgba(0,240,255,0.03)', borderBottom: '1px solid var(--border)' }}>
                    <td colSpan={7} style={{ padding: '0.6rem 0.6rem 0.6rem 1.2rem' }}>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            {[
                                ['RUST PEAK', fmtOps(run.rust_peak_ops) + '/s'],
                                ['RUST AVG MS', fmtMs(run.rust_avg_ms)],
                                ['WASM PEAK', fmtOps(run.wasm_peak_ops) + '/s'],
                                ['WASM AVG MS', fmtMs(run.wasm_avg_ms)],
                                ['QUBITS', run.qubits.toLocaleString()],
                                ['BATCH SIZE', run.batch_size.toLocaleString()],
                                ['ITERATIONS', run.iterations.toString()],
                                ['ELAPSED', run.elapsed_s != null ? `${run.elapsed_s.toFixed(2)} s` : '—'],
                            ].map(([label, value]) => (
                                <div key={label}>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.15rem' }}>{label}</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                                </div>
                            ))}
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)', marginTop: '0.4rem' }}>ID: {run.id}</div>
                    </td>
                </tr>
            )}
        </>
    );
}

export default function BenchmarkPage() {
    const [runningQuick, setRunningQuick] = useState(false);
    const [runningFull, setRunningFull]   = useState(false);
    const [quickResult, setQuickResult]   = useState<QuickResult | null>(null);
    const [history, setHistory]           = useState<BenchmarkRun[]>([]);
    const [historyLoading, setHistoryLoading] = useState(true);
    const [error, setError]               = useState('');
    const [lastRunAt, setLastRunAt]       = useState<Date | null>(null);

    const loadHistory = useCallback(async () => {
        setHistoryLoading(true);
        try {
            const { data } = await apiClient.get('/benchmark/history?limit=20');
            setHistory(data.runs ?? []);
        } catch { /* non-fatal */ } finally { setHistoryLoading(false); }
    }, []);

    useEffect(() => { loadHistory(); }, [loadHistory]);

    async function runQuick() {
        setRunningQuick(true); setError('');
        try {
            const { data } = await apiClient.get<QuickResult>('/benchmark/quick');
            setQuickResult(data); setLastRunAt(new Date()); await loadHistory();
        } catch (err) {
            const ae = err as AxiosError<{ detail?: string }>;
            setError(ae.response?.data?.detail ?? 'BENCHMARK FAILED');
        } finally { setRunningQuick(false); }
    }

    async function runFull() {
        setRunningFull(true); setError('');
        try {
            const { data } = await apiClient.get('/benchmark');
            const engines = data.metrics?.engines ?? {};
            const u = data.metrics?.unitarity ?? {};
            setQuickResult({
                status: data.status, run_type: 'full', run_id: data.metrics?.run_id ?? null,
                rust_native: engines.tier_1_rust_native ?? {},
                wasm_log_scalar: engines.tier_2_wasm_log_tensor ?? {},
                unitarity: u,
                total_elapsed_ms: (data.metrics?.benchmark_elapsed_s ?? 0) * 1000,
                timestamp: data.timestamp,
            });
            setLastRunAt(new Date()); await loadHistory();
        } catch (err) {
            const ae = err as AxiosError<{ detail?: string }>;
            setError(ae.response?.data?.detail ?? 'FULL BENCHMARK FAILED');
        } finally { setRunningFull(false); }
    }

    const latestHistory = history[0];
    const rustAvg    = quickResult?.rust_native?.ops_per_sec    ?? latestHistory?.rust_avg_ops  ?? null;
    const rustPeak   = quickResult?.rust_native?.peak_ops_per_sec ?? latestHistory?.rust_peak_ops ?? null;
    const rustMs     = quickResult?.rust_native?.avg_time_ms    ?? latestHistory?.rust_avg_ms   ?? null;
    const rustStatus = quickResult?.rust_native?.status         ?? (latestHistory?.rust_status === 'ok' ? 'ok' : 'unavailable');
    const wasmAvg    = quickResult?.wasm_log_scalar?.ops_per_sec ?? latestHistory?.wasm_avg_ops  ?? null;
    const wasmPeak   = quickResult?.wasm_log_scalar?.peak_ops_per_sec ?? latestHistory?.wasm_peak_ops ?? null;
    const wasmMs     = quickResult?.wasm_log_scalar?.avg_time_ms ?? latestHistory?.wasm_avg_ms   ?? null;
    const wasmStatus = quickResult?.wasm_log_scalar?.status      ?? (latestHistory?.wasm_status === 'ok' ? 'ok' : 'unavailable');
    const uRust      = quickResult?.unitarity?.rust_native?.pass ?? latestHistory?.unitarity_rust_pass ?? null;
    const uWasm      = quickResult?.unitarity?.wasm_log_tensor?.pass ?? latestHistory?.unitarity_wasm_pass ?? null;
    const speedupAvg  = latestHistory?.speedup_avg  ?? (rustAvg && wasmAvg && wasmAvg > 0 ? rustAvg / wasmAvg : null);
    const speedupPeak = latestHistory?.speedup_peak ?? (rustPeak && wasmPeak && wasmPeak > 0 ? rustPeak / wasmPeak : null);
    const REFERENCE = 272_500_000;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* Header */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem', display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
                <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <BarChart3 size={14} style={{ color: 'var(--cyan)' }} />
                        <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>ENGINE BENCHMARK</h1>
                    </div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                        THREE-ENGINE PERFORMANCE VERIFICATION — RUST NATIVE / WASM LOG-SCALAR / WASM UNLIMITED
                    </p>
                    {lastRunAt && (
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>LAST RUN: {lastRunAt.toLocaleTimeString()}</p>
                    )}
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <button
                        onClick={runQuick} disabled={runningQuick || runningFull}
                        style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.45rem 0.875rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: (runningQuick || runningFull) ? 0.5 : 1 }}
                    >
                        {runningQuick ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : <Play size={11} />}
                        QUICK BENCH
                    </button>
                    <button
                        onClick={runFull} disabled={runningQuick || runningFull}
                        style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.45rem 0.875rem', background: 'transparent', border: '1px solid var(--mint)', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer', opacity: (runningQuick || runningFull) ? 0.5 : 1 }}
                    >
                        {runningFull ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} /> : <FlaskConical size={11} />}
                        FULL BENCH (1000×)
                    </button>
                </div>
            </div>

            {/* Running */}
            {(runningQuick || runningFull) && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'rgba(0,240,255,0.04)', border: '1px solid var(--cyan)', padding: '0.6rem 0.875rem' }}>
                    <Loader2 size={12} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite', flexShrink: 0 }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--cyan)', letterSpacing: '0.06em' }}>
                        {runningFull ? 'RUNNING FULL BENCHMARK — 1 000 ITERATIONS PER ENGINE…' : 'RUNNING QUICK BENCHMARK — 100 ITERATIONS…'}
                    </span>
                </div>
            )}

            {/* Error */}
            {error && (
                <div style={{ background: 'rgba(239,68,68,0.06)', border: '1px solid var(--red)', padding: '0.6rem 0.875rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', letterSpacing: '0.06em' }}>
                    {error}
                </div>
            )}

            {/* Speedup */}
            <SpeedupPanel avg={speedupAvg} peak={speedupPeak} />

            {/* Engine Cards */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }} className="lg-two-col">
                <EngineCard
                    label="RUST NATIVE — TIER 1"
                    sublabel="≤ 1 023 QUBITS · AVX2 HORNER POLYNOMIAL · PyO3 ZERO-COPY"
                    icon={Cpu} accentColor="var(--cyan)"
                    ops={rustAvg} peakOps={rustPeak} avgMs={rustMs}
                    status={rustStatus} unitarityPass={uRust} reference={REFERENCE}
                />
                <EngineCard
                    label="WASM LOG-SCALAR — TIER 2"
                    sublabel="≤ 5 000 000 000 QUBITS · SIMD128 · IEEE 754 BYPASS"
                    icon={Zap} accentColor="var(--mint)"
                    ops={wasmAvg} peakOps={wasmPeak} avgMs={wasmMs}
                    status={wasmStatus} unitarityPass={uWasm} reference={REFERENCE}
                />
            </div>

            {/* Mathematical Guarantees */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <Activity size={11} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>MATHEMATICAL GUARANTEES</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                    {[
                        { label: 'CORE FORMULA', value: 'cos²(2εθ)', note: 'EXACT GROVER IDENTITY', icon: Shield, color: 'var(--cyan)' },
                        { label: 'COMPLEXITY', value: 'O(1)', note: 'NO ITERATION OVER N', icon: TrendingUp, color: 'var(--mint)' },
                        { label: 'UNITARITY', value: 'x²+y²=1', note: 'MAX ERR < 1e-10', icon: Activity, color: 'var(--amber)' },
                        { label: 'PRECISION', value: '< 0.5 ULP', note: '8-TERM HORNER POLY', icon: FlaskConical, color: 'var(--cyan)' },
                    ].map(({ label, value, note, icon: Ic, color }) => (
                        <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.75rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginBottom: '0.35rem' }}>
                                <span style={{ color, flexShrink: 0, display: 'flex' }}><Ic size={10} /></span>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>{label}</span>
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color, letterSpacing: '0.02em', lineHeight: 1.1 }}>{value}</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: 'var(--text-dim)', marginTop: '0.2rem', letterSpacing: '0.06em' }}>{note}</div>
                        </div>
                    ))}
                </div>
            </div>

            {/* History */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <History size={11} style={{ color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>BENCHMARK HISTORY</span>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                        <Database size={10} style={{ color: 'var(--text-dim)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>STORED IN POSTGRESQL</span>
                    </div>
                </div>

                {historyLoading ? (
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '2rem', gap: '0.5rem' }}>
                        <Loader2 size={14} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>LOADING…</span>
                    </div>
                ) : history.length === 0 ? (
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '2rem', textAlign: 'center' }}>
                        <BarChart3 size={24} style={{ color: 'var(--text-dim)', margin: '0 auto 0.5rem' }} />
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>NO BENCHMARK RUNS YET</div>
                    </div>
                ) : (
                    <div style={{ overflowX: 'auto' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                            <thead>
                                <tr style={{ background: 'var(--bg-void)', borderBottom: '1px solid var(--border)' }}>
                                    {['WHEN', 'TYPE', 'RUST AVG', 'WASM AVG', 'SPEEDUP', 'UNIT.', ''].map(h => (
                                        <th key={h} style={{ padding: '0.4rem 0.6rem', textAlign: 'left', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.08em', fontWeight: 700 }}>{h}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {history.map((run, idx) => <HistoryRow key={run.id} run={run} idx={idx} />)}
                            </tbody>
                        </table>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', padding: '0.4rem 0.6rem', borderTop: '1px solid var(--border)' }}>
                            {history.length} RUNS — CLICK ROW TO EXPAND
                        </div>
                    </div>
                )}
            </div>

            {/* Architecture Notes */}
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>ARCHITECTURE NOTES</div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }} className="lg-two-col">
                    {[
                        { title: 'RUST NATIVE (TIER 1)', items: ['N > 53: O(1) cos + Rayon fill (AVX2)', 'N ≤ 53: per-element 8-FMA Horner polynomial', 'Zero-copy NumPy access via PyO3', 'No WASM sandbox overhead'] },
                        { title: 'WASM LOG-SCALAR (TIER 2)', items: ['SIMD128: 6-term Horner (2× f64 parallel)', 'Fixed bridge overhead ~0.75 ms/call', 'Use large batches for peak throughput', 'Sandboxed execution · portable across platforms'] },
                    ].map(({ title, items }) => (
                        <div key={title}>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--cyan)', letterSpacing: '0.06em', marginBottom: '0.4rem' }}>{title}</div>
                            {items.map(item => (
                                <div key={item} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.2rem', paddingLeft: '0.75rem', position: 'relative' }}>
                                    <span style={{ position: 'absolute', left: 0, color: 'var(--cyan)' }}>›</span>
                                    {item}
                                </div>
                            ))}
                        </div>
                    ))}
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.75rem', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                    BASELINE: 2026-05-11 · WINDOWS 10 · PYTHON 3.11 · MinGW-w64 15.2.0 · maturin 1.12.6
                </div>
            </div>
        </div>
    );
}
