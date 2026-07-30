'use client';

import apiClient from '@/lib/api-client';
import { AlertCircle, Brain, CheckCircle, ChevronRight, Cpu, Leaf, Loader2, Search, Zap } from 'lucide-react';
import { useState } from 'react';

type Tab = 'nas' | 'hyperopt' | 'energy';

interface NASResult {
    status: string;
    architecture: Record<string, unknown>;
    architecture_space: string;
    search_coverage_pct: number;
    qubits_used: number;
    engine: string;
    gpu_months_equivalent: number;
    energy_displaced_mwh: number;
    co2_saved_tonnes: number;
    cost_saved_usd: number;
    computation_time_ms: number;
}

interface HyperoptResult {
    status: string;
    optimal_hyperparams: Record<string, unknown>;
    amplitude: number;
    confidence: number;
    search_space_size: number;
    qubits_used: number;
    engine: string;
    classical_gpu_hours: number;
    energy_displaced_kwh: number;
    co2_saved_kg: number;
    cost_saved_usd: number;
    computation_time_ms: number;
}

interface EnergyResult {
    status: string;
    absolute_energy_kwh: number;
    classical_energy_mwh: number;
    displacement_factor: number;
    co2_saved_tonnes: number;
    cost_saved_usd: number;
    equivalent_households_yr: number;
    equivalent_cars_off_road: number;
}

function FormLabel({ children }: { children: React.ReactNode }) {
    return (
        <label style={{
            fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
            letterSpacing: '0.1em', color: 'var(--text-dim)',
            display: 'block', marginBottom: '0.3rem',
        }}>
            {children}
        </label>
    );
}

function FormSelect({ value, onChange, options }: {
    value: string;
    onChange: (v: string) => void;
    options: string[];
}) {
    return (
        <select
            value={value}
            onChange={e => onChange(e.target.value)}
            style={{
                width: '100%', background: 'var(--bg-void)',
                border: '1px solid var(--border)', color: 'var(--text-primary)',
                fontFamily: 'var(--font-mono)', fontSize: '0.68rem',
                padding: '0.4rem 0.6rem', outline: 'none', cursor: 'pointer',
                letterSpacing: '0.04em',
            }}
        >
            {options.map(o => <option key={o} value={o} style={{ background: '#0E1322' }}>{o}</option>)}
        </select>
    );
}

function FormInput({ value, onChange, placeholder, type = 'text' }: {
    value: string; onChange: (v: string) => void; placeholder?: string; type?: string;
}) {
    return (
        <input
            type={type}
            value={value}
            onChange={e => onChange(e.target.value)}
            placeholder={placeholder}
            style={{
                width: '100%', boxSizing: 'border-box',
                background: 'var(--bg-void)', border: '1px solid var(--border)',
                color: 'var(--text-primary)', fontFamily: 'var(--font-mono)',
                fontSize: '0.68rem', padding: '0.4rem 0.6rem', outline: 'none',
                letterSpacing: '0.04em',
            }}
        />
    );
}

function StatMini({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
    return (
        <div style={{
            background: 'var(--bg-void)', border: '1px solid var(--border)',
            padding: '0.5rem 0.65rem',
        }}>
            <div className="section-label" style={{ marginBottom: '0.2rem' }}>{label}</div>
            <div style={{
                fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700,
                color: highlight ? 'var(--cyan)' : 'var(--text-primary)',
                textShadow: highlight ? 'var(--cyan-text-glow)' : 'none',
                letterSpacing: '0.04em',
            }}>
                {value}
            </div>
        </div>
    );
}

function ErrorLine({ msg }: { msg: string }) {
    return (
        <div style={{
            display: 'flex', alignItems: 'center', gap: '0.4rem',
            fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
            color: 'var(--red)', letterSpacing: '0.06em',
        }}>
            <AlertCircle size={11} /> {msg}
        </div>
    );
}

// ── NAS Panel ─────────────────────────────────────────────────────────────────
function NASPanel() {
    const [taskType, setTaskType]     = useState('nlp');
    const [paramBudget, setParamBudget] = useState('7000000000');
    const [searchSpace, setSearchSpace] = useState('full');
    const [target, setTarget]         = useState('balanced');
    const [latencyMs, setLatencyMs]   = useState('');
    const [memoryGb, setMemoryGb]     = useState('');
    const [loading, setLoading]       = useState(false);
    const [error, setError]           = useState('');
    const [result, setResult]         = useState<NASResult | null>(null);

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault();
        setError('');
        const budget = parseInt(paramBudget, 10);
        if (isNaN(budget) || budget < 1000) { setError('PARAMETER BUDGET ≥ 1,000'); return; }
        setLoading(true);
        try {
            const body: Record<string, unknown> = { task_type: taskType, param_budget: budget, search_space: searchSpace, target };
            if (latencyMs) body.latency_ms = parseFloat(latencyMs);
            if (memoryGb) body.memory_gb = parseFloat(memoryGb);
            const res = await apiClient.post<NASResult>('/ai/nas', body);
            setResult(res.data);
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setError(err?.response?.data?.detail || 'NAS REQUEST FAILED');
        } finally { setLoading(false); }
    }

    const arch = result?.architecture as Record<string, unknown> | undefined;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <div style={{
                    background: 'var(--bg-panel)', border: '1px solid var(--border)',
                    padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem',
                }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                        <Search size={13} style={{ color: 'var(--cyan)' }} />
                        <div>
                            <div className="section-label">NEURAL ARCHITECTURE SEARCH</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.15rem', letterSpacing: '0.04em' }}>
                                O(1) amplitude searches 10¹⁸ architectures in &lt;50ms. Classical NAS: 6 months on 1,000 GPUs.
                            </div>
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }} className="lg-two-col">
                        <div><FormLabel>TASK TYPE</FormLabel><FormSelect value={taskType} onChange={setTaskType} options={['nlp','vision','multimodal','rl','tabular']} /></div>
                        <div><FormLabel>SEARCH SPACE</FormLabel><FormSelect value={searchSpace} onChange={setSearchSpace} options={['full','transformer','cnn','hybrid']} /></div>
                        <div><FormLabel>PARAMETER BUDGET</FormLabel><FormInput value={paramBudget} onChange={setParamBudget} placeholder="7000000000 (7B)" type="number" /></div>
                        <div><FormLabel>OPTIMISE FOR</FormLabel><FormSelect value={target} onChange={setTarget} options={['accuracy','efficiency','balanced']} /></div>
                        <div><FormLabel>MAX LATENCY (ms) — OPTIONAL</FormLabel><FormInput value={latencyMs} onChange={setLatencyMs} placeholder="10" type="number" /></div>
                        <div><FormLabel>MEMORY BUDGET (GB) — OPTIONAL</FormLabel><FormInput value={memoryGb} onChange={setMemoryGb} placeholder="24" type="number" /></div>
                    </div>

                    {error && <ErrorLine msg={error} />}

                    <button type="submit" disabled={loading} className="btn-execute" style={{ opacity: loading ? 0.7 : 1 }}>
                        {loading ? <><Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} /> SEARCHING 10¹⁸ ARCHITECTURES…</>
                                 : <><Brain size={13} /> RUN NEURAL ARCHITECTURE SEARCH</>}
                    </button>
                </div>
            </form>

            {result && arch && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--mint)', padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, color: 'var(--mint)', letterSpacing: '0.06em' }}>
                            OPTIMAL ARCHITECTURE FOUND
                        </span>
                        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            {result.computation_time_ms.toFixed(1)}ms
                        </span>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.4rem' }}>
                        <StatMini label="LAYERS" value={String(arch.n_layers)} highlight />
                        <StatMini label="HIDDEN DIM" value={String(arch.hidden_dim)} />
                        <StatMini label="ATTN HEADS" value={String(arch.n_heads)} />
                        <StatMini label="EST. PARAMS" value={`${((arch.estimated_params as number) / 1e9).toFixed(2)}B`} />
                        <StatMini label="FFN MULT" value={String(arch.ffn_multiplier)} />
                        <StatMini label="ATTN TYPE" value={String(arch.attention_type).toUpperCase()} />
                        <StatMini label="EST. ACCURACY" value={`${((arch.estimated_accuracy as number) * 100).toFixed(1)}%`} highlight />
                        <StatMini label="ENGINE" value={String(result.engine).toUpperCase()} />
                    </div>

                    {typeof arch.pareto_candidates_evaluated === 'number' && (
                        <div style={{ background: 'var(--cyan-dim)', border: '1px solid rgba(0,240,255,0.3)', padding: '0.55rem 0.75rem' }}>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--cyan)', marginBottom: '0.2rem', letterSpacing: '0.06em' }}>
                                PARETO-OPTIMAL NAS
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-secondary)', letterSpacing: '0.04em' }}>
                                {arch.pareto_candidates_evaluated as number} candidates → {arch.pareto_front_size as number} Pareto front → BEST SELECTED
                            </div>
                        </div>
                    )}

                    <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.65rem' }}>
                        <div className="section-label" style={{ marginBottom: '0.5rem' }}>ENERGY DISPLACEMENT vs CLASSICAL NAS</div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.4rem' }}>
                            <StatMini label="GPU-MONTHS EQUIV" value={`${result.gpu_months_equivalent.toFixed(1)}mo`} highlight />
                            <StatMini label="ENERGY DISPLACED" value={`${result.energy_displaced_mwh.toFixed(0)} MWh`} />
                            <StatMini label="CO₂ SAVED" value={`${result.co2_saved_tonnes.toFixed(1)} t`} />
                            <StatMini label="COST SAVED" value={`$${result.cost_saved_usd.toLocaleString()}`} highlight />
                        </div>
                    </div>

                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', textAlign: 'center', letterSpacing: '0.06em' }}>
                        SPACE: {result.architecture_space.toUpperCase()} · COVERAGE: {result.search_coverage_pct}% · {result.qubits_used} QUBITS
                    </div>
                </div>
            )}
        </div>
    );
}

// ── Hyperopt Panel ─────────────────────────────────────────────────────────────
interface HyperparmRow { name: string; choices: string; }

function HyperoptPanel() {
    const [modelType, setModelType] = useState('transformer');
    const [task, setTask]           = useState('classification');
    const [target, setTarget]       = useState('balanced');
    const [rows, setRows] = useState<HyperparmRow[]>([
        { name: 'learning_rate', choices: '0.0001,0.001,0.01,0.1' },
        { name: 'batch_size',    choices: '16,32,64,128'          },
        { name: 'dropout',       choices: '0.0,0.1,0.2,0.3,0.5'  },
    ]);
    const [loading, setLoading] = useState(false);
    const [error, setError]     = useState('');
    const [result, setResult]   = useState<HyperoptResult | null>(null);

    function updateRow(i: number, field: keyof HyperparmRow, v: string) {
        setRows(rows.map((r, idx) => idx === i ? { ...r, [field]: v } : r));
    }

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault();
        setError('');
        const hyperparams = rows.filter(r => r.name.trim()).map(r => ({
            name: r.name.trim(),
            choices: r.choices.split(',').map(v => { const n = parseFloat(v.trim()); return isNaN(n) ? v.trim() : n; }),
        }));
        if (hyperparams.length === 0) { setError('ADD AT LEAST ONE HYPERPARAMETER'); return; }
        const invalid = hyperparams.find(h => h.choices.length < 2);
        if (invalid) { setError(`"${invalid.name}" NEEDS ≥ 2 CHOICES (COMMA-SEPARATED)`); return; }
        setLoading(true);
        try {
            const res = await apiClient.post<HyperoptResult>('/ai/hyperopt', { hyperparams, model_type: modelType, task, target });
            setResult(res.data);
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setError(err?.response?.data?.detail || 'HYPEROPT FAILED');
        } finally { setLoading(false); }
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                        <Zap size={13} style={{ color: 'var(--cyan)' }} />
                        <div>
                            <div className="section-label">GLOBAL HYPERPARAMETER OPTIMIZATION</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.15rem', letterSpacing: '0.04em' }}>
                                O(1) amplitude finds global optimum. Classical: weeks on 100 GPUs.
                            </div>
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.5rem' }}>
                        <div><FormLabel>MODEL TYPE</FormLabel><FormSelect value={modelType} onChange={setModelType} options={['transformer','cnn','rnn','mlp','hybrid','custom']} /></div>
                        <div><FormLabel>TASK</FormLabel><FormSelect value={task} onChange={setTask} options={['classification','regression','generation','rl','multimodal']} /></div>
                        <div><FormLabel>TARGET</FormLabel><FormSelect value={target} onChange={setTarget} options={['accuracy','latency','memory','energy','balanced']} /></div>
                    </div>

                    <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.4rem' }}>
                            <span className="section-label">HYPERPARAMETERS</span>
                            <button type="button" onClick={() => setRows([...rows, { name: '', choices: '' }])}
                                style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', fontWeight: 700, color: 'var(--cyan)', background: 'none', border: 'none', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                + ADD ROW
                            </button>
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                            {rows.map((row, i) => (
                                <div key={i} style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                                    <input type="text" value={row.name} onChange={e => updateRow(i, 'name', e.target.value)} placeholder="name"
                                        style={{ flex: 1, background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', padding: '0.35rem 0.5rem', outline: 'none' }} />
                                    <input type="text" value={row.choices} onChange={e => updateRow(i, 'choices', e.target.value)} placeholder="0.01,0.1,1.0"
                                        style={{ flex: 2, background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', padding: '0.35rem 0.5rem', outline: 'none' }} />
                                    <button type="button" onClick={() => { if (rows.length > 1) setRows(rows.filter((_, idx) => idx !== i)); }}
                                        style={{ background: 'none', border: 'none', color: 'var(--red)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>✕</button>
                                </div>
                            ))}
                        </div>
                    </div>

                    {error && <ErrorLine msg={error} />}
                    <button type="submit" disabled={loading} className="btn-execute" style={{ opacity: loading ? 0.7 : 1 }}>
                        {loading ? <><Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} /> SEARCHING GLOBAL OPTIMUM…</>
                                 : <><Zap size={13} /> FIND OPTIMAL HYPERPARAMS</>}
                    </button>
                </div>
            </form>

            {result && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--mint)', padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, color: 'var(--mint)', letterSpacing: '0.06em' }}>
                            GLOBAL OPTIMUM FOUND
                        </span>
                        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            {result.computation_time_ms.toFixed(1)}ms
                        </span>
                    </div>

                    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.75rem' }}>
                        <div className="section-label" style={{ marginBottom: '0.4rem' }}>OPTIMAL HYPERPARAMETERS</div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.35rem' }}>
                            {Object.entries(result.optimal_hyperparams).map(([key, val]) => (
                                <div key={key} style={{ display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                                    <ChevronRight size={10} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{key}:</span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>{String(val)}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.4rem' }}>
                        <StatMini label="AMPLITUDE"   value={result.amplitude.toFixed(4)} highlight />
                        <StatMini label="CONFIDENCE"  value={`${(result.confidence * 100).toFixed(1)}%`} />
                        <StatMini label="SEARCH SPACE" value={result.search_space_size.toExponential(1)} />
                        <StatMini label="GPU HRS EQUIV" value={`${result.classical_gpu_hours.toFixed(0)}h`} highlight />
                        <StatMini label="ENERGY SAVED" value={`${result.energy_displaced_kwh.toFixed(0)} kWh`} />
                        <StatMini label="CO₂ SAVED"   value={`${result.co2_saved_kg.toFixed(0)} kg`} />
                        <StatMini label="COST SAVED"  value={`$${result.cost_saved_usd.toLocaleString()}`} />
                        <StatMini label="ENGINE"      value={result.engine.toUpperCase()} />
                    </div>
                </div>
            )}
        </div>
    );
}

// ── Energy Panel ─────────────────────────────────────────────────────────────
function EnergyPanel() {
    const [taskType, setTaskType] = useState('full_training');
    const [nParams, setNParams]   = useState('1800000000000');
    const [gpuHours, setGpuHours] = useState('2160');
    const [nGpus, setNGpus]       = useState('25000');
    const [loading, setLoading]   = useState(false);
    const [error, setError]       = useState('');
    const [result, setResult]     = useState<EnergyResult | null>(null);

    async function handleSubmit(e: React.FormEvent) {
        e.preventDefault();
        setError('');
        setLoading(true);
        try {
            const res = await apiClient.post<EnergyResult>('/ai/energy_report', {
                task_type: taskType,
                n_parameters: parseInt(nParams, 10),
                gpu_hours: parseFloat(gpuHours),
                n_gpus: parseInt(nGpus, 10),
            });
            setResult(res.data);
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setError(err?.response?.data?.detail || 'ENERGY REPORT FAILED');
        } finally { setLoading(false); }
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                        <Leaf size={13} style={{ color: 'var(--mint)' }} />
                        <div>
                            <div className="section-label">ENERGY DISPLACEMENT CALCULATOR</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.15rem', letterSpacing: '0.04em' }}>
                                GPT-4 training: 15,120,000 kWh. A.B.S.O.L.U.T.E.: 0.0000264 kWh. See the difference.
                            </div>
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }} className="lg-two-col">
                        <div><FormLabel>TASK TYPE</FormLabel><FormSelect value={taskType} onChange={setTaskType} options={['hyperopt','nas','weight_opt','full_training','prune']} /></div>
                        <div><FormLabel>PARAMETERS</FormLabel><FormInput value={nParams} onChange={setNParams} placeholder="1800000000000 (GPT-4)" type="number" /></div>
                        <div><FormLabel>GPU HOURS</FormLabel><FormInput value={gpuHours} onChange={setGpuHours} placeholder="2160 (90 days)" type="number" /></div>
                        <div><FormLabel>NUMBER OF GPUs</FormLabel><FormInput value={nGpus} onChange={setNGpus} placeholder="25000 (GPT-4)" type="number" /></div>
                    </div>

                    {error && <ErrorLine msg={error} />}
                    <button type="submit" disabled={loading} className="btn-execute" style={{ opacity: loading ? 0.7 : 1 }}>
                        {loading ? <><Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} /> COMPUTING…</>
                                 : <><Leaf size={13} /> CALCULATE ENERGY DISPLACEMENT</>}
                    </button>
                </div>
            </form>

            {result && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--mint)', padding: '0.875rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, color: 'var(--mint)', letterSpacing: '0.06em' }}>
                            ENERGY REPORT
                        </span>
                    </div>

                    <div style={{ background: 'var(--mint-dim)', border: '1px solid var(--mint)', padding: '0.75rem', textAlign: 'center' }}>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '2rem', fontWeight: 700, color: 'var(--mint)', textShadow: 'var(--mint-glow)', lineHeight: 1 }}>
                            {result.displacement_factor.toLocaleString()}×
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.3rem', letterSpacing: '0.08em' }}>
                            LESS ENERGY THAN CLASSICAL GPU TRAINING
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.4rem' }}>
                        <StatMini label="A.B.S.O.L.U.T.E. ENERGY" value={`${result.absolute_energy_kwh.toFixed(6)} kWh`} highlight />
                        <StatMini label="CLASSICAL ENERGY" value={`${result.classical_energy_mwh.toFixed(0)} MWh`} />
                        <StatMini label="CO₂ SAVED" value={`${result.co2_saved_tonnes.toFixed(1)} t`} />
                        <StatMini label="COST SAVED" value={`$${result.cost_saved_usd.toLocaleString()}`} highlight />
                        <StatMini label="HOUSEHOLDS POWERED" value={`${result.equivalent_households_yr.toFixed(1)} yrs`} />
                        <StatMini label="CARS OFF ROAD" value={result.equivalent_cars_off_road.toFixed(1)} />
                    </div>
                </div>
            )}
        </div>
    );
}

// ── Main Page ─────────────────────────────────────────────────────────────────
const TABS: { id: Tab; label: string; Icon: typeof Brain; tag: string }[] = [
    { id: 'nas',      label: 'NEURAL ARCH SEARCH',  Icon: Brain, tag: 'NAS'    },
    { id: 'hyperopt', label: 'HYPEROPT',             Icon: Zap,   tag: 'GLOBAL' },
    { id: 'energy',   label: 'ENERGY DISPLACEMENT',  Icon: Leaf,  tag: 'CO₂'   },
];

export default function AIStudioPage() {
    const [tab, setTab] = useState<Tab>('nas');

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

            {/* ── Header ── */}
            <div style={{
                background: 'var(--bg-panel)', border: '1px solid var(--border)',
                borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem',
                display: 'flex', alignItems: 'center', gap: '0.875rem',
            }}>
                <div style={{ width: '2rem', height: '2rem', border: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--cyan)', flexShrink: 0 }}>
                    <Brain size={14} />
                </div>
                <div style={{ flex: 1 }}>
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>
                        AI STUDIO
                    </h1>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                        NAS · HYPEROPT · ENERGY — O(1) REPLACES O(N × EPOCHS)
                    </p>
                </div>
            </div>

            {/* ── Engine Callout ── */}
            <div style={{
                background: 'var(--cyan-dim)', border: '1px solid rgba(0,240,255,0.3)',
                padding: '0.65rem 1rem', display: 'flex', alignItems: 'center', gap: '0.75rem',
            }}>
                <Cpu size={16} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--cyan)', letterSpacing: '0.06em' }}>
                        ALL CURRENT LLMs FIT IN RUST NATIVE ENGINE (&lt;105 QUBITS)
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-secondary)', letterSpacing: '0.04em', marginTop: '0.15rem' }}>
                        BERT 27q · GPT-2 31q · LLaMA-7B 33q · GPT-4 41q · NAS SPACE 60q — ALL O(1), ALL &lt;50ms
                    </div>
                </div>
            </div>

            {/* ── Tabs ── */}
            <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
                {TABS.map(t => {
                    const active = tab === t.id;
                    const Icon = t.Icon;
                    return (
                        <button
                            key={t.id}
                            onClick={() => setTab(t.id)}
                            style={{
                                display: 'flex', alignItems: 'center', gap: '0.35rem',
                                padding: '0.55rem 0.875rem',
                                background: active ? 'var(--bg-active)' : 'transparent',
                                border: 'none',
                                borderBottom: active ? '2px solid var(--cyan)' : '2px solid transparent',
                                color: active ? 'var(--cyan)' : 'var(--text-dim)',
                                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600,
                                letterSpacing: '0.1em', cursor: 'pointer', whiteSpace: 'nowrap',
                                textShadow: active ? '0 0 8px rgba(0,240,255,0.5)' : 'none',
                                marginBottom: '-1px', transition: 'all 0.12s',
                            }}
                            onMouseEnter={e => { if (!active) { (e.currentTarget as HTMLElement).style.color = 'var(--text-secondary)'; }}}
                            onMouseLeave={e => { if (!active) { (e.currentTarget as HTMLElement).style.color = 'var(--text-dim)'; }}}
                        >
                            <Icon size={11} />
                            {t.label}
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.48rem', color: active ? 'var(--cyan)' : 'var(--border)', marginLeft: '0.2rem' }}>
                                {t.tag}
                            </span>
                        </button>
                    );
                })}
            </div>

            {/* ── Tab content ── */}
            <div>
                {tab === 'nas'      && <NASPanel />}
                {tab === 'hyperopt' && <HyperoptPanel />}
                {tab === 'energy'   && <EnergyPanel />}
            </div>
        </div>
    );
}
