'use client';

import apiClient from '@/lib/api-client';
import type { AxiosError } from 'axios';
import { AlertTriangle, Calculator, CheckCircle, Loader2, TrendingDown, Zap } from 'lucide-react';
import { useState } from 'react';

const panelStyle: React.CSSProperties = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    padding: '1.125rem 1.25rem',
};

const inputStyle: React.CSSProperties = {
    width: '100%',
    padding: '0.55rem 0.75rem',
    background: 'var(--bg-void)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    letterSpacing: '0.04em',
    outline: 'none',
    boxSizing: 'border-box' as const,
};

const labelStyle: React.CSSProperties = {
    fontFamily: 'var(--font-mono)',
    fontSize: '0.58rem',
    fontWeight: 700,
    letterSpacing: '0.1em',
    color: 'var(--text-dim)',
    textTransform: 'uppercase' as const,
    display: 'block',
    marginBottom: '0.3rem',
};

function ResultRow({ label, value, accent }: { label: string; value: string; accent?: string }) {
    return (
        <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
            <div style={{ ...labelStyle, marginBottom: '0.15rem' }}>{label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: accent || 'var(--text-primary)' }}>
                {value}
            </div>
        </div>
    );
}

function ErrorBanner({ msg }: { msg: string }) {
    return (
        <div style={{ padding: '0.5rem 0.75rem', border: '1px solid var(--red)', background: 'rgba(239,68,68,0.06)', marginTop: '0.75rem' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)' }}>▲ {msg}</span>
        </div>
    );
}

export default function ToolsPage() {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
            {/* Header */}
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Calculator size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        MATHEMATICAL TOOLS
                    </span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    P0+P1+P2 GEOMETRIC AND TOPOLOGICAL CALCULATORS
                </div>
            </div>

            <PoincareTool />
            <RicciTool />
            <RiemannTool />
        </div>
    );
}

// ─── Poincaré Disk Tool ───────────────────────────────────────────────────────

function PoincareTool() {
    const [qubits, setQubits] = useState(2048);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<{
        hyperbolic_radius?: number;
        regime?: string;
        selected_engine?: string;
        qubits?: number;
        formula?: string;
    } | null>(null);
    const [error, setError] = useState('');

    async function compute() {
        setLoading(true);
        setError('');
        setResult(null);
        try {
            const { data } = await apiClient.get(`/math/poincare/${qubits}`);
            setResult(data);
        } catch (err) {
            const axiosError = err as AxiosError<{ detail?: string }>;
            setError(axiosError.response?.data?.detail || 'Computation failed');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem', paddingBottom: '0.6rem', borderBottom: '1px solid var(--border)' }}>
                <div style={{ width: '2rem', height: '2rem', border: '1px solid var(--cyan)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    <Zap size={13} style={{ color: 'var(--cyan)' }} />
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                        POINCARÉ DISK — GEOMETRIC ENGINE SELECTION
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                        P1: HYPERBOLIC GEOMETRY · R(N) = tanh(N/1023)
                    </div>
                </div>
            </div>

            <div style={{ marginBottom: '0.875rem' }}>
                <label style={labelStyle}>Number of Qubits (N)</label>
                <input
                    type="number"
                    value={qubits}
                    onChange={e => setQubits(parseInt(e.target.value) || 0)}
                    min={1}
                    style={inputStyle}
                    onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--cyan)'}
                    onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                />
            </div>

            <button
                onClick={compute}
                disabled={loading}
                style={{
                    padding: '0.5rem 1.25rem',
                    background: loading ? 'var(--bg-void)' : 'var(--cyan)',
                    color: loading ? 'var(--text-dim)' : '#000',
                    border: 'none',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    letterSpacing: '0.1em',
                    cursor: loading ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                }}
            >
                {loading && <Loader2 size={11} style={{ animation: 'spin 0.8s linear infinite' }} />}
                COMPUTE REGIME
            </button>

            {result && (
                <div style={{ marginTop: '0.875rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
                    <ResultRow label="Hyperbolic Radius" value={result.hyperbolic_radius?.toFixed(6) ?? '—'} accent="var(--cyan)" />
                    <ResultRow label="Regime" value={(result.regime ?? '—').toUpperCase()} />
                    <ResultRow label="Selected Engine" value={result.selected_engine ?? '—'} accent="var(--mint)" />
                    <ResultRow label="Qubits" value={result.qubits?.toLocaleString() ?? '—'} />
                    {result.formula && (
                        <div style={{ gridColumn: '1 / -1', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.45rem 0.75rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>{result.formula}</span>
                        </div>
                    )}
                </div>
            )}
            {error && <ErrorBanner msg={error} />}
        </div>
    );
}

// ─── Ricci Flow Tool ─────────────────────────────────────────────────────────

function RicciTool() {
    const [gridSize, setGridSize] = useState(32);
    const [iterations, setIterations] = useState(100);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<{
        convergence?: boolean;
        initial_variance?: number;
        final_variance?: number;
        variance_reduction?: number;
    } | null>(null);
    const [error, setError] = useState('');

    async function compute() {
        setLoading(true);
        setError('');
        setResult(null);
        try {
            const { data } = await apiClient.post('/math/ricci/smooth', {
                grid_size: [gridSize, gridSize],
                iterations,
            });
            setResult(data);
        } catch (err) {
            const axiosError = err as AxiosError<{ detail?: string }>;
            setError(axiosError.response?.data?.detail || 'Computation failed');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem', paddingBottom: '0.6rem', borderBottom: '1px solid var(--border)' }}>
                <div style={{ width: '2rem', height: '2rem', border: '1px solid var(--mint)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    <TrendingDown size={13} style={{ color: 'var(--mint)' }} />
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                        RICCI FLOW — ENERGY LANDSCAPE SMOOTHING
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                        P2: HAMILTON&apos;S RICCI FLOW · ∂g/∂t = -2·Ric(g)
                    </div>
                </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.875rem' }}>
                <div>
                    <label style={labelStyle}>Grid Size (N×N)</label>
                    <input
                        type="number"
                        value={gridSize}
                        onChange={e => setGridSize(parseInt(e.target.value) || 32)}
                        min={8}
                        max={256}
                        style={inputStyle}
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--mint)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                </div>
                <div>
                    <label style={labelStyle}>Iterations</label>
                    <input
                        type="number"
                        value={iterations}
                        onChange={e => setIterations(parseInt(e.target.value) || 100)}
                        min={10}
                        max={1000}
                        style={inputStyle}
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--mint)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                </div>
            </div>

            <button
                onClick={compute}
                disabled={loading}
                style={{
                    padding: '0.5rem 1.25rem',
                    background: loading ? 'var(--bg-void)' : 'var(--mint)',
                    color: loading ? 'var(--text-dim)' : '#000',
                    border: 'none',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    letterSpacing: '0.1em',
                    cursor: loading ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                }}
            >
                {loading && <Loader2 size={11} style={{ animation: 'spin 0.8s linear infinite' }} />}
                SMOOTH LANDSCAPE
            </button>

            {result && (
                <div style={{ marginTop: '0.875rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                        <div style={{ ...labelStyle, marginBottom: '0.15rem' }}>Convergence</div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: result.convergence ? 'var(--mint)' : 'var(--amber)' }}>
                            {result.convergence ? <CheckCircle size={12} /> : <AlertTriangle size={12} />}
                            {result.convergence ? 'YES' : 'NO'}
                        </div>
                    </div>
                    <ResultRow label="Initial Variance" value={result.initial_variance?.toFixed(6) ?? '—'} />
                    <ResultRow label="Final Variance" value={result.final_variance?.toFixed(6) ?? '—'} />
                    <ResultRow label="Reduction" value={`${result.variance_reduction?.toFixed(2)}%`} accent="var(--cyan)" />
                    <div style={{ gridColumn: '1 / -1', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.45rem 0.75rem' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>∂g/∂t = -2·Ric(g) — HAMILTON&apos;S RICCI FLOW</span>
                    </div>
                </div>
            )}
            {error && <ErrorBanner msg={error} />}
        </div>
    );
}

// ─── Riemann Sphere Tool ─────────────────────────────────────────────────────

function RiemannTool() {
    const [epsilon, setEpsilon] = useState(0.0);
    const [theta, setTheta] = useState(0.5);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<{
        gradient?: number;
        chart?: string;
        continuity?: string;
        epsilon?: number;
    } | null>(null);
    const [error, setError] = useState('');

    async function compute() {
        setLoading(true);
        setError('');
        setResult(null);
        try {
            const { data } = await apiClient.post('/math/riemann/gradient', { epsilon, theta });
            setResult(data);
        } catch (err) {
            const axiosError = err as AxiosError<{ detail?: string }>;
            setError(axiosError.response?.data?.detail || 'Computation failed');
        } finally {
            setLoading(false);
        }
    }

    return (
        <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem', paddingBottom: '0.6rem', borderBottom: '1px solid var(--border)' }}>
                <div style={{ width: '2rem', height: '2rem', border: '1px solid var(--amber)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                    <Calculator size={13} style={{ color: 'var(--amber)' }} />
                </div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
                        RIEMANN SPHERE — STABLE VQE GRADIENTS
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                        P2: TWO-CHART ATLAS · GRADIENT AT ε = 0
                    </div>
                </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.875rem' }}>
                <div>
                    <label style={labelStyle}>Epsilon (ε)</label>
                    <input
                        type="number"
                        value={epsilon}
                        onChange={e => setEpsilon(parseFloat(e.target.value) || 0)}
                        step={0.0000001}
                        style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }}
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--amber)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                        USE 0.0 FOR NORTH POLE STABILITY TEST
                    </div>
                </div>
                <div>
                    <label style={labelStyle}>Theta (θ)</label>
                    <input
                        type="number"
                        value={theta}
                        onChange={e => setTheta(parseFloat(e.target.value) || 0.5)}
                        step={0.1}
                        style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }}
                        onFocus={e => (e.target as HTMLElement).style.borderColor = 'var(--amber)'}
                        onBlur={e => (e.target as HTMLElement).style.borderColor = 'var(--border)'}
                    />
                </div>
            </div>

            <button
                onClick={compute}
                disabled={loading}
                style={{
                    padding: '0.5rem 1.25rem',
                    background: loading ? 'var(--bg-void)' : 'var(--amber)',
                    color: loading ? 'var(--text-dim)' : '#000',
                    border: 'none',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.65rem',
                    fontWeight: 700,
                    letterSpacing: '0.1em',
                    cursor: loading ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.4rem',
                }}
            >
                {loading && <Loader2 size={11} style={{ animation: 'spin 0.8s linear infinite' }} />}
                COMPUTE GRADIENT
            </button>

            {result && (
                <div style={{ marginTop: '0.875rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
                        <ResultRow label="∂P_fail/∂ε" value={result.gradient?.toExponential(6) ?? '—'} accent="var(--text-primary)" />
                        <ResultRow label="Chart" value={result.chart ?? '—'} accent="var(--cyan)" />
                        <ResultRow label="Continuity" value={result.continuity ?? '—'} accent="var(--mint)" />
                        <ResultRow label="Epsilon" value={String(result.epsilon ?? '—')} />
                    </div>
                    <div style={{ background: 'rgba(0,240,255,0.05)', border: '1px solid rgba(0,240,255,0.2)', padding: '0.6rem 0.75rem' }}>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.7 }}>
                            <strong style={{ color: 'var(--cyan)' }}>Chart 1 (|ε| ≥ 10⁻⁷):</strong> ∂P_fail/∂ε = 16εθ·sin(4εθ)<br />
                            <strong style={{ color: 'var(--cyan)' }}>Chart 2 (|ε| &lt; 10⁻⁷):</strong> ∂P_fail/∂ε ≈ 16εθ² - (64/3)ε³θ⁴<br />
                            <strong style={{ color: 'var(--cyan)' }}>Blending:</strong> w(t) = 3t² - 2t³ (C¹ Hermite)
                        </div>
                    </div>
                </div>
            )}
            {error && <ErrorBanner msg={error} />}
        </div>
    );
}
