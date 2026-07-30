'use client';

import apiClient from '@/lib/api-client';
import { useEffect, useState } from 'react';
import {
    CheckCircle,
    ChevronDown,
    ChevronRight,
    Cpu,
    Loader2,
    RefreshCw,
    Shield,
    ShieldAlert,
    ShieldCheck,
    Wrench,
    XCircle,
    Zap,
} from 'lucide-react';

// ── Pure helpers (exported for Jest) ─────────────────────────────────────────

export function zakartovanistColor(level: number): string {
    if (level <= 0)  return 'var(--text-dim)';
    if (level === 1) return 'var(--red)';
    if (level === 2) return 'var(--red)';
    if (level === 3) return 'var(--amber)';
    if (level === 4) return 'var(--amber)';
    if (level === 5) return 'var(--mint)';
    if (level === 6) return 'var(--mint)';
    if (level === 7) return 'var(--cyan)';
    if (level === 8) return 'var(--cyan)';
    return 'var(--text-dim)';
}

export function zakartovanistLabel(level: number): string {
    const map: Record<number, string> = {
        1: 'IMPERIL',
        2: 'CRITICAL',
        3: 'VIGILANT',
        4: 'GUARDED',
        5: 'FIRMA',
        6: 'FORTIS',
        7: 'ALTA',
        8: 'MAXIMA',
    };
    return map[level] ?? 'UNKNOWN';
}

export function isCertified(level: number): boolean {
    return level >= 5;
}

export function formatProofHash(hash: string): string {
    if (!hash || hash.length <= 16) return hash;
    return `${hash.slice(0, 16)}…`;
}

export function healStatusLabel(
    healApproved: boolean,
    healingSkipped: boolean,
    healingNeeded: boolean
): string {
    if (!healingNeeded)    return 'NO VIOLATIONS';
    if (healingSkipped)    return 'SKIPPED (adapters unavailable)';
    if (healApproved)      return 'PATCHES APPROVED';
    return 'PATCHES REJECTED';
}

export function levelDescription(level: number): string {
    const map: Record<number, string> = {
        1: 'IMPERIL — zero_state_integrity_loss (most critical)',
        2: 'CRITICAL — null_pointer / memory_boundary',
        3: 'VIGILANT — logic_invariant / predicate / integer_overflow',
        4: 'GUARDED — infinite_loop / race_condition',
        5: 'FIRMA — CONSTITUTIONAL + harmonic ∈ [0.0, 0.5)',
        6: 'FORTIS — CONSTITUTIONAL + harmonic ∈ [0.5, 0.7)',
        7: 'ALTA — CONSTITUTIONAL + harmonic ∈ [0.7, 0.9)',
        8: 'MAXIMA — CONSTITUTIONAL + harmonic ≥ 0.9',
    };
    return map[level] ?? `Level ${level}`;
}

export function harmonicBar(score: number): number {
    return Math.max(0, Math.min(100, Math.round(score * 100)));
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface CertifyResult {
    zakartovanist_level: number;
    level_name: string;
    verdict: string;
    harmonic_score: number;
    is_certified: boolean;
    certainty: number;
    precognition_depth: number;
    oracle_scenarios_count: number;
    proof_chain_root: string;
    deterministic: boolean;
    code_length: number;
    elapsed_ms: number;
    engine: string;
}

interface PatchItem {
    type: string;
    pattern?: string;
    description?: string;
    action?: string;
    severity?: number;
}

interface HealResult extends CertifyResult {
    healing_needed: boolean;
    violations_found: number;
    patches_generated: number;
    patches_approved: number;
    patches_rejected: number;
    heal_approved: boolean;
    patch_plan: PatchItem[];
    heal_report_root: string;
    healing_skipped: boolean;
}

interface Capabilities {
    available: boolean;
    engine?: string;
    zakartovanist_levels?: Record<string, string>;
    proof_chain?: string;
    has_self_heal?: boolean;
    levels?: Record<string, string>;
    components?: string[];
    complexity?: string;
}

type Tab = 'certify' | 'heal' | 'capabilities';

// ── Shared styles ─────────────────────────────────────────────────────────────

const mono: React.CSSProperties = { fontFamily: 'var(--font-mono)' };

const panel: React.CSSProperties = {
    background: 'var(--bg-elevated)',
    border: '1px solid var(--border)',
    padding: '1rem',
};

const DEFAULT_CODE = `def process_data(records):
    result = records[0]
    while True:
        result = result + records[1]
    return result`;

// ── CertBadge ─────────────────────────────────────────────────────────────────

function CertBadge({ level, certified }: { level: number; certified: boolean }) {
    const color = zakartovanistColor(level);
    const label = zakartovanistLabel(level);
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <div style={{
                ...mono, fontSize: '2rem', fontWeight: 800,
                color, textShadow: `0 0 12px ${color}40`,
                lineHeight: 1,
            }}>
                {level}
            </div>
            <div>
                <div style={{ ...mono, fontSize: '1rem', fontWeight: 700, color, letterSpacing: '0.06em' }}>
                    {label}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', marginTop: '0.1rem' }}>
                    {certified
                        ? <><ShieldCheck size={11} style={{ color: 'var(--mint)' }} /><span style={{ ...mono, fontSize: '0.58rem', color: 'var(--mint)', letterSpacing: '0.1em' }}>CERTIFIED</span></>
                        : <><ShieldAlert size={11} style={{ color: 'var(--red)' }} /><span style={{ ...mono, fontSize: '0.58rem', color: 'var(--red)', letterSpacing: '0.1em' }}>VIOLATION</span></>
                    }
                </div>
            </div>
        </div>
    );
}

// ── MetricRow ─────────────────────────────────────────────────────────────────

function MetricRow({ label, value, dim = false }: { label: string; value: string | number; dim?: boolean }) {
    return (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.2rem 0', borderBottom: '1px solid var(--border)' }}>
            <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>{label}</span>
            <span style={{ ...mono, fontSize: '0.68rem', color: dim ? 'var(--text-dim)' : 'var(--text-primary)', fontWeight: 600 }}>{value}</span>
        </div>
    );
}

// ── CertResult ────────────────────────────────────────────────────────────────

function CertResult({ result }: { result: CertifyResult }) {
    const pct = harmonicBar(result.harmonic_score);
    const barColor = zakartovanistColor(result.zakartovanist_level);
    return (
        <div style={{ ...panel, borderLeft: `3px solid ${zakartovanistColor(result.zakartovanist_level)}`, display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <CertBadge level={result.zakartovanist_level} certified={result.is_certified} />

            {/* Harmonic bar */}
            <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                    <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>HARMONIC SCORE</span>
                    <span style={{ ...mono, fontSize: '0.68rem', color: barColor, fontWeight: 700 }}>{result.harmonic_score.toFixed(4)}</span>
                </div>
                <div style={{ height: 4, background: 'var(--border)', borderRadius: 2 }}>
                    <div style={{ height: '100%', width: `${pct}%`, background: barColor, borderRadius: 2, transition: 'width 0.4s' }} />
                </div>
            </div>

            {/* Verdict description */}
            <div style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.04em', padding: '0.3rem 0.5rem', background: 'rgba(0,0,0,0.3)', borderLeft: `2px solid ${barColor}` }}>
                {levelDescription(result.zakartovanist_level)}
            </div>

            {/* Metrics */}
            <div>
                <MetricRow label="VERDICT" value={result.verdict} />
                <MetricRow label="PRECOGNITION DEPTH" value={result.precognition_depth} />
                <MetricRow label="ORACLE SCENARIOS" value={result.oracle_scenarios_count} />
                <MetricRow label="CERTAINTY" value={`${(result.certainty * 100).toFixed(1)}%`} />
                <MetricRow label="CODE LENGTH" value={`${result.code_length} chars`} />
                <MetricRow label="ELAPSED" value={`${result.elapsed_ms} ms`} />
                <MetricRow label="ENGINE" value={result.engine} dim />
                <MetricRow label="DETERMINISTIC" value={result.deterministic ? 'YES' : 'NO'} />
            </div>

            {/* Proof chain */}
            <div>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>PROOF CHAIN ROOT</div>
                <div style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-dim)', wordBreak: 'break-all', padding: '0.35rem 0.5rem', background: 'rgba(0,0,0,0.4)', border: '1px solid var(--border)' }}>
                    {result.proof_chain_root}
                </div>
            </div>
        </div>
    );
}

// ── PatchCard ─────────────────────────────────────────────────────────────────

function PatchCard({ patch, idx }: { patch: PatchItem; idx: number }) {
    const [open, setOpen] = useState(false);
    return (
        <div style={{ border: '1px solid var(--border)', background: 'rgba(0,0,0,0.2)' }}>
            <button
                onClick={() => setOpen(o => !o)}
                style={{ ...mono, fontSize: '0.65rem', padding: '0.4rem 0.7rem', width: '100%', textAlign: 'left', background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--text-primary)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}
            >
                <span>
                    <span style={{ color: 'var(--amber)', marginRight: '0.4rem' }}>#{idx + 1}</span>
                    <span style={{ textTransform: 'uppercase' }}>{patch.type}</span>
                    {patch.pattern && <span style={{ color: 'var(--text-dim)', marginLeft: '0.4rem' }}>· {patch.pattern}</span>}
                </span>
                {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            </button>
            {open && (
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.3rem 0.7rem 0.5rem', borderTop: '1px solid var(--border)', lineHeight: 1.6 }}>
                    {patch.description && <div><span style={{ color: 'var(--text-primary)' }}>DESC: </span>{patch.description}</div>}
                    {patch.action      && <div><span style={{ color: 'var(--text-primary)' }}>ACTION: </span>{patch.action}</div>}
                    {patch.severity !== undefined && <div><span style={{ color: 'var(--text-primary)' }}>SEVERITY: </span>{patch.severity.toFixed(2)}</div>}
                </div>
            )}
        </div>
    );
}

// ── HealResultPanel ───────────────────────────────────────────────────────────

function HealResultPanel({ result }: { result: HealResult }) {
    const healLabel = healStatusLabel(result.heal_approved, result.healing_skipped, result.healing_needed);
    const healColor = result.heal_approved ? 'var(--mint)' : result.healing_needed ? 'var(--amber)' : 'var(--cyan)';
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {/* Certificate part */}
            <CertResult result={result} />

            {/* Heal summary */}
            <div style={{ ...panel, borderLeft: `3px solid ${healColor}` }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.6rem' }}>
                    <Wrench size={13} style={{ color: healColor }} />
                    <span style={{ ...mono, fontSize: '0.75rem', fontWeight: 700, color: healColor, letterSpacing: '0.06em' }}>HEAL STATUS: {healLabel}</span>
                </div>
                <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', marginBottom: '0.6rem' }}>
                    {([
                        ['VIOLATIONS', result.violations_found],
                        ['GENERATED', result.patches_generated],
                        ['APPROVED', result.patches_approved],
                        ['REJECTED', result.patches_rejected],
                    ] as [string, number][]).map(([lbl, val]) => (
                        <div key={lbl}>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>{lbl}</div>
                            <div style={{ ...mono, fontSize: '0.9rem', fontWeight: 700, color: healColor }}>{val}</div>
                        </div>
                    ))}
                </div>
                <MetricRow label="HEALING NEEDED" value={result.healing_needed ? 'YES' : 'NO'} />
                <MetricRow label="HEALING SKIPPED" value={result.healing_skipped ? 'YES (adapters unavailable)' : 'NO'} />
                <div style={{ marginTop: '0.5rem' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>HEAL REPORT ROOT</div>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', wordBreak: 'break-all', padding: '0.3rem 0.5rem', background: 'rgba(0,0,0,0.4)', border: '1px solid var(--border)' }}>
                        {result.heal_report_root}
                    </div>
                </div>
            </div>

            {/* Patch plan */}
            {result.patch_plan.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.35rem' }}>
                        PATCH PLAN ({result.patch_plan.length} patches)
                    </div>
                    {result.patch_plan.map((p, i) => <PatchCard key={i} patch={p} idx={i} />)}
                </div>
            )}
        </div>
    );
}

// ── CodeInput ─────────────────────────────────────────────────────────────────

function CodeInput({
    value, onChange, placeholder, rows = 10,
}: {
    value: string;
    onChange: (v: string) => void;
    placeholder?: string;
    rows?: number;
}) {
    return (
        <textarea
            value={value}
            onChange={e => onChange(e.target.value)}
            placeholder={placeholder}
            rows={rows}
            style={{
                ...mono, fontSize: '0.68rem', width: '100%', resize: 'vertical',
                padding: '0.6rem 0.75rem',
                background: 'var(--bg-elevated)', border: '1px solid var(--border)',
                color: 'var(--text-primary)', outline: 'none',
                lineHeight: 1.6, tabSize: 4, boxSizing: 'border-box',
            }}
            spellCheck={false}
        />
    );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function HolomishaPage() {
    const [tab, setTab] = useState<Tab>('certify');

    // Certify tab
    const [certCode, setCertCode] = useState(DEFAULT_CODE);
    const [certSeed, setCertSeed] = useState('16045690984833335742');
    const [certLoading, setCertLoading] = useState(false);
    const [certResult, setCertResult] = useState<CertifyResult | null>(null);
    const [certError, setCertError] = useState('');

    // Heal tab
    const [healCode, setHealCode] = useState(DEFAULT_CODE);
    const [healSeed, setHealSeed] = useState('16045690984833335742');
    const [healLoading, setHealLoading] = useState(false);
    const [healResult, setHealResult] = useState<HealResult | null>(null);
    const [healError, setHealError] = useState('');

    // Capabilities tab
    const [caps, setCaps] = useState<Capabilities | null>(null);
    const [capsLoading, setCapsLoading] = useState(false);

    useEffect(() => {
        if (tab === 'capabilities' && !caps) {
            setCapsLoading(true);
            apiClient.get('/holomisha/certify/capabilities')
                .then(r => setCaps(r.data))
                .catch(() => setCaps({ available: false }))
                .finally(() => setCapsLoading(false));
        }
    }, [tab, caps]);

    async function runCertify() {
        setCertError('');
        setCertResult(null);
        setCertLoading(true);
        try {
            const res = await apiClient.post('/holomisha/certify', {
                code_text: certCode,
                seed: Number(certSeed) || 16045690984833335742,
            });
            setCertResult(res.data);
        } catch (e: any) {
            setCertError(e?.response?.data?.detail || 'Certification failed');
        } finally {
            setCertLoading(false);
        }
    }

    async function runHeal() {
        setHealError('');
        setHealResult(null);
        setHealLoading(true);
        try {
            const res = await apiClient.post('/holomisha/certify/heal', {
                code_text: healCode,
                seed: Number(healSeed) || 16045690984833335742,
            });
            setHealResult(res.data);
        } catch (e: any) {
            setHealError(e?.response?.data?.detail || 'Heal failed');
        } finally {
            setHealLoading(false);
        }
    }

    const tabs: { id: Tab; label: string; tag: string }[] = [
        { id: 'certify',      label: 'CERTIFY',       tag: 'ISTINI' },
        { id: 'heal',         label: 'CERTIFY + HEAL', tag: 'PATCH'  },
        { id: 'capabilities', label: 'CAPABILITIES',   tag: 'INFO'   },
    ];

    const tabBtn = (id: Tab): React.CSSProperties => ({
        ...mono, fontSize: '0.68rem', padding: '0.35rem 0.85rem',
        border: '1px solid', cursor: 'pointer', letterSpacing: '0.08em',
        background: tab === id ? 'rgba(0,212,255,0.1)' : 'transparent',
        borderColor: tab === id ? 'var(--cyan)' : 'var(--border)',
        color: tab === id ? 'var(--cyan)' : 'var(--text-dim)',
        transition: 'all 0.15s',
    });

    const inputStyle: React.CSSProperties = {
        ...mono, fontSize: '0.7rem', padding: '0.35rem 0.6rem',
        background: 'var(--bg-elevated)', border: '1px solid var(--border)',
        color: 'var(--text-primary)', outline: 'none',
    };

    const btnStyle = (loading: boolean): React.CSSProperties => ({
        ...mono, fontSize: '0.68rem', padding: '0.4rem 1.2rem',
        background: loading ? 'rgba(0,212,255,0.05)' : 'rgba(0,212,255,0.1)',
        border: '1px solid var(--cyan)', color: 'var(--cyan)',
        cursor: loading ? 'not-allowed' : 'pointer',
        letterSpacing: '0.1em', display: 'flex', alignItems: 'center', gap: '0.4rem',
        transition: 'all 0.15s',
    });

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>

            {/* Header */}
            <div style={{ ...panel, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Shield size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ ...mono, fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>holomisha ІСТИНІ CERTIFICATION</span>
                </div>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    ZAKARTOVANIST 8-LEVEL · PRECOGNITION φ-FRACTAL · SACRED GEOMETRY φ+π+e · SHA-256 PROOF CHAIN
                </div>
                <div style={{ display: 'flex', gap: '1.5rem', marginTop: '0.75rem', flexWrap: 'wrap' }}>
                    {([
                        ['CERTIFY', 'POST /holomisha/certify'],
                        ['SELF-HEAL', 'POST /holomisha/certify/heal'],
                        ['LEVELS', '1–8 (IMPERIL → MAXIMA)'],
                        ['PROOF', 'SHA-256(precog|oracle|seal|harmonic)'],
                    ] as [string, string][]).map(([lbl, val]) => (
                        <div key={lbl}>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em' }}>{lbl}</div>
                            <div style={{ ...mono, fontSize: '0.68rem', fontWeight: 600, color: 'var(--cyan)' }}>{val}</div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Tabs */}
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                {tabs.map(t => (
                    <button key={t.id} onClick={() => setTab(t.id)} style={tabBtn(t.id)}>
                        {t.label} <span style={{ fontSize: '0.5rem', opacity: 0.6, marginLeft: '0.3rem' }}>{t.tag}</span>
                    </button>
                ))}
            </div>

            {/* ── CERTIFY ── */}
            {tab === 'certify' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ ...panel }}>
                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.4rem' }}>SOURCE CODE</div>
                        <CodeInput value={certCode} onChange={setCertCode} placeholder="Paste any source code here..." />
                        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', marginTop: '0.6rem', flexWrap: 'wrap' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', whiteSpace: 'nowrap' }}>SEED</span>
                                <input
                                    value={certSeed}
                                    onChange={e => setCertSeed(e.target.value)}
                                    style={{ ...inputStyle, width: 180 }}
                                />
                            </div>
                            <button onClick={runCertify} disabled={certLoading} style={btnStyle(certLoading)}>
                                {certLoading
                                    ? <><Loader2 size={12} style={{ animation: 'spin 0.8s linear infinite' }} /> CERTIFYING…</>
                                    : <><ShieldCheck size={12} /> CERTIFY</>
                                }
                            </button>
                            {certResult && (
                                <button onClick={() => setCertResult(null)} style={{ ...mono, fontSize: '0.6rem', padding: '0.35rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer' }}>
                                    CLEAR
                                </button>
                            )}
                        </div>
                    </div>

                    {certError && (
                        <div style={{ ...panel, borderLeft: '3px solid var(--red)', ...mono, fontSize: '0.68rem', color: 'var(--red)' }}>
                            <XCircle size={12} style={{ display: 'inline', marginRight: '0.4rem' }} />{certError}
                        </div>
                    )}

                    {certResult && <CertResult result={certResult} />}

                    {/* Level reference table */}
                    {!certResult && (
                        <div style={{ ...panel }}>
                            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>ZAKARTOVANIST LEVEL REFERENCE</div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: 0 }}>
                                {[1,2,3,4,5,6,7,8].map(lvl => (
                                    <div key={lvl} style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', padding: '0.2rem 0', borderBottom: '1px solid var(--border)' }}>
                                        <span style={{ ...mono, fontSize: '0.75rem', fontWeight: 800, color: zakartovanistColor(lvl), width: 16, textAlign: 'center' }}>{lvl}</span>
                                        <span style={{ ...mono, fontSize: '0.65rem', fontWeight: 700, color: zakartovanistColor(lvl), width: 72 }}>{zakartovanistLabel(lvl)}</span>
                                        <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)' }}>{levelDescription(lvl)}</span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ── HEAL ── */}
            {tab === 'heal' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ ...panel }}>
                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.4rem' }}>SOURCE CODE (CERTIFY + AUTO-PATCH)</div>
                        <CodeInput value={healCode} onChange={setHealCode} placeholder="Paste code to certify and auto-heal..." />
                        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', marginTop: '0.6rem', flexWrap: 'wrap' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', whiteSpace: 'nowrap' }}>SEED</span>
                                <input
                                    value={healSeed}
                                    onChange={e => setHealSeed(e.target.value)}
                                    style={{ ...inputStyle, width: 180 }}
                                />
                            </div>
                            <button onClick={runHeal} disabled={healLoading} style={btnStyle(healLoading)}>
                                {healLoading
                                    ? <><Loader2 size={12} style={{ animation: 'spin 0.8s linear infinite' }} /> HEALING…</>
                                    : <><Wrench size={12} /> CERTIFY + HEAL</>
                                }
                            </button>
                            {healResult && (
                                <button onClick={() => setHealResult(null)} style={{ ...mono, fontSize: '0.6rem', padding: '0.35rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer' }}>
                                    CLEAR
                                </button>
                            )}
                        </div>
                    </div>

                    {healError && (
                        <div style={{ ...panel, borderLeft: '3px solid var(--red)', ...mono, fontSize: '0.68rem', color: 'var(--red)' }}>
                            <XCircle size={12} style={{ display: 'inline', marginRight: '0.4rem' }} />{healError}
                        </div>
                    )}

                    {healResult && <HealResultPanel result={healResult} />}

                    {!healResult && (
                        <div style={{ ...panel, borderLeft: '3px solid var(--amber)' }}>
                            <div style={{ ...mono, fontSize: '0.62rem', color: 'var(--amber)', letterSpacing: '0.06em', marginBottom: '0.4rem' }}>HOW CERTIFY + HEAL WORKS</div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                                {[
                                    ['1', 'ISTINICertifier.certify(code)  →  Zakartovanist level 1–8'],
                                    ['2', 'If level < 5: violations_to_findings()  →  SmithAgent patches'],
                                    ['3', 'ExorcistAgent.verify(patches)  →  approve / reject'],
                                    ['4', 'heal_report_root = SHA-256(cert_root | smith_hash | exorcist_seal)'],
                                ].map(([n, desc]) => (
                                    <div key={n} style={{ display: 'flex', gap: '0.6rem' }}>
                                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--amber)', fontWeight: 700, minWidth: 14 }}>{n}.</span>
                                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{desc}</span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* ── CAPABILITIES ── */}
            {tab === 'capabilities' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {capsLoading && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '2rem', justifyContent: 'center' }}>
                            <Loader2 size={18} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                            <span style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)' }}>Loading capabilities…</span>
                        </div>
                    )}

                    {caps && (
                        <>
                            {/* Status */}
                            <div style={{ ...panel, borderLeft: `3px solid ${caps.available ? 'var(--mint)' : 'var(--red)'}` }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                    {caps.available
                                        ? <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                                        : <XCircle size={13} style={{ color: 'var(--red)' }} />
                                    }
                                    <span style={{ ...mono, fontSize: '0.75rem', fontWeight: 700, color: caps.available ? 'var(--mint)' : 'var(--red)', letterSpacing: '0.06em' }}>
                                        {caps.available ? 'ISTINICertifier AVAILABLE' : 'ISTINICertifier UNAVAILABLE'}
                                    </span>
                                </div>
                                {caps.engine && <MetricRow label="ENGINE" value={caps.engine} />}
                                {caps.complexity && <MetricRow label="COMPLEXITY" value={caps.complexity} />}
                                {caps.proof_chain && <MetricRow label="PROOF CHAIN" value={caps.proof_chain} />}
                                {caps.has_self_heal !== undefined && <MetricRow label="SELF-HEAL" value={caps.has_self_heal ? 'AVAILABLE' : 'UNAVAILABLE'} />}
                            </div>

                            {/* Levels */}
                            {caps.levels && (
                                <div style={{ ...panel }}>
                                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>ZAKARTOVANIST LEVELS</div>
                                    {Object.entries(caps.levels).map(([key, desc]) => {
                                        const lvl = parseInt(key.split('_')[0]);
                                        return (
                                            <div key={key} style={{ display: 'flex', gap: '0.6rem', padding: '0.2rem 0', borderBottom: '1px solid var(--border)', alignItems: 'flex-start' }}>
                                                <span style={{ ...mono, fontSize: '0.7rem', fontWeight: 700, color: zakartovanistColor(lvl), minWidth: 60 }}>{key.split('_')[1]}</span>
                                                <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', flex: 1 }}>{desc}</span>
                                            </div>
                                        );
                                    })}
                                </div>
                            )}

                            {/* Components */}
                            {caps.components && (
                                <div style={{ ...panel }}>
                                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.5rem' }}>PIPELINE COMPONENTS</div>
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                                        {caps.components.map((c, i) => (
                                            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                                <Zap size={10} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
                                                <span style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-primary)' }}>{c}</span>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            <button
                                onClick={() => { setCaps(null); setCapsLoading(true); apiClient.get('/holomisha/certify/capabilities').then(r => setCaps(r.data)).catch(() => setCaps({ available: false })).finally(() => setCapsLoading(false)); }}
                                style={{ ...mono, fontSize: '0.6rem', padding: '0.35rem 0.8rem', alignSelf: 'flex-start', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.3rem' }}
                            >
                                <RefreshCw size={10} /> REFRESH
                            </button>
                        </>
                    )}
                </div>
            )}
        </div>
    );
}
