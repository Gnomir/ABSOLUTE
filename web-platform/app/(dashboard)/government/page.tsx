'use client';

import { useState } from 'react';
import {
    AlertCircle,
    BarChart2,
    Building2,
    CheckCircle,
    ClipboardCheck,
    Coins,
    Download,
    FileText,
    Landmark,
    Loader2,
    MapPin,
    Scale,
    ShieldCheck,
    Siren,
    TrendingUp,
    Zap,
    Activity,
    ShoppingCart,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout, type TabDef } from '@/components/module/ModuleLayout';
import { BarChart, DonutChart, SparkLine, GaugeArc } from '@/components/module/MiniChart';

// ─── Result interfaces ────────────────────────────────────────────────────────

interface BudgetResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    departments_count: number;
    total_budget: number;
    optimization_score: number;
    budget_efficiency_gain_pct: number;
    reallocation_recommendations: Array<{
        department: string;
        current_allocation_m: number;
        recommended_allocation_m: number;
        change_pct: number;
        priority: number;
        efficiency: number;
        optimization_target: string;
        justification: string;
    }>;
    equity_index: number;
    waste_reduction_pct: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface AuditResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    records_audited: number;
    flagged_count: number;
    total_flagged_value: number;
    risk_breakdown: { critical: number; high: number; medium: number; low: number };
    flagged_records: Array<{ contract_id: string; supplier: string; amount: number; risk_score: number; risk_level: string; flags: string[] }>;
    audit_confidence_pct: number;
    corruption_risk_index: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface UrbanResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    nodes_analyzed: number;
    population: number;
    urban_efficiency_score: number;
    overloaded_nodes: Array<{ node_id: string; node_type: string; current_load_pct: number }>;
    critical_maintenance: Array<{ node_id: string; node_type: string; condition_score: number }>;
    investment_priorities: Array<{ node_id: string; priority_score: number; estimated_cost_m: number }>;
    accessibility_index: number;
    load_balance_score: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface EmergencyResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    units_count: number;
    incidents_count: number;
    dispatch_plan: Array<{ incident_id: string; incident_type: string; severity: number; assigned_unit: string; est_response_time_min: number; priority: string }>;
    unassigned_incidents: string[];
    response_efficiency_score: number;
    avg_response_time_min: number;
    critical_incidents: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface TaxResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    sectors_analyzed: number;
    total_gdp_b: number;
    theoretical_revenue_b: number;
    actual_revenue_b: number;
    tax_gap_b: number;
    tax_gap_pct: number;
    compliance_rate_overall_pct: number;
    high_risk_sectors: Array<{ sector: string; gap_b: number; compliance_rate_pct: number; gap_risk_score: number; risk_level: string }>;
    optimization_potential_b: number;
    sector_recommendations: Array<{ sector: string; action: string; priority: string; recovery_potential_b: number }>;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface ComplianceResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    agency_name: string;
    overall_compliance_score: number;
    certification_status: string;
    domain_scores: Record<string, number>;
    critical_gaps: Array<{ domain: string; domain_name: string; score: number; severity: string; missing_policy: boolean; audit_overdue: boolean; low_training: boolean; incidents: number }>;
    recommendations: Array<{ domain: string; domain_name: string; priority: string; current_score: number; actions: string[] }>;
    quantum_confidence_pct: number;
    next_audit_due_days: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface DebtResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    bonds_analyzed: number;
    total_debt_b: number;
    debt_gdp_ratio_pct: number;
    weighted_avg_maturity_years: number;
    weighted_avg_coupon_pct: number;
    annual_interest_cost_b: number;
    refinancing_risk_score: number;
    short_term_ratio_pct: number;
    risk_level: string;
    currency_exposure: Record<string, number>;
    holder_distribution: Record<string, number>;
    sustainability_score: number;
    recommendations: string[];
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface RIAResult {
    status: string;
    quantum_engine: string;
    qubits_used: number;
    regulation_title: string;
    total_compliance_cost_b: number;
    total_benefit_b: number;
    net_benefit_b: number;
    benefit_cost_ratio: number;
    ria_score: number;
    implementation_risk: string;
    regulatory_burden_score: number;
    eu_ai_act_applies: boolean;
    ai_risk_classification: string;
    sector_breakdown: Array<{
        sector: string;
        affected_entities: number;
        annual_cost_m: number;
        annual_benefit_m: number;
        npv_cost_m: number;
        npv_benefit_m: number;
        net_npv_m: number;
        sector_bcr: number;
    }>;
    recommendations: string[];
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface KPIAgencyResult {
    agency_name: string;
    cofog_code: string;
    cofog_category: string;
    budget_execution_rate_pct: number;
    cost_per_service_k: number;
    digitalization_score: number;
    service_efficiency_score: number;
    dea_efficiency: number;
    egdi_index: number;
    performance_tier: string;
    avg_processing_days: number;
    satisfaction_pct: number;
    open_data_score: number;
}

interface KPIResult {
    status: string;
    quantum_engine: string;
    agencies_analyzed: number;
    qubits_used: number;
    country: string;
    fiscal_year: string;
    avg_dea_efficiency: number;
    avg_egdi_index: number;
    budget_execution_rate_avg_pct: number;
    digitalization_avg_pct: number;
    top_performers: KPIAgencyResult[];
    low_performers: KPIAgencyResult[];
    cofog_breakdown: Record<string, { category: string; agencies_count: number; avg_dea_efficiency: number; avg_egdi_index: number }>;
    egdi_gap_to_target: number;
    recommendations: string[];
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

interface ProcurementResult {
    status: string;
    quantum_engine: string;
    authority_name: string;
    tenders_analyzed: number;
    qubits_used: number;
    total_contract_value_b_eur: number;
    above_threshold_count: number;
    compliant_count: number;
    non_compliant_count: number;
    compliance_rate_pct: number;
    avg_meat_score: number;
    avg_tenderers: number;
    avg_award_days: number;
    risk_breakdown: { CRITICAL: number; HIGH: number; MEDIUM: number; LOW: number };
    tender_details: Array<{
        tender_id: string;
        contract_value_eur: number;
        contract_type: string;
        above_threshold: boolean;
        compliant: boolean;
        violations: string[];
        meat_score: number;
        num_tenderers: number;
        risk_level: string;
    }>;
    recommendations: string[];
    competition_index: number;
    procurement_score: number;
    computation_time_ms: number;
    precision_proof?: { amplitude: number; certainty: string };
}

// ─── Shared sub-components ────────────────────────────────────────────────────

const ACCENT = 'var(--cyan)';

const panelStyle: React.CSSProperties = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    padding: '1.25rem',
    display: 'flex',
    flexDirection: 'column',
    gap: '1rem',
};

const inputStyle: React.CSSProperties = {
    width: '100%',
    background: 'var(--bg-elevated)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    padding: '0.45rem 0.6rem',
    outline: 'none',
    boxSizing: 'border-box' as const,
};

const btnStyle: React.CSSProperties = {
    width: '100%',
    padding: '0.65rem 1.25rem',
    background: 'transparent',
    border: `1px solid ${ACCENT}`,
    color: ACCENT,
    fontFamily: 'var(--font-mono)',
    fontSize: '0.65rem',
    fontWeight: 700,
    letterSpacing: '0.06em',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '0.5rem',
};

const btnDisabledStyle: React.CSSProperties = {
    ...btnStyle,
    opacity: 0.5,
    cursor: 'not-allowed',
};

function StatCard({
    label,
    value,
    sub,
    accent,
}: {
    label: string;
    value: string;
    sub?: string;
    highlight?: boolean;
    accent?: 'green' | 'red' | 'amber' | 'indigo';
}) {
    const valueColor =
        accent === 'green' ? 'var(--mint)' :
        accent === 'red' ? 'var(--red)' :
        accent === 'amber' ? 'var(--amber)' :
        accent === 'indigo' ? ACCENT :
        'var(--text-primary)';

    return (
        <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: valueColor }}>{value}</p>
            {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{sub}</p>}
        </div>
    );
}

function CompetitiveEdge() {
    return (
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${ACCENT}`, padding: '1rem 1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <TrendingUp size={16} style={{ color: ACCENT }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                    Competitive Advantage — vs SAP Public Services + IMF Diagnostics
                </span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                    GDPR · ISO 27001 · FATF · EU AI Act v2.0
                </span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '0.75rem', textAlign: 'center' }}>
                {[
                    { label: 'Budget + Audit', ours: 'O(1) — instant', theirs: 'SAP: batch overnight' },
                    { label: 'Tax Gap', ours: 'IMF/OECD aligned', theirs: 'Manual 6-month study' },
                    { label: 'Compliance', ours: '6 frameworks O(1)', theirs: '$200K audit / 6 mo' },
                    { label: 'Debt Portfolio', ours: 'IMF DSA in <1ms', theirs: 'Bloomberg: days' },
                    { label: 'Reg. Impact (RIA)', ours: 'OECD BCR O(1)', theirs: 'Consultancy €50K' },
                ].map(c => (
                    <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem' }}>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT }}>{c.ours}</p>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textDecoration: 'line-through' }}>{c.theirs}</p>
                    </div>
                ))}
            </div>
        </div>
    );
}

// ─── Shared constants ─────────────────────────────────────────────────────────

const QUBITS_OPTIONS = [128, 256, 512, 1023] as const;

// ─── Budget Tab ───────────────────────────────────────────────────────────────

function BudgetTab({
    nDepts, setNDepts,
    totalBudget, setTotalBudget,
    budgetQubits, setBudgetQubits,
    pipeline,
    onExport,
}: {
    nDepts: number; setNDepts: (v: number) => void;
    totalBudget: number; setTotalBudget: (v: number) => void;
    budgetQubits: number; setBudgetQubits: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<BudgetResult>>;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <form
                    onSubmit={e => { e.preventDefault(); void onExport(); }}
                    style={panelStyle}
                >
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                        Budget Allocation Optimizer
                    </p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Departments (2–100)</label>
                        <input type="number" min={2} max={100} value={nDepts}
                            onChange={e => setNDepts(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Total Budget (million USD)</label>
                        <input type="number" min={1} value={totalBudget}
                            onChange={e => setTotalBudget(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
                        <select value={budgetQubits}
                            onChange={e => setBudgetQubits(Number(e.target.value))} style={inputStyle}>
                            {QUBITS_OPTIONS.map(q => <option key={q} value={q}>{q} qubits</option>)}
                        </select>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Processing…</>
                              : <><BarChart2 size={14} />Optimize Budget</>}
                    </button>
                </form>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>vs SAP Public Budget Management</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>O(1) amplitude allocation in &lt;1ms vs SAP overnight batch processing. Waste reduction automatically quantified. Full EU GDPR audit trail.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {pipeline.state.result?.compute && (() => {
                    const r = pipeline.state.result!.compute;
                    return (
                        <div style={panelStyle}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Budget Allocated</span>
                                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                                    {r.quantum_engine}
                                </span>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                                <StatCard label="Departments" value={String(r.departments_count ?? nDepts)} />
                                <StatCard label="Efficiency Gain" value={`${r.budget_efficiency_gain_pct?.toFixed(1) ?? '—'}%`} accent="green" />
                                <StatCard label="Waste Reduction" value={`${r.waste_reduction_pct?.toFixed(1) ?? '—'}%`} accent="indigo" />
                                <StatCard label="Equity Index" value={r.equity_index?.toFixed(3) ?? '—'} />
                            </div>
                            {r.reallocation_recommendations && r.reallocation_recommendations.length > 0 && (
                                <>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>Department Allocations</p>
                                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', maxHeight: '16rem', overflowY: 'auto' }}>
                                        {r.reallocation_recommendations.slice(0, 10).map((a, i) => (
                                            <div key={a.department ?? i}
                                                style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--border)' }}>
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', marginRight: '0.75rem' }}>{a.department}</span>
                                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexShrink: 0 }}>
                                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>${a.recommended_allocation_m?.toFixed(1) ?? '—'}M</span>
                                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: (a.change_pct ?? 0) >= 0 ? 'var(--mint)' : ACCENT }}>
                                                        {(a.change_pct ?? 0) >= 0 ? '+' : ''}{a.change_pct?.toFixed(1) ?? '0'}%
                                                    </span>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </>
                            )}
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Compute: {r.computation_time_ms?.toFixed(1) ?? '—'}ms · {r.qubits_used ?? nDepts} qubits</span>
                                <button onClick={onExport}
                                    style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    <Download size={12} /> Export
                                </button>
                            </div>
                        </div>
                    );
                })()}
            </div>
        </div>
    );
}

// ─── Audit Tab ────────────────────────────────────────────────────────────────

function AuditTab({
    nContracts, setNContracts,
    auditQubits, setAuditQubits,
    pipeline,
    onExport,
}: {
    nContracts: number; setNContracts: (v: number) => void;
    auditQubits: number; setAuditQubits: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<AuditResult>>;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <form
                    onSubmit={e => { e.preventDefault(); void onExport(); }}
                    style={panelStyle}
                >
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Procurement Fraud Detection</p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Contracts to Audit (10–10,000)</label>
                        <input type="number" min={10} max={10000} value={nContracts}
                            onChange={e => setNContracts(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
                        <select value={auditQubits}
                            onChange={e => setAuditQubits(Number(e.target.value))} style={inputStyle}>
                            {QUBITS_OPTIONS.map(q => <option key={q} value={q}>{q} qubits</option>)}
                        </select>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Auditing…</>
                              : <><ShieldCheck size={14} />Run Audit</>}
                    </button>
                </form>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>vs Traditional Audit Software</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>Quantum anomaly detection identifies fraud patterns invisible to statistical methods. O(1) amplitude scan of {nContracts.toLocaleString()} contracts in milliseconds.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {pipeline.state.result?.compute && (() => {
                    const r = pipeline.state.result!.compute;
                    const hasAnomalies = (r.flagged_count ?? 0) > 0;
                    return (
                        <div style={panelStyle}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Audit Complete</span>
                                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                                    {r.quantum_engine}
                                </span>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                                <StatCard label="Records Audited" value={(r.records_audited ?? nContracts).toLocaleString()} />
                                <StatCard label="Flagged" value={String(r.flagged_count ?? 0)} accent={hasAnomalies ? 'red' : 'green'} />
                                <StatCard label="Corruption Risk" value={`${((r.corruption_risk_index ?? 0) * 100).toFixed(1)}%`} accent={(r.corruption_risk_index ?? 0) > 0.3 ? 'red' : 'green'} />
                                <StatCard label="Total Flagged Value" value={`$${((r.total_flagged_value ?? 0) / 1_000_000).toFixed(1)}M`} accent={hasAnomalies ? 'red' : undefined} />
                                <StatCard label="High Risk" value={String(r.risk_breakdown?.high ?? 0)} accent={(r.risk_breakdown?.high ?? 0) > 0 ? 'red' : undefined} />
                                <StatCard label="Compute Time" value={`${r.computation_time_ms?.toFixed(1) ?? '—'}ms`} accent="indigo" />
                            </div>
                            {hasAnomalies && (
                                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.75rem' }}>
                                    <AlertCircle size={14} style={{ color: 'var(--red)', flexShrink: 0 }} />
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--red)', marginBottom: '0.25rem' }}>
                                            {r.flagged_count} records flagged — investigation required
                                        </p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>
                                            ${((r.total_flagged_value ?? 0) / 1_000_000).toFixed(1)}M at risk · {r.risk_breakdown?.critical ?? 0} critical, {r.risk_breakdown?.high ?? 0} high. Initiate compliance review.
                                        </p>
                                    </div>
                                </div>
                            )}
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Qubits: {r.qubits_used ?? auditQubits} · O(1) amplitude scan</span>
                                <button onClick={onExport}
                                    style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    <Download size={12} /> Export
                                </button>
                            </div>
                        </div>
                    );
                })()}
            </div>
        </div>
    );
}

// ─── Urban Tab ────────────────────────────────────────────────────────────────

function UrbanTab({
    nDistricts, setNDistricts,
    population, setPopulation,
    urbanQubits, setUrbanQubits,
    pipeline,
    onExport,
}: {
    nDistricts: number; setNDistricts: (v: number) => void;
    population: number; setPopulation: (v: number) => void;
    urbanQubits: number; setUrbanQubits: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<UrbanResult>>;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <form
                    onSubmit={e => { e.preventDefault(); void onExport(); }}
                    style={panelStyle}
                >
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Urban Infrastructure Planning</p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Districts (2–50)</label>
                        <input type="number" min={2} max={50} value={nDistricts}
                            onChange={e => setNDistricts(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Population</label>
                        <input type="number" min={1000} value={population}
                            onChange={e => setPopulation(Number(e.target.value))} style={inputStyle} />
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>{population.toLocaleString()} residents across {nDistricts} districts</p>
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
                        <select value={urbanQubits}
                            onChange={e => setUrbanQubits(Number(e.target.value))} style={inputStyle}>
                            {QUBITS_OPTIONS.map(q => <option key={q} value={q}>{q} qubits</option>)}
                        </select>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Planning…</>
                              : <><MapPin size={14} />Plan Infrastructure</>}
                    </button>
                </form>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>vs Traditional Urban Planning Tools</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>Simultaneous multi-objective optimization: traffic, energy, green space, livability. No ESRI ArcGIS license required — any device, any OS.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {pipeline.state.result?.compute && (() => {
                    const r = pipeline.state.result!.compute;
                    return (
                        <div style={panelStyle}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Urban Plan Ready</span>
                                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                                    {r.quantum_engine}
                                </span>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                                <StatCard label="Nodes Analyzed" value={String(r.nodes_analyzed ?? nDistricts)} />
                                <StatCard label="Efficiency Score" value={`${r.urban_efficiency_score?.toFixed(1) ?? '—'}%`} accent="green" />
                                <StatCard label="Accessibility" value={r.accessibility_index?.toFixed(3) ?? '—'} accent="green" />
                                <StatCard label="Load Balance" value={`${(r.load_balance_score ?? 0).toFixed(1)}%`} accent="green" />
                            </div>
                            <div>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Urban Efficiency Score</span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: ACCENT }}>
                                        {r.urban_efficiency_score?.toFixed(1) ?? '—'}%
                                    </span>
                                </div>
                                <div style={{ width: '100%', background: 'var(--bg-void)', height: '0.5rem', border: '1px solid var(--border)' }}>
                                    <div style={{ background: ACCENT, height: '100%', width: `${Math.min(100, r.urban_efficiency_score ?? 0).toFixed(1)}%`, transition: 'width 0.7s' }} />
                                </div>
                            </div>
                            <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                                    <TrendingUp size={12} /> Population Impact
                                </p>
                                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', textAlign: 'center' }}>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: ACCENT }}>
                                            {((r.population ?? population) / 1000).toFixed(0)}K
                                        </p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Residents served</p>
                                    </div>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--mint)' }}>
                                            {r.overloaded_nodes?.length ?? 0}
                                        </p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Overloaded nodes</p>
                                    </div>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                                            {r.computation_time_ms?.toFixed(1) ?? '—'}ms
                                        </p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Compute time</p>
                                    </div>
                                </div>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Qubits: {r.qubits_used ?? urbanQubits} · O(1) amplitude</span>
                                <button onClick={onExport}
                                    style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    <Download size={12} /> Export
                                </button>
                            </div>
                        </div>
                    );
                })()}
            </div>
        </div>
    );
}

// ─── Emergency Tab ────────────────────────────────────────────────────────────

function EmergencyTab({
    nIncidents, setNIncidents,
    nUnits, setNUnits,
    emergencyQubits, setEmergencyQubits,
    pipeline,
    onExport,
}: {
    nIncidents: number; setNIncidents: (v: number) => void;
    nUnits: number; setNUnits: (v: number) => void;
    emergencyQubits: number; setEmergencyQubits: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<EmergencyResult>>;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <form
                    onSubmit={e => { e.preventDefault(); void onExport(); }}
                    style={panelStyle}
                >
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Emergency Response Dispatch</p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Active Incidents (1–1,000)</label>
                        <input type="number" min={1} max={1000} value={nIncidents}
                            onChange={e => setNIncidents(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Available Units (1–200)</label>
                        <input type="number" min={1} max={200} value={nUnits}
                            onChange={e => setNUnits(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
                        <select value={emergencyQubits}
                            onChange={e => setEmergencyQubits(Number(e.target.value))} style={inputStyle}>
                            {QUBITS_OPTIONS.map(q => <option key={q} value={q}>{q} qubits</option>)}
                        </select>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Dispatching…</>
                              : <><Siren size={14} />Dispatch Units</>}
                    </button>
                </form>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>Haversine Quantum Routing</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>O(1) amplitude finds optimal unit-to-incident assignments across the full coverage area. Response time target: under 5 minutes for critical incidents.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {pipeline.state.result?.compute && (() => {
                    const r = pipeline.state.result!.compute;
                    const fastResponse = (r.avg_response_time_min ?? 99) < 5;
                    return (
                        <div style={panelStyle}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Dispatch Plan Ready</span>
                                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                                    {r.quantum_engine}
                                </span>
                            </div>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                                <StatCard label="Incidents" value={(r.incidents_count ?? nIncidents).toLocaleString()} />
                                <StatCard label="Units Available" value={String(r.units_count ?? nUnits)} />
                                <StatCard label="Avg Response Time" value={`${r.avg_response_time_min?.toFixed(1) ?? '—'} min`}
                                    accent={fastResponse ? 'green' : 'red'} sub={fastResponse ? 'Within target' : 'Exceeds 5min target'} />
                                <StatCard label="Efficiency Score" value={`${r.response_efficiency_score?.toFixed(1) ?? '—'}%`}
                                    accent={(r.response_efficiency_score ?? 0) >= 90 ? 'green' : (r.response_efficiency_score ?? 0) >= 70 ? 'indigo' : 'red'} />
                                <StatCard label="Critical Incidents" value={String(r.critical_incidents ?? '—')} accent={(r.critical_incidents ?? 0) > 0 ? 'red' : 'green'} />
                                <StatCard label="Compute Time" value={`${r.computation_time_ms?.toFixed(1) ?? '—'}ms`} accent="indigo" />
                            </div>
                            <div>
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Response Time vs 5-minute Target</span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${fastResponse ? 'var(--mint)' : 'var(--red)'}`, color: fastResponse ? 'var(--mint)' : 'var(--red)', padding: '0.15rem 0.5rem', fontWeight: 700 }}>
                                        {fastResponse ? 'ON TARGET' : 'EXCEEDED'}
                                    </span>
                                </div>
                                <div style={{ width: '100%', background: 'var(--bg-void)', height: '0.5rem', border: '1px solid var(--border)', position: 'relative' }}>
                                    <div style={{ position: 'absolute', top: 0, bottom: 0, width: '1px', background: 'var(--text-dim)', left: `${(5 / 15) * 100}%` }} />
                                    <div style={{ background: fastResponse ? 'var(--mint)' : 'var(--red)', height: '100%', width: `${Math.min(100, ((r.avg_response_time_min ?? 0) / 15) * 100).toFixed(1)}%`, transition: 'width 0.7s' }} />
                                </div>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                                    <span>0 min</span>
                                    <span>5min target</span>
                                    <span>15+ min</span>
                                </div>
                            </div>
                            <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                                    <Siren size={12} /> Operational Summary
                                </p>
                                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', textAlign: 'center' }}>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: ACCENT }}>{r.response_efficiency_score?.toFixed(0) ?? '—'}%</p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Efficiency</p>
                                    </div>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--mint)' }}>{r.dispatch_plan?.length ?? 0}</p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Dispatched</p>
                                    </div>
                                    <div>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)' }}>{r.computation_time_ms?.toFixed(0) ?? '—'}ms</p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Dispatch computed</p>
                                    </div>
                                </div>
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Qubits: {r.qubits_used ?? emergencyQubits} · Haversine O(1) routing</span>
                                <button onClick={onExport}
                                    style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    <Download size={12} /> Export
                                </button>
                            </div>
                        </div>
                    );
                })()}
            </div>
        </div>
    );
}

// ─── Tax Gap Tab ──────────────────────────────────────────────────────────────

const TAX_SYSTEM_OPTIONS = ['mixed', 'vat', 'income', 'corporate', 'wealth'] as const;

function TaxTab({
    nSectors, setNSectors,
    totalGdp, setTotalGdp,
    taxSystem, setTaxSystem,
    pipeline,
    onRun,
    onExport,
}: {
    nSectors: number; setNSectors: (v: number) => void;
    totalGdp: number; setTotalGdp: (v: number) => void;
    taxSystem: string; setTaxSystem: (v: string) => void;
    pipeline: ReturnType<typeof usePipeline<TaxResult>>;
    onRun: () => void;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;

    const RISK_COLOR: Record<string, string> = {
        critical: 'var(--red)',
        high:     '#f59e0b',
        medium:   ACCENT,
        low:      'var(--mint)',
    };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                        Tax Revenue Gap Analysis
                    </p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Economic Sectors (1–50)</label>
                        <input type="number" min={1} max={50} value={nSectors}
                            onChange={e => setNSectors(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>GDP (billions USD)</label>
                        <input type="number" min={0.1} step={10} value={totalGdp}
                            onChange={e => setTotalGdp(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Tax System</label>
                        <select value={taxSystem} onChange={e => setTaxSystem(e.target.value)} style={inputStyle}>
                            {TAX_SYSTEM_OPTIONS.map(s => (
                                <option key={s} value={s}>{s.toUpperCase()}</option>
                            ))}
                        </select>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button onClick={onRun} disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Analyzing…</>
                              : <><Coins size={14} />Analyze Tax Gap</>}
                    </button>
                </div>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>vs IMF Tax Diagnostic Tools</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>O(1) gap detection vs IMF 6-month manual assessment. AQOE identifies recovery potential across {nSectors} sector{nSectors !== 1 ? 's' : ''} instantly.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {r && (
                    <div style={panelStyle}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Tax Gap Analysis Complete</span>
                            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                                {r.quantum_engine}
                            </span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            <StatCard label="Tax Gap" value={`${r.tax_gap_pct?.toFixed(1) ?? '—'}%`}
                                accent={(r.tax_gap_pct ?? 0) > 15 ? 'red' : (r.tax_gap_pct ?? 0) > 8 ? 'amber' : 'green'} />
                            <StatCard label="Gap (billion $)" value={`$${r.tax_gap_b?.toFixed(2) ?? '—'}B`} accent="red" />
                            <StatCard label="Recovery Potential" value={`$${r.optimization_potential_b?.toFixed(2) ?? '—'}B`} accent="green" />
                            <StatCard label="Compliance Rate" value={`${r.compliance_rate_overall_pct?.toFixed(1) ?? '—'}%`}
                                accent={(r.compliance_rate_overall_pct ?? 0) >= 85 ? 'green' : 'amber'} />
                        </div>

                        {/* Revenue comparison bar */}
                        <div>
                            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                <span>Actual ${r.actual_revenue_b?.toFixed(2)}B</span>
                                <span>Theoretical ${r.theoretical_revenue_b?.toFixed(2)}B</span>
                            </div>
                            <div style={{ width: '100%', background: 'var(--bg-void)', height: '1.25rem', border: '1px solid var(--border)', position: 'relative', overflow: 'hidden' }}>
                                <div style={{
                                    background: 'var(--mint)', height: '100%',
                                    width: `${Math.min(100, ((r.actual_revenue_b ?? 0) / Math.max(r.theoretical_revenue_b ?? 1, 0.001)) * 100).toFixed(1)}%`,
                                    transition: 'width 0.7s', display: 'flex', alignItems: 'center', paddingLeft: '0.4rem'
                                }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--bg-void)', fontWeight: 700 }}>Collected</span>
                                </div>
                            </div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--red)', textAlign: 'right', marginTop: '0.2rem' }}>
                                Gap: ${r.tax_gap_b?.toFixed(2)}B ({r.tax_gap_pct?.toFixed(1)}%)
                            </div>
                        </div>

                        {/* High-risk sectors */}
                        {r.high_risk_sectors && r.high_risk_sectors.length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>
                                    High-Risk Sectors ({r.high_risk_sectors.length})
                                </p>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', maxHeight: '10rem', overflowY: 'auto' }}>
                                    {r.high_risk_sectors.slice(0, 8).map((s, i) => (
                                        <div key={s.sector ?? i} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{s.sector}</span>
                                            <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexShrink: 0 }}>
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', fontWeight: 700 }}>${s.gap_b?.toFixed(3)}B gap</span>
                                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', fontWeight: 700, padding: '0.1rem 0.4rem', border: `1px solid ${RISK_COLOR[s.risk_level] ?? ACCENT}`, color: RISK_COLOR[s.risk_level] ?? ACCENT }}>
                                                    {s.risk_level?.toUpperCase()}
                                                </span>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </>
                        )}

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                {r.sectors_analyzed} sectors · {r.qubits_used} qubits · {r.computation_time_ms?.toFixed(1)}ms
                            </span>
                            <button onClick={onExport}
                                style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                <Download size={12} /> Export
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

// ─── Compliance Tab ───────────────────────────────────────────────────────────

const COMPLIANCE_DOMAINS = [
    { key: 'gdpr',     label: 'GDPR',      desc: 'Data Protection' },
    { key: 'aml',      label: 'AML/FATF',  desc: 'Anti-Money Laundering' },
    { key: 'iso27001', label: 'ISO 27001', desc: 'Information Security' },
    { key: 'ai_act',   label: 'EU AI Act', desc: 'Article 9 Risk Mgmt' },
    { key: 'nist',     label: 'NIST 800',  desc: 'Cybersecurity Framework' },
    { key: 'stanag',   label: 'STANAG',    desc: 'NATO Data Classification' },
] as const;

const JURISDICTION_OPTIONS = ['EU', 'USA', 'NATO', 'Ukraine', 'Global'] as const;
const AGENCY_TYPE_OPTIONS = ['ministry', 'local_government', 'military', 'healthcare', 'finance', 'education'] as const;

function ComplianceTab({
    agencyName, setAgencyName,
    jurisdiction, setJurisdiction,
    agencyType, setAgencyType,
    complianceLevel, setComplianceLevel,
    pipeline,
    onRun,
    onExport,
}: {
    agencyName: string; setAgencyName: (v: string) => void;
    jurisdiction: string; setJurisdiction: (v: string) => void;
    agencyType: string; setAgencyType: (v: string) => void;
    complianceLevel: number; setComplianceLevel: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<ComplianceResult>>;
    onRun: () => void;
    onExport: () => void;
}) {
    const busy =
        pipeline.state.phase === 'computing' ||
        pipeline.state.phase === 'verifying' ||
        pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;

    const CERT_COLOR: Record<string, string> = {
        compliant:     'var(--mint)',
        partial:       '#f59e0b',
        non_compliant: 'var(--red)',
    };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                        Regulatory Compliance Assessment
                    </p>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Agency Name</label>
                        <input type="text" value={agencyName} onChange={e => setAgencyName(e.target.value)}
                            placeholder="Ministry of Finance" style={inputStyle} />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Jurisdiction</label>
                        <select value={jurisdiction} onChange={e => setJurisdiction(e.target.value)} style={inputStyle}>
                            {JURISDICTION_OPTIONS.map(j => <option key={j} value={j}>{j}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Agency Type</label>
                        <select value={agencyType} onChange={e => setAgencyType(e.target.value)} style={inputStyle}>
                            {AGENCY_TYPE_OPTIONS.map(a => <option key={a} value={a}>{a.replace('_', ' ')}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>
                            Current Compliance Level — {complianceLevel === 1 ? 'Poor' : complianceLevel === 2 ? 'Developing' : complianceLevel === 3 ? 'Adequate' : complianceLevel === 4 ? 'Good' : 'Excellent'}
                        </label>
                        <input type="range" min={1} max={5} value={complianceLevel}
                            onChange={e => setComplianceLevel(Number(e.target.value))}
                            style={{ width: '100%', accentColor: ACCENT }} />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            <span>Poor</span><span>Excellent</span>
                        </div>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button onClick={onRun} disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Assessing…</>
                              : <><ClipboardCheck size={14} />Assess Compliance</>}
                    </button>
                </div>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>Domains: GDPR · AML · ISO 27001 · EU AI Act · NIST · STANAG</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>O(1) multi-framework scoring vs 6-month traditional compliance audits ($200K+). AQOE certainty=0.995.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {r && (
                    <div style={panelStyle}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{r.agency_name}</span>
                            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, padding: '0.2rem 0.6rem', border: `1px solid ${CERT_COLOR[r.certification_status] ?? ACCENT}`, color: CERT_COLOR[r.certification_status] ?? ACCENT }}>
                                {r.certification_status?.toUpperCase().replace('_', ' ')}
                            </span>
                        </div>

                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                            <StatCard label="Overall Score" value={`${r.overall_compliance_score?.toFixed(1) ?? '—'}%`}
                                accent={r.overall_compliance_score >= 75 ? 'green' : r.overall_compliance_score >= 50 ? 'amber' : 'red'} />
                            <StatCard label="Critical Gaps" value={String(r.critical_gaps?.length ?? 0)}
                                accent={(r.critical_gaps?.length ?? 0) > 0 ? 'red' : 'green'} />
                            <StatCard label="Next Audit" value={`${r.next_audit_due_days} days`}
                                accent={r.next_audit_due_days <= 90 ? 'red' : r.next_audit_due_days <= 180 ? 'amber' : 'green'} />
                        </div>

                        {/* Domain scores grid */}
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>Domain Scores</p>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                            {COMPLIANCE_DOMAINS.map(d => {
                                const score = r.domain_scores?.[d.key];
                                const hasScore = score !== undefined;
                                const color = !hasScore ? 'var(--text-dim)' : score >= 75 ? 'var(--mint)' : score >= 50 ? '#f59e0b' : 'var(--red)';
                                return (
                                    <div key={d.key} style={{ background: 'var(--bg-void)', border: `1px solid ${hasScore ? color : 'var(--border)'}`, padding: '0.5rem', textAlign: 'center' }}>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color }}>{d.label}</p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color }}>
                                            {hasScore ? `${score.toFixed(0)}%` : '—'}
                                        </p>
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{d.desc}</p>
                                    </div>
                                );
                            })}
                        </div>

                        {/* Recommendations */}
                        {r.recommendations && r.recommendations.length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>
                                    Required Actions ({r.recommendations.length})
                                </p>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '10rem', overflowY: 'auto' }}>
                                    {r.recommendations.slice(0, 5).map((rec, i) => (
                                        <div key={rec.domain ?? i} style={{ background: 'rgba(239,68,68,0.06)', border: `1px solid ${rec.priority === 'critical' ? 'var(--red)' : '#f59e0b'}`, padding: '0.5rem 0.75rem' }}>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: rec.priority === 'critical' ? 'var(--red)' : '#f59e0b', marginBottom: '0.25rem' }}>
                                                {rec.domain_name} — Score {rec.current_score?.toFixed(0)}%
                                            </p>
                                            {rec.actions?.map((action, j) => (
                                                <p key={j} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>• {action}</p>
                                            ))}
                                        </div>
                                    ))}
                                </div>
                            </>
                        )}

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                Confidence: {r.quantum_confidence_pct?.toFixed(1)}% · {r.computation_time_ms?.toFixed(1)}ms
                            </span>
                            <button onClick={onExport}
                                style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                <Download size={12} /> Export
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

// ─── Debt Portfolio Tab ───────────────────────────────────────────────────────

function DebtTab({
    nBonds, setNBonds,
    gdpB, setGdpB,
    creditRating, setCreditRating,
    riskFreeRate, setRiskFreeRate,
    pipeline,
    onRun,
    onExport,
}: {
    nBonds: number; setNBonds: (v: number) => void;
    gdpB: number; setGdpB: (v: number) => void;
    creditRating: string; setCreditRating: (v: string) => void;
    riskFreeRate: number; setRiskFreeRate: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<DebtResult>>;
    onRun: () => void;
    onExport: () => void;
}) {
    const busy = pipeline.state.phase === 'computing' || pipeline.state.phase === 'verifying' || pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;
    const RISK_COLORS: Record<string, string> = { LOW: 'var(--mint)', MODERATE: '#f59e0b', HIGH: '#f97316', CRITICAL: 'var(--red)' };
    const lbl: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Sovereign Debt Portfolio</p>
                    <div>
                        <label style={lbl}>Bond Portfolio Size — {nBonds} bonds</label>
                        <input type="range" min={2} max={100} value={nBonds}
                            onChange={e => setNBonds(Number(e.target.value))}
                            style={{ width: '100%', accentColor: ACCENT }} />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            <span>2</span><span style={{ color: ACCENT, fontWeight: 700 }}>{nBonds} bonds</span><span>100</span>
                        </div>
                    </div>
                    <div>
                        <label style={lbl}>GDP (billion USD)</label>
                        <input type="number" min={1} step={10} value={gdpB}
                            onChange={e => setGdpB(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div>
                        <label style={lbl}>Credit Rating</label>
                        <select value={creditRating} onChange={e => setCreditRating(e.target.value)} style={inputStyle}>
                            {(['AAA', 'AA', 'A', 'BBB', 'BB', 'B', 'CCC'] as const).map(r => <option key={r} value={r}>{r}</option>)}
                        </select>
                    </div>
                    <div>
                        <label style={lbl}>Risk-Free Rate (%)</label>
                        <input type="number" min={0} max={30} step={0.1} value={riskFreeRate}
                            onChange={e => setRiskFreeRate(Number(e.target.value))} style={inputStyle} />
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button onClick={onRun} disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Analyzing…</> : <><Landmark size={14} />Analyze Portfolio</>}
                    </button>
                </div>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>IMF DSA Methodology</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>O(1) sovereign debt sustainability analysis — WAM/WAC/refinancing risk in milliseconds vs Bloomberg multi-day modeling. Thresholds: &lt;40% LOW, 40–60% MODERATE, 60–90% HIGH, &gt;90% CRITICAL.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {r && (
                    <div style={panelStyle}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Debt Portfolio Analysis</span>
                            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, padding: '0.2rem 0.6rem', border: `1px solid ${RISK_COLORS[r.risk_level] ?? ACCENT}`, color: RISK_COLORS[r.risk_level] ?? ACCENT }}>
                                {r.risk_level}
                            </span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            <StatCard label="Debt/GDP" value={`${r.debt_gdp_ratio_pct?.toFixed(1) ?? '—'}%`}
                                accent={r.debt_gdp_ratio_pct < 40 ? 'green' : r.debt_gdp_ratio_pct < 90 ? 'amber' : 'red'} />
                            <StatCard label="Total Debt" value={`$${r.total_debt_b?.toFixed(1) ?? '—'}B`} />
                            <StatCard label="Sustainability" value={`${r.sustainability_score?.toFixed(1) ?? '—'}`} accent="indigo" />
                            <StatCard label="Refi. Risk" value={`${((r.refinancing_risk_score ?? 0) * 100).toFixed(1)}%`}
                                accent={(r.refinancing_risk_score ?? 0) < 0.2 ? 'green' : (r.refinancing_risk_score ?? 0) < 0.4 ? 'amber' : 'red'} />
                            <StatCard label="WAM" value={`${r.weighted_avg_maturity_years?.toFixed(1) ?? '—'} yrs`} />
                            <StatCard label="WAC" value={`${r.weighted_avg_coupon_pct?.toFixed(2) ?? '—'}%`} />
                            <StatCard label="Short-term" value={`${r.short_term_ratio_pct?.toFixed(1) ?? '—'}%`}
                                accent={(r.short_term_ratio_pct ?? 0) > 30 ? 'red' : (r.short_term_ratio_pct ?? 0) > 15 ? 'amber' : 'green'} />
                            <StatCard label="Interest/yr" value={`$${r.annual_interest_cost_b?.toFixed(2) ?? '—'}B`} />
                        </div>

                        {r.currency_exposure && Object.keys(r.currency_exposure).length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>Currency Exposure</p>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                                    {Object.entries(r.currency_exposure).slice(0, 6).map(([cur, pct]) => (
                                        <div key={cur} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', width: '3rem', flexShrink: 0 }}>{cur}</span>
                                            <div style={{ flex: 1, height: '6px', background: 'var(--bg-void)', borderRadius: 2 }}>
                                                <div style={{ width: `${Math.min(100, pct)}%`, height: '100%', background: ACCENT, borderRadius: 2 }} />
                                            </div>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', fontWeight: 700, width: '2.5rem', textAlign: 'right', flexShrink: 0 }}>{(pct ?? 0).toFixed(1)}%</span>
                                        </div>
                                    ))}
                                </div>
                            </>
                        )}

                        {r.holder_distribution && Object.keys(r.holder_distribution).length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>Holder Distribution</p>
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                                    {Object.entries(r.holder_distribution).map(([holder, pct]) => (
                                        <div key={holder} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.35rem 0.6rem', textAlign: 'center', minWidth: '5rem' }}>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{holder.replace('_', ' ')}</p>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: ACCENT }}>{(pct ?? 0).toFixed(1)}%</p>
                                        </div>
                                    ))}
                                </div>
                            </>
                        )}

                        {r.recommendations && r.recommendations.length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>IMF Recommendations</p>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                                    {r.recommendations.map((rec, i) => (
                                        <p key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>• {rec}</p>
                                    ))}
                                </div>
                            </>
                        )}

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                {r.bonds_analyzed} bonds · {r.qubits_used} qubits · {r.computation_time_ms?.toFixed(1)}ms · {r.quantum_engine}
                            </span>
                            <button onClick={onExport}
                                style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                <Download size={12} /> Export
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

// ─── RIA Tab ──────────────────────────────────────────────────────────────────

function RIATab({
    regulationTitle, setRegulationTitle,
    regulationType, setRegulationType,
    nImpacts, setNImpacts,
    timelineYears, setTimelineYears,
    discountRate, setDiscountRate,
    aiAffected, setAiAffected,
    pipeline,
    onRun,
    onExport,
}: {
    regulationTitle: string; setRegulationTitle: (v: string) => void;
    regulationType: string; setRegulationType: (v: string) => void;
    nImpacts: number; setNImpacts: (v: number) => void;
    timelineYears: number; setTimelineYears: (v: number) => void;
    discountRate: number; setDiscountRate: (v: number) => void;
    aiAffected: boolean; setAiAffected: (v: boolean) => void;
    pipeline: ReturnType<typeof usePipeline<RIAResult>>;
    onRun: () => void;
    onExport: () => void;
}) {
    const busy = pipeline.state.phase === 'computing' || pipeline.state.phase === 'verifying' || pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;
    const IMPL_COLORS: Record<string, string> = { LOW: 'var(--mint)', MEDIUM: '#f59e0b', HIGH: 'var(--red)' };
    const AI_COLORS: Record<string, string> = { NOT_APPLICABLE: 'var(--text-dim)', MINIMAL: 'var(--mint)', LIMITED: '#f59e0b', HIGH: 'var(--red)' };
    const lbl: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Regulatory Impact Assessment</p>
                    <div>
                        <label style={lbl}>Regulation Title</label>
                        <input type="text" value={regulationTitle} onChange={e => setRegulationTitle(e.target.value)}
                            placeholder="Digital Markets Regulation" style={inputStyle} />
                    </div>
                    <div>
                        <label style={lbl}>Regulation Type</label>
                        <select value={regulationType} onChange={e => setRegulationType(e.target.value)} style={inputStyle}>
                            {(['tax', 'environmental', 'labor', 'financial', 'trade', 'digital', 'health', 'security'] as const).map(t => (
                                <option key={t} value={t}>{t}</option>
                            ))}
                        </select>
                    </div>
                    <div>
                        <label style={lbl}>Impact Sectors — {nImpacts}</label>
                        <input type="range" min={1} max={20} value={nImpacts}
                            onChange={e => setNImpacts(Number(e.target.value))}
                            style={{ width: '100%', accentColor: ACCENT }} />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            <span>1</span><span>20</span>
                        </div>
                    </div>
                    <div>
                        <label style={lbl}>Timeline — {timelineYears} years</label>
                        <input type="range" min={1} max={20} value={timelineYears}
                            onChange={e => setTimelineYears(Number(e.target.value))}
                            style={{ width: '100%', accentColor: ACCENT }} />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                            <span>1 yr</span><span>20 yrs</span>
                        </div>
                    </div>
                    <div>
                        <label style={lbl}>Discount Rate (%)</label>
                        <input type="number" min={0} max={20} step={0.5} value={discountRate}
                            onChange={e => setDiscountRate(Number(e.target.value))} style={inputStyle} />
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <input type="checkbox" id="ai-affected" checked={aiAffected}
                            onChange={e => setAiAffected(e.target.checked)} />
                        <label htmlFor="ai-affected" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', cursor: 'pointer' }}>
                            AI systems affected (EU AI Act Art.9 scope)
                        </label>
                    </div>
                    {pipeline.state.error && (
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                            <AlertCircle size={14} style={{ flexShrink: 0 }} />
                            {pipeline.state.error}
                        </div>
                    )}
                    <button onClick={onRun} disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
                        {busy ? <><Loader2 size={14} />Assessing…</> : <><Scale size={14} />Run RIA</>}
                    </button>
                </div>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>OECD RIA Methodology</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>BCR + NPV discounting + regulatory burden scoring. O(1) vs €50K consultancy study. BCR≥2.0 LOW risk, ≥1.0 MEDIUM, else HIGH.</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                {pipeline.state.result?.verify && <VerificationBadge verify={pipeline.state.result.verify} />}
                {r && (
                    <div style={panelStyle}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                            <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                {r.regulation_title}
                            </span>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, padding: '0.2rem 0.6rem', border: `1px solid ${IMPL_COLORS[r.implementation_risk] ?? ACCENT}`, color: IMPL_COLORS[r.implementation_risk] ?? ACCENT, flexShrink: 0 }}>
                                RISK: {r.implementation_risk}
                            </span>
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            <StatCard label="BCR" value={r.benefit_cost_ratio?.toFixed(2) ?? '—'}
                                accent={(r.benefit_cost_ratio ?? 0) >= 2 ? 'green' : (r.benefit_cost_ratio ?? 0) >= 1 ? 'amber' : 'red'} />
                            <StatCard label="RIA Score" value={`${r.ria_score?.toFixed(1) ?? '—'}`} accent="indigo" />
                            <StatCard label="Net Benefit NPV" value={`$${r.net_benefit_b?.toFixed(2) ?? '—'}B`}
                                accent={(r.net_benefit_b ?? 0) >= 0 ? 'green' : 'red'} />
                            <StatCard label="Qubits" value={`${r.qubits_used ?? '—'}`} />
                            <StatCard label="Total Cost NPV" value={`$${r.total_compliance_cost_b?.toFixed(2) ?? '—'}B`} />
                            <StatCard label="Total Benefit NPV" value={`$${r.total_benefit_b?.toFixed(2) ?? '—'}B`} accent="green" />
                            <StatCard label="Reg. Burden" value={`${r.regulatory_burden_score?.toFixed(1) ?? '—'}`}
                                accent={(r.regulatory_burden_score ?? 0) < 30 ? 'green' : (r.regulatory_burden_score ?? 0) < 60 ? 'amber' : 'red'} />
                            <StatCard label="Compute" value={`${r.computation_time_ms?.toFixed(1) ?? '—'}ms`} accent="indigo" />
                        </div>

                        {r.eu_ai_act_applies && (
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', background: 'rgba(0,240,255,0.06)', border: `1px solid ${AI_COLORS[r.ai_risk_classification] ?? ACCENT}`, padding: '0.6rem 0.75rem' }}>
                                <ShieldCheck size={14} style={{ color: AI_COLORS[r.ai_risk_classification] ?? ACCENT, flexShrink: 0 }} />
                                <div>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: AI_COLORS[r.ai_risk_classification] ?? ACCENT }}>
                                        EU AI Act Art.9 — {r.ai_risk_classification?.replace('_', ' ')} risk
                                    </p>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>Conformity assessment required for AI systems in this regulation scope</p>
                                </div>
                            </div>
                        )}

                        {r.sector_breakdown && r.sector_breakdown.length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>Sector Impact Breakdown</p>
                                <div style={{ maxHeight: '12rem', overflowY: 'auto' }}>
                                    <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                                        <thead>
                                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                                {['Sector', 'Entities', 'Cost/yr', 'Benefit/yr', 'BCR'].map(h => (
                                                    <th key={h} style={{ padding: '0.3rem 0.5rem', textAlign: 'left', color: 'var(--text-dim)', fontWeight: 700, fontSize: '0.55rem', letterSpacing: '0.08em' }}>{h}</th>
                                                ))}
                                            </tr>
                                        </thead>
                                        <tbody>
                                            {r.sector_breakdown.map((s, i) => (
                                                <tr key={s.sector ?? i} style={{ borderBottom: '1px solid var(--border)' }}>
                                                    <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-primary)' }}>{s.sector}</td>
                                                    <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>{(s.affected_entities ?? 0).toLocaleString()}</td>
                                                    <td style={{ padding: '0.35rem 0.5rem', color: 'var(--red)' }}>${s.annual_cost_m?.toFixed(1)}M</td>
                                                    <td style={{ padding: '0.35rem 0.5rem', color: 'var(--mint)' }}>${s.annual_benefit_m?.toFixed(1)}M</td>
                                                    <td style={{ padding: '0.35rem 0.5rem', fontWeight: 700, color: (s.sector_bcr ?? 0) >= 2 ? 'var(--mint)' : (s.sector_bcr ?? 0) >= 1 ? '#f59e0b' : 'var(--red)' }}>
                                                        {s.sector_bcr?.toFixed(2)}
                                                    </td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            </>
                        )}

                        {r.recommendations && r.recommendations.length > 0 && (
                            <>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)' }}>OECD Recommendations</p>
                                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                                    {r.recommendations.map((rec, i) => (
                                        <p key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>• {rec}</p>
                                    ))}
                                </div>
                            </>
                        )}

                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', borderTop: '1px solid var(--border)', paddingTop: '0.75rem' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                {r.sector_breakdown?.length ?? 0} sectors · {r.qubits_used} qubits · {r.computation_time_ms?.toFixed(1)}ms · {r.quantum_engine}
                            </span>
                            <button onClick={onExport}
                                style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                <Download size={12} /> Export
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

// ─── Templates Tab ────────────────────────────────────────────────────────────

interface TemplateEntry {
    label: string;
    icon: React.ReactNode;
    description: string;
    action: () => void;
    color: string;
}

// ─── KPI Dashboard Tab ────────────────────────────────────────────────────────

function KPITab({
    nAgencies, setNAgencies,
    kpiCountry, setKpiCountry,
    egdiTarget, setEgdiTarget,
    pipeline, onRun, onExport,
}: {
    nAgencies: number; setNAgencies: (v: number) => void;
    kpiCountry: string; setKpiCountry: (v: string) => void;
    egdiTarget: number; setEgdiTarget: (v: number) => void;
    pipeline: ReturnType<typeof usePipeline<KPIResult>>;
    onRun: () => void; onExport: () => void;
}) {
    const busy = pipeline.state.phase === 'computing' || pipeline.state.phase === 'verifying' || pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;
    const lbl: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' };
    const TIER_COLORS: Record<string, string> = { ADVANCED: 'var(--mint)', HIGH: '#22d3ee', MEDIUM: '#f59e0b', LOW: 'var(--red)' };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>e-Government KPI Dashboard</p>
                    <div>
                        <label style={lbl}>Agencies — {nAgencies}</label>
                        <input type="range" min={1} max={50} value={nAgencies} onChange={e => setNAgencies(Number(e.target.value))} style={{ width: '100%', accentColor: ACCENT }} />
                    </div>
                    <div>
                        <label style={lbl}>Country</label>
                        <input value={kpiCountry} onChange={e => setKpiCountry(e.target.value)} style={{ ...inputStyle, width: '100%' }} />
                    </div>
                    <div>
                        <label style={lbl}>EGDI Target — {egdiTarget.toFixed(2)}</label>
                        <input type="range" min={0.3} max={1.0} step={0.05} value={egdiTarget} onChange={e => setEgdiTarget(Number(e.target.value))} style={{ width: '100%', accentColor: ACCENT }} />
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                        <button onClick={onRun} disabled={busy} style={{ ...btnStyle, flex: 1, background: busy ? 'var(--bg-hover)' : ACCENT }}>
                            {busy ? <Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} /> : <Zap size={14} />}
                            {busy ? 'Analysing…' : 'Run KPI'}
                        </button>
                        <button onClick={onExport} disabled={!r} style={{ ...btnStyle, background: 'var(--bg-hover)', border: '1px solid var(--border)' }}>
                            <Download size={14} />
                        </button>
                    </div>
                    {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                </div>
                <div style={{ ...panelStyle, fontSize: '0.7rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                    <p style={{ color: 'var(--text-primary)', fontWeight: 700 }}>Methodology</p>
                    <p>COFOG: UN SNA 2008 (2-digit)</p>
                    <p>DEA: Input-oriented ratio model</p>
                    <p>EGDI: UNDESA Survey 2024</p>
                    <p>Inputs: budget, staff</p>
                    <p>Outputs: services, satisfaction, digital%</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {r ? (
                    <>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            {[
                                { label: 'Agencies', value: r.agencies_analyzed },
                                { label: 'Avg DEA', value: r.avg_dea_efficiency?.toFixed(3) },
                                { label: 'Avg EGDI', value: r.avg_egdi_index?.toFixed(3) },
                                { label: 'EGDI Gap', value: (r.egdi_gap_to_target >= 0 ? '+' : '') + r.egdi_gap_to_target?.toFixed(3) },
                                { label: 'Budget Exec.', value: r.budget_execution_rate_avg_pct?.toFixed(1) + '%' },
                                { label: 'Digitalization', value: r.digitalization_avg_pct?.toFixed(1) + '%' },
                                { label: 'Country', value: r.country },
                                { label: 'Qubits', value: r.qubits_used },
                            ].map(s => (
                                <div key={s.label} style={{ ...panelStyle, padding: '0.75rem', gap: '0.25rem' }}>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{s.label}</p>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: ACCENT }}>{String(s.value)}</p>
                                </div>
                            ))}
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                            <div style={panelStyle}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Top Performers (DEA)</p>
                                {r.top_performers.map((a, i) => (
                                    <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.35rem 0', borderBottom: '1px solid var(--border)' }}>
                                        <div>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>{a.agency_name}</p>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>COFOG {a.cofog_code} · {a.cofog_category}</p>
                                        </div>
                                        <div style={{ textAlign: 'right' }}>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: TIER_COLORS[a.performance_tier] ?? 'var(--mint)' }}>{a.performance_tier}</p>
                                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>DEA {a.dea_efficiency?.toFixed(3)}</p>
                                        </div>
                                    </div>
                                ))}
                            </div>
                            <div style={panelStyle}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>COFOG Breakdown</p>
                                {Object.entries(r.cofog_breakdown).map(([code, data]) => (
                                    <div key={code} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.3rem 0', borderBottom: '1px solid var(--border)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                                        <span style={{ color: 'var(--text-primary)' }}>{code} · {data.category}</span>
                                        <span style={{ color: ACCENT }}>DEA {data.avg_dea_efficiency?.toFixed(3)}</span>
                                    </div>
                                ))}
                            </div>
                        </div>
                        {r.recommendations.length > 0 && (
                            <div style={{ ...panelStyle, gap: '0.5rem' }}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Recommendations</p>
                                {r.recommendations.map((rec, i) => (
                                    <div key={i} style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                                        <AlertCircle size={12} style={{ color: '#f59e0b', flexShrink: 0, marginTop: 2 }} />
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{rec}</p>
                                    </div>
                                ))}
                            </div>
                        )}
                        <VerificationBadge verify={pipeline.state.result?.verify ?? null} />
                    </>
                ) : (
                    <div style={{ ...panelStyle, alignItems: 'center', justifyContent: 'center', minHeight: 200 }}>
                        <Activity size={32} style={{ color: 'var(--text-dim)', marginBottom: '0.5rem' }} />
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>Configure agencies and run analysis</p>
                    </div>
                )}
            </div>
        </div>
    );
}

// ─── Procurement Tab ──────────────────────────────────────────────────────────

function ProcurementTab({
    nTenders, setNTenders,
    procAuthority, setProcAuthority,
    procContractType, setProcContractType,
    pipeline, onRun, onExport,
}: {
    nTenders: number; setNTenders: (v: number) => void;
    procAuthority: string; setProcAuthority: (v: string) => void;
    procContractType: string; setProcContractType: (v: string) => void;
    pipeline: ReturnType<typeof usePipeline<ProcurementResult>>;
    onRun: () => void; onExport: () => void;
}) {
    const busy = pipeline.state.phase === 'computing' || pipeline.state.phase === 'verifying' || pipeline.state.phase === 'certifying';
    const r = pipeline.state.result?.compute;
    const lbl: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' };
    const RISK_COLORS: Record<string, string> = { CRITICAL: 'var(--red)', HIGH: '#f97316', MEDIUM: '#f59e0b', LOW: 'var(--mint)' };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>EU Procurement Analytics</p>
                    <div>
                        <label style={lbl}>Tenders to analyse — {nTenders}</label>
                        <input type="range" min={1} max={100} value={nTenders} onChange={e => setNTenders(Number(e.target.value))} style={{ width: '100%', accentColor: ACCENT }} />
                    </div>
                    <div>
                        <label style={lbl}>Contracting Authority</label>
                        <input value={procAuthority} onChange={e => setProcAuthority(e.target.value)} style={{ ...inputStyle, width: '100%' }} />
                    </div>
                    <div>
                        <label style={lbl}>Contract Type</label>
                        <select value={procContractType} onChange={e => setProcContractType(e.target.value)} style={{ ...inputStyle, width: '100%' }}>
                            <option value="services">Services</option>
                            <option value="works">Works</option>
                            <option value="supplies">Supplies</option>
                            <option value="light_services">Light Services</option>
                        </select>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                        <button onClick={onRun} disabled={busy} style={{ ...btnStyle, flex: 1, background: busy ? 'var(--bg-hover)' : ACCENT }}>
                            {busy ? <Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} /> : <Zap size={14} />}
                            {busy ? 'Analysing…' : 'Run Procurement'}
                        </button>
                        <button onClick={onExport} disabled={!r} style={{ ...btnStyle, background: 'var(--bg-hover)', border: '1px solid var(--border)' }}>
                            <Download size={14} />
                        </button>
                    </div>
                    {pipeline.state.phase !== 'idle' && <PipelineProgress steps={pipeline.state.steps} />}
                </div>
                <div style={{ ...panelStyle, fontSize: '0.7rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                    <p style={{ color: 'var(--text-primary)', fontWeight: 700 }}>EU Directive 2014/24/EU</p>
                    <p>Works: €5,538,000</p>
                    <p>Services (central): €143,000</p>
                    <p>Services (sub-central): €221,000</p>
                    <p>Light services: €750,000</p>
                    <p>Standstill: 10 days (Alcatel)</p>
                    <p>MEAT: Art. 67 multi-criteria</p>
                </div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {r ? (
                    <>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                            {[
                                { label: 'Tenders', value: r.tenders_analyzed },
                                { label: 'Compliance', value: r.compliance_rate_pct?.toFixed(1) + '%' },
                                { label: 'MEAT Score', value: r.avg_meat_score?.toFixed(1) + '/100' },
                                { label: 'Competition', value: r.avg_tenderers?.toFixed(1) + ' avg' },
                                { label: 'Above Threshold', value: r.above_threshold_count },
                                { label: 'Non-Compliant', value: r.non_compliant_count },
                                { label: 'Proc. Score', value: r.procurement_score?.toFixed(1) + '/100' },
                                { label: 'Value (B EUR)', value: r.total_contract_value_b_eur?.toFixed(4) },
                            ].map(s => (
                                <div key={s.label} style={{ ...panelStyle, padding: '0.75rem', gap: '0.25rem' }}>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{s.label}</p>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: ACCENT }}>{String(s.value)}</p>
                                </div>
                            ))}
                        </div>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                            {(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'] as const).map(lvl => (
                                <div key={lvl} style={{ ...panelStyle, padding: '0.6rem', gap: '0.2rem', borderColor: RISK_COLORS[lvl] }}>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: RISK_COLORS[lvl], fontWeight: 700 }}>{lvl}</p>
                                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)' }}>{r.risk_breakdown[lvl]}</p>
                                </div>
                            ))}
                        </div>
                        {r.tender_details.length > 0 && (
                            <div style={panelStyle}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Tender Details (top 10)</p>
                                <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
                                    <thead>
                                        <tr>
                                            {['ID', 'Value EUR', 'MEAT', 'Tenderers', 'Compliant', 'Risk'].map(h => (
                                                <th key={h} style={{ textAlign: 'left', padding: '0.3rem 0.5rem', borderBottom: '1px solid var(--border)', color: 'var(--text-dim)' }}>{h}</th>
                                            ))}
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {r.tender_details.slice(0, 10).map((t, i) => (
                                            <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                                                <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-secondary)' }}>{t.tender_id}</td>
                                                <td style={{ padding: '0.3rem 0.5rem' }}>{t.contract_value_eur?.toLocaleString()}</td>
                                                <td style={{ padding: '0.3rem 0.5rem', color: ACCENT }}>{t.meat_score?.toFixed(1)}</td>
                                                <td style={{ padding: '0.3rem 0.5rem' }}>{t.num_tenderers}</td>
                                                <td style={{ padding: '0.3rem 0.5rem' }}>
                                                    {t.compliant ? <CheckCircle size={11} style={{ color: 'var(--mint)' }} /> : <AlertCircle size={11} style={{ color: 'var(--red)' }} />}
                                                </td>
                                                <td style={{ padding: '0.3rem 0.5rem', color: RISK_COLORS[t.risk_level] ?? 'var(--text-secondary)', fontWeight: 700 }}>{t.risk_level}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                        {r.recommendations.length > 0 && (
                            <div style={{ ...panelStyle, gap: '0.5rem' }}>
                                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Compliance Recommendations</p>
                                {r.recommendations.map((rec, i) => (
                                    <div key={i} style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                                        <AlertCircle size={12} style={{ color: '#f59e0b', flexShrink: 0, marginTop: 2 }} />
                                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{rec}</p>
                                    </div>
                                ))}
                            </div>
                        )}
                        <VerificationBadge verify={pipeline.state.result?.verify ?? null} />
                    </>
                ) : (
                    <div style={{ ...panelStyle, alignItems: 'center', justifyContent: 'center', minHeight: 200 }}>
                        <ShoppingCart size={32} style={{ color: 'var(--text-dim)', marginBottom: '0.5rem' }} />
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>Configure tenders and run EU procurement analysis</p>
                    </div>
                )}
            </div>
        </div>
    );
}

function TemplatesTab({ onApply }: {
    onApply: (op: string, params: Record<string, number | string>) => void;
}) {
    const templates: TemplateEntry[] = [
        {
            label: 'Ukraine 2027 Defense Budget (10 dept)',
            icon: <ShieldCheck size={16} />,
            description: '10 departments optimized for defense priority. 512 qubits. $500M total.',
            color: 'indigo',
            action: () => onApply('budget', { nDepts: 10, totalBudget: 500, budgetQubits: 512 }),
        },
        {
            label: 'EU Procurement Audit (100 contracts)',
            icon: <FileText size={16} />,
            description: '100 contracts. Full anomaly scan. 512 qubits.',
            color: 'blue',
            action: () => onApply('audit', { nContracts: 100, auditQubits: 512 }),
        },
        {
            label: 'Kyiv Urban Master Plan (8 districts)',
            icon: <MapPin size={16} />,
            description: '8 districts. 3M population. Sustainable focus. 1023 qubits.',
            color: 'green',
            action: () => onApply('urban', { nDistricts: 8, population: 3000000, urbanQubits: 1023 }),
        },
        {
            label: 'Emergency Response Network (15 units)',
            icon: <Siren size={16} />,
            description: '15 units. Multi-tier response. 50 incidents. 256 qubits.',
            color: 'red',
            action: () => onApply('emergency', { nIncidents: 50, nUnits: 15, emergencyQubits: 256 }),
        },
        {
            label: 'Ukraine VAT Gap Analysis (10 sectors)',
            icon: <Coins size={16} />,
            description: '10 economic sectors. GDP $150B. VAT system. IMF methodology.',
            color: 'amber',
            action: () => onApply('tax', { nSectors: 10, totalGdp: 150, taxSystem: 'vat' }),
        },
        {
            label: 'EU Ministry GDPR/AML Audit',
            icon: <ClipboardCheck size={16} />,
            description: 'EU jurisdiction. Ministry of Finance. Compliance level: developing.',
            color: 'indigo',
            action: () => onApply('compliance', { complianceLevel: 2, jurisdiction: 'EU', agencyType: 'finance' }),
        },
        {
            label: 'Ukraine Sovereign Debt Portfolio (15 bonds)',
            icon: <Landmark size={16} />,
            description: '15 bonds. GDP $200B. BB credit rating. IMF DSA methodology.',
            color: 'blue',
            action: () => onApply('debt', { nBonds: 15, gdpB: 200, creditRating: 'BB', riskFreeRate: 5 }),
        },
        {
            label: 'EU Digital Markets Act RIA (8 sectors)',
            icon: <Scale size={16} />,
            description: '8 sectors. Digital regulation type. 5-year timeline. EU AI Act scope.',
            color: 'indigo',
            action: () => onApply('ria', { regulationTitle: 'EU Digital Markets Act', regulationType: 'digital', nImpacts: 8, timelineYears: 5, discountRate: 4 }),
        },
        {
            label: 'Ukraine e-Government KPI 2026 (10 ministries)',
            icon: <Activity size={16} />,
            description: '10 agencies across all COFOG codes. EGDI target 0.75. Country: Ukraine.',
            color: 'cyan',
            action: () => onApply('kpi', { nAgencies: 10, country: 'Ukraine', egdiTarget: 0.75 }),
        },
        {
            label: 'EU Procurement Audit — Services (20 tenders)',
            icon: <ShoppingCart size={16} />,
            description: '20 service tenders. Directive 2014/24/EU threshold check. MEAT scoring.',
            color: 'violet',
            action: () => onApply('procurement', { nTenders: 20, authority: 'Ministry of Infrastructure', contractType: 'services' }),
        },
    ];

    return (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
            {templates.map(t => (
                <button
                    key={t.label}
                    onClick={t.action}
                    style={{ textAlign: 'left', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}
                >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <div style={{ padding: '0.5rem', background: 'rgba(0,240,255,0.08)', color: ACCENT, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                            {t.icon}
                        </div>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1.4 }}>{t.label}</p>
                    </div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{t.description}</p>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, fontWeight: 700, marginTop: '0.25rem' }}>
                        <Zap size={12} />
                        Apply template
                    </div>
                </button>
            ))}
        </div>
    );
}

// ─── Analytics Tab ────────────────────────────────────────────────────────────

function AnalyticsTab({
    budgetResult,
    auditResult,
    urbanResult,
    emergencyResult,
    historyEfficiencyScores,
}: {
    budgetResult: BudgetResult | undefined;
    auditResult: AuditResult | undefined;
    urbanResult: UrbanResult | undefined;
    emergencyResult: EmergencyResult | undefined;
    historyEfficiencyScores: number[];
}) {
    const donutSegments = (budgetResult?.reallocation_recommendations ?? []).slice(0, 6).map((a, i) => ({
        label: a.department,
        value: a.recommended_allocation_m ?? 0,
        color: ['#00F0FF', '#00FF85', '#F59E0B', '#3b82f6', '#7c3aed', '#2563eb'][i % 6],
    }));

    const auditBars = auditResult
        ? [
              { label: 'Critical', value: auditResult.risk_breakdown?.critical ?? 0, color: '#ef4444' },
              { label: 'High', value: auditResult.risk_breakdown?.high ?? 0, color: '#f59e0b' },
              { label: 'Clean', value: Math.max(0, (auditResult.records_audited ?? 0) - (auditResult.flagged_count ?? 0)), color: '#00FF85' },
          ]
        : [];

    const govScore = (() => {
        const parts: number[] = [];
        if (budgetResult?.budget_efficiency_gain_pct) parts.push(Math.min(1, budgetResult.budget_efficiency_gain_pct / 30));
        if (auditResult?.corruption_risk_index !== undefined) parts.push(1 - auditResult.corruption_risk_index);
        if (urbanResult?.urban_efficiency_score) parts.push(urbanResult.urban_efficiency_score / 100);
        if (emergencyResult?.response_efficiency_score) parts.push(emergencyResult.response_efficiency_score / 100);
        if (parts.length === 0) return 0;
        return parts.reduce((s, v) => s + v, 0) / parts.length;
    })();

    const hasAny = budgetResult ?? auditResult ?? urbanResult ?? emergencyResult;

    if (!hasAny) {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '4rem 0', gap: '0.75rem', textAlign: 'center' }}>
                <BarChart2 size={40} style={{ color: 'var(--text-dim)' }} />
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>No data yet</p>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Run computations in the Budget, Audit, Urban or Emergency tabs to see analytics here.</p>
            </div>
        );
    }

    return (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
            {donutSegments.length > 0 && (
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Budget Allocation by Department</p>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
                        <DonutChart
                            segments={donutSegments}
                            size={100}
                            centerValue={`$${(budgetResult?.total_budget ?? 0).toFixed(0)}M`}
                            centerLabel="total"
                        />
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem', flex: 1 }}>
                            {donutSegments.map(s => (
                                <div key={s.label} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                                    <span style={{ width: '0.625rem', height: '0.625rem', borderRadius: '50%', flexShrink: 0, background: s.color }} />
                                    <span style={{ color: 'var(--text-dim)', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.label}</span>
                                    <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>${s.value.toFixed(1)}M</span>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}

            {auditBars.length > 0 && (
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Audit Risk Distribution</p>
                    <BarChart data={auditBars} height={100} accentColor={ACCENT} />
                    <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><span style={{ width: '0.625rem', height: '0.625rem', background: '#ef4444', display: 'inline-block' }} />High risk</span>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><span style={{ width: '0.625rem', height: '0.625rem', background: '#f59e0b', display: 'inline-block' }} />Anomalies</span>
                        <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem' }}><span style={{ width: '0.625rem', height: '0.625rem', background: '#00FF85', display: 'inline-block' }} />Clean</span>
                    </div>
                </div>
            )}

            {historyEfficiencyScores.length >= 2 && (
                <div style={panelStyle}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Efficiency Score Trend</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>From computation history</p>
                    <SparkLine values={historyEfficiencyScores} width={320} height={48} color={ACCENT} showDots />
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                        <span>oldest</span>
                        <span style={{ color: ACCENT, fontWeight: 700 }}>
                            latest: {historyEfficiencyScores[historyEfficiencyScores.length - 1]?.toFixed(1)}%
                        </span>
                    </div>
                </div>
            )}

            <div style={{ ...panelStyle, alignItems: 'center' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', alignSelf: 'flex-start' }}>Overall Governance Score</p>
                <GaugeArc value={govScore} label="governance" color={ACCENT} size={140} />
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center' }}>
                    {budgetResult && <span>Budget eff. {budgetResult.budget_efficiency_gain_pct?.toFixed(1)}%</span>}
                    {auditResult && <span>Corruption risk {((auditResult.corruption_risk_index ?? 0) * 100).toFixed(1)}%</span>}
                    {urbanResult && <span>Urban eff. {urbanResult.urban_efficiency_score?.toFixed(1)}%</span>}
                    {emergencyResult && <span>Emergency eff. {emergencyResult.response_efficiency_score?.toFixed(0)}%</span>}
                </div>
            </div>
        </div>
    );
}

// ─── Main page component ──────────────────────────────────────────────────────

export default function GovernmentPage() {
    const [nDepts, setNDepts] = useState(20);
    const [totalBudget, setTotalBudget] = useState(500);
    const [budgetQubits, setBudgetQubits] = useState(512);

    const [nContracts, setNContracts] = useState(500);
    const [auditQubits, setAuditQubits] = useState(512);

    const [nDistricts, setNDistricts] = useState(10);
    const [population, setPopulation] = useState(500000);
    const [urbanQubits, setUrbanQubits] = useState(512);

    const [nIncidents, setNIncidents] = useState(50);
    const [nUnits, setNUnits] = useState(20);
    const [emergencyQubits, setEmergencyQubits] = useState(512);

    // Tax gap state
    const [nSectors, setNSectors] = useState(8);
    const [totalGdp, setTotalGdp] = useState(150.0);
    const [taxSystem, setTaxSystem] = useState('mixed');

    // Compliance state
    const [agencyName, setAgencyName] = useState('Ministry of Finance');
    const [jurisdiction, setJurisdiction] = useState('EU');
    const [agencyType, setAgencyType] = useState('finance');
    const [complianceLevel, setComplianceLevel] = useState(3);

    // Debt portfolio state
    const [nBonds, setNBonds] = useState(10);
    const [gdpB, setGdpB] = useState(200.0);
    const [creditRating, setCreditRating] = useState('BB');
    const [riskFreeRate, setRiskFreeRate] = useState(5.0);

    // RIA state
    const [regulationTitle, setRegulationTitle] = useState('Digital Markets Regulation');
    const [regulationType, setRegulationType] = useState('digital');
    const [nImpacts, setNImpacts] = useState(5);
    const [timelineYears, setTimelineYears] = useState(5);
    const [discountRate, setDiscountRate] = useState(5.0);
    const [aiAffected, setAiAffected] = useState(false);

    // KPI state
    const [nAgencies, setNAgencies] = useState(8);
    const [kpiCountry, setKpiCountry] = useState('Ukraine');
    const [egdiTarget, setEgdiTarget] = useState(0.75);

    // Procurement state
    const [nTenders, setNTenders] = useState(10);
    const [procAuthority, setProcAuthority] = useState('Ministry of Finance');
    const [procContractType, setProcContractType] = useState('services');

    const budgetPipeline = usePipeline<BudgetResult>();
    const auditPipeline = usePipeline<AuditResult>();
    const urbanPipeline = usePipeline<UrbanResult>();
    const emergencyPipeline = usePipeline<EmergencyResult>();
    const taxPipeline = usePipeline<TaxResult>();
    const compliancePipeline = usePipeline<ComplianceResult>();
    const debtPipeline = usePipeline<DebtResult>();
    const riaPipeline = usePipeline<RIAResult>();
    const kpiPipeline = usePipeline<KPIResult>();
    const procurementPipeline = usePipeline<ProcurementResult>();

    const history = useHistory('government');

    async function handleBudget() {
        const deptNames = ['Defense','Education','Health','Transport','Energy','Agriculture','Justice','Finance','Culture','Environment',
            'Science','Housing','Labor','Trade','Interior','Foreign Affairs','Social','Sport','IT','Tourism'];
        const departments = Array.from({ length: nDepts }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            const base = (totalBudget / nDepts) * (0.5 + (h % 100) / 100);
            return {
                department: deptNames[i % deptNames.length] + (i >= deptNames.length ? ` ${Math.floor(i / deptNames.length) + 1}` : ''),
                current_allocation: parseFloat(base.toFixed(2)),
                min_required: parseFloat((base * 0.4).toFixed(2)),
                priority_score: parseFloat((1 + (h % 90) / 10).toFixed(1)),
                efficiency_score: parseFloat((1 + (h % 90) / 10).toFixed(1)),
            };
        });
        await budgetPipeline.run(
            () => apiClient.post('/government/budget', {
                departments,
                total_budget: totalBudget,
                fiscal_year: '2026',
                optimization_target: 'balanced',
            }).then(r => r.data as BudgetResult),
            { taskType: 'government_budget', module: 'government', operation: 'budget', params: { n_departments: nDepts } },
        );
        const r = budgetPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'budget',
                label: `Budget: ${nDepts} departments / $${totalBudget}M → eff. ${r.budget_efficiency_gain_pct?.toFixed(1)}%`,
                params: { n_departments: nDepts, total_budget: totalBudget },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? budgetQubits,
                compute_ms: r.computation_time_ms,
                verified: !!budgetPipeline.state.result?.verify?.verified,
                cert_id: budgetPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleAudit() {
        const categories = ['Goods', 'Services', 'Construction', 'IT', 'Other'] as const;
        const suppliers = ['SupplierAlpha','SupplierBeta','SupplierGamma','SupplierDelta','SupplierEpsilon'];
        const deptNames = ['Defense','Health','Education','Transport','Energy'];
        const records = Array.from({ length: nContracts }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                contract_id: `CTR-${String(i + 1).padStart(6, '0')}`,
                supplier: suppliers[i % suppliers.length],
                amount: 100000 + h * 500,
                department: deptNames[i % deptNames.length],
                category: categories[h % categories.length],
                num_bidders: 1 + (h % 10),
                days_to_award: 1 + (h % 90),
                single_source: h % 7 === 0,
                price_vs_market_pct: parseFloat((-10 + (h % 60)).toFixed(1)),
            };
        });
        await auditPipeline.run(
            () => apiClient.post('/government/audit', {
                records,
                sensitivity: 'balanced',
                fiscal_period: '2026-Q1',
            }).then(r => r.data as AuditResult),
            { taskType: 'government_audit', module: 'government', operation: 'audit', params: { n_records: nContracts } },
        );
        const r = auditPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'audit',
                label: `Audit: ${r.records_audited} records — ${r.flagged_count} flagged`,
                params: { n_contracts: nContracts },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? auditQubits,
                compute_ms: r.computation_time_ms,
                verified: !!auditPipeline.state.result?.verify?.verified,
                cert_id: auditPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleUrban() {
        const nodeTypes = ['hospital', 'school', 'police', 'transport', 'utility', 'park'] as const;
        const nodes = Array.from({ length: nDistricts }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                node_id: `NODE-${String(i + 1).padStart(4, '0')}`,
                node_type: nodeTypes[i % nodeTypes.length],
                lat: parseFloat((46.5 + (h % 1000) * 0.001 - 0.5).toFixed(5)),
                lon: parseFloat((30.7 + (h % 1000) * 0.001 - 0.5).toFixed(5)),
                capacity: 100 + (h % 5000),
                current_load_pct: parseFloat((20 + (h % 150)).toFixed(1)),
                condition_score: parseFloat((1 + (h % 90) / 10).toFixed(1)),
            };
        });
        await urbanPipeline.run(
            () => apiClient.post('/government/urban', {
                nodes,
                population,
                optimization_goals: ['accessibility', 'load_balance', 'maintenance'],
                budget_available_m: Math.round(totalBudget * 0.1),
            }).then(r => r.data as UrbanResult),
            { taskType: 'government_urban', module: 'government', operation: 'urban', params: { n_nodes: nDistricts } },
        );
        const r = urbanPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'urban',
                label: `Urban: ${r.nodes_analyzed} nodes / ${(population / 1000).toFixed(0)}K pop → eff. ${r.urban_efficiency_score?.toFixed(1)}`,
                params: { n_districts: nDistricts, population },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? urbanQubits,
                compute_ms: r.computation_time_ms,
                verified: !!urbanPipeline.state.result?.verify?.verified,
                cert_id: urbanPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleEmergency() {
        const unitTypes = ['ambulance', 'fire', 'police', 'rescue', 'hazmat'] as const;
        const incidentTypes = ['fire', 'medical', 'crime', 'disaster', 'hazmat'] as const;
        const units = Array.from({ length: nUnits }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                unit_id: `UNIT-${String(i + 1).padStart(4, '0')}`,
                unit_type: unitTypes[i % unitTypes.length],
                lat: parseFloat((46.4 + (h % 1000) * 0.001).toFixed(5)),
                lon: parseFloat((30.6 + (h % 1000) * 0.001).toFixed(5)),
                status: 'available',
                response_time_min: parseFloat((2 + (h % 15)).toFixed(1)),
            };
        });
        const incidents = Array.from({ length: nIncidents }, (_, i) => {
            const h = ((i * 1664525 + 1013904223) >>> 0) % 65536;
            return {
                incident_id: `INC-${String(i + 1).padStart(5, '0')}`,
                incident_type: incidentTypes[h % incidentTypes.length],
                severity: 1 + (h % 5),
                lat: parseFloat((46.3 + (h % 1000) * 0.001).toFixed(5)),
                lon: parseFloat((30.5 + (h % 1000) * 0.001).toFixed(5)),
                people_affected: 1 + (h % 500),
                reported_at_unix: Math.floor(Date.now() / 1000) - i * 120,
            };
        });
        await emergencyPipeline.run(
            () => apiClient.post('/government/emergency', {
                units,
                incidents,
                region: 'Kyiv Oblast',
            }).then(r => r.data as EmergencyResult),
            { taskType: 'government_emergency', module: 'government', operation: 'emergency', params: { n_incidents: nIncidents, n_units: nUnits } },
        );
        const r = emergencyPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'emergency',
                label: `Emergency: ${r.incidents_count} incidents / ${r.units_count} units → ${r.response_efficiency_score?.toFixed(1)}% eff.`,
                params: { n_incidents: nIncidents, n_units: nUnits },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? emergencyQubits,
                compute_ms: r.computation_time_ms,
                verified: !!emergencyPipeline.state.result?.verify?.verified,
                cert_id: emergencyPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleTax() {
        const sectorNames = [
            'Corporate SME', 'VAT Retail', 'Income — PAYE', 'Real Estate',
            'Financial Services', 'Agriculture', 'Import/Export', 'Digital Services',
            'Energy & Utilities', 'Manufacturing',
        ];
        const sectors = Array.from({ length: nSectors }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                sector_name: sectorNames[i % sectorNames.length],
                expected_tax_rate_pct: parseFloat((12 + (h % 25)).toFixed(1)),
                actual_collection_rate_pct: parseFloat((50 + (h % 45)).toFixed(1)),
                num_taxpayers: 10_000 + (h % 500_000),
                avg_income_usd: 30_000 + (h % 470_000),
            };
        });
        await taxPipeline.run(
            () => apiClient.post('/government/tax', {
                sectors,
                total_gdp_b: totalGdp,
                tax_system: taxSystem,
                fiscal_year: '2026',
            }).then(r => r.data as TaxResult),
            { taskType: 'government_tax', module: 'government', operation: 'tax', params: { n_sectors: nSectors } },
        );
        const r = taxPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'tax',
                label: `Tax Gap: ${r.sectors_analyzed} sectors — gap ${r.tax_gap_pct?.toFixed(1)}% / $${r.tax_gap_b?.toFixed(2)}B`,
                params: { n_sectors: nSectors, gdp_b: totalGdp },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? nSectors * 4,
                compute_ms: r.computation_time_ms,
                verified: !!taxPipeline.state.result?.verify?.verified,
                cert_id: taxPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleCompliance() {
        // Map complianceLevel (1=poor → 5=excellent) to realistic check parameters
        const levelMap: Record<number, { has_policy: boolean; audit_days: number; audit_score: number; training: number; incidents: number }> = {
            1: { has_policy: false, audit_days: 730, audit_score: 10, training: 10, incidents: 8 },
            2: { has_policy: true,  audit_days: 400, audit_score: 40, training: 40, incidents: 4 },
            3: { has_policy: true,  audit_days: 180, audit_score: 65, training: 65, incidents: 2 },
            4: { has_policy: true,  audit_days: 90,  audit_score: 80, training: 80, incidents: 1 },
            5: { has_policy: true,  audit_days: 15,  audit_score: 95, training: 95, incidents: 0 },
        };
        const lvl = levelMap[complianceLevel] ?? levelMap[3];
        const domains = ['gdpr', 'aml', 'iso27001', 'ai_act', 'nist', 'stanag'];
        const checks = domains.map((d, i) => ({
            domain: d,
            has_policy: lvl.has_policy,
            last_audit_days_ago: lvl.audit_days + (i * 15),
            audit_score_0_100: Math.max(0, lvl.audit_score - i * 3),
            staff_trained_pct: Math.max(0, lvl.training - i * 2),
            incidents_last_year: i === 0 ? lvl.incidents : Math.max(0, lvl.incidents - 1),
        }));
        await compliancePipeline.run(
            () => apiClient.post('/government/compliance', {
                agency_name: agencyName || 'Government Agency',
                checks,
                jurisdiction,
                agency_type: agencyType,
            }).then(r => r.data as ComplianceResult),
            { taskType: 'government_compliance', module: 'government', operation: 'compliance',
              params: { n_checks: checks.length } },
        );
        const r = compliancePipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'compliance',
                label: `Compliance: ${r.agency_name} — ${r.overall_compliance_score?.toFixed(1)}% (${r.certification_status})`,
                params: { jurisdiction, agency_type: agencyType },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? 30,
                compute_ms: r.computation_time_ms,
                verified: !!compliancePipeline.state.result?.verify?.verified,
                cert_id: compliancePipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleDebt() {
        const currencies = ['USD', 'EUR', 'UAH', 'GBP'];
        const holderTypes = ['domestic', 'foreign', 'IMF', 'World_Bank', 'bilateral', 'central_bank'] as const;
        const bonds = Array.from({ length: nBonds }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                bond_id: `BOND-${String(i + 1).padStart(4, '0')}`,
                face_value_m: parseFloat((100 + (h % 9900)).toFixed(1)),
                maturity_years: parseFloat((0.5 + (h % 290) / 10).toFixed(1)),
                coupon_rate_pct: parseFloat((1 + (h % 120) / 10).toFixed(2)),
                currency: currencies[h % currencies.length],
                holder_type: holderTypes[h % holderTypes.length],
            };
        });
        await debtPipeline.run(
            () => apiClient.post('/government/debt', {
                bonds,
                gdp_b: gdpB,
                risk_free_rate_pct: riskFreeRate,
                credit_rating: creditRating,
            }).then(r => r.data as DebtResult),
            { taskType: 'government_debt', module: 'government', operation: 'debt', params: { n_bonds: nBonds } },
        );
        const r = debtPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'debt',
                label: `Debt: ${r.bonds_analyzed} bonds — Debt/GDP ${r.debt_gdp_ratio_pct?.toFixed(1)}% (${r.risk_level})`,
                params: { n_bonds: nBonds, gdp_b: gdpB },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? nBonds * 4,
                compute_ms: r.computation_time_ms,
                verified: !!debtPipeline.state.result?.verify?.verified,
                cert_id: debtPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleRia() {
        const sectorList = ['Technology', 'Finance', 'Healthcare', 'Manufacturing', 'Agriculture', 'Transport', 'Education', 'Energy', 'Retail', 'Real Estate', 'Telecoms', 'Insurance', 'Legal', 'Media', 'Construction'];
        const impacts = Array.from({ length: nImpacts }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                sector: sectorList[i % sectorList.length],
                affected_entities: 100 + (h % 9900),
                compliance_cost_m: parseFloat((0.5 + (h % 200) / 10).toFixed(2)),
                benefit_estimate_m: parseFloat((1.0 + (h % 300) / 10).toFixed(2)),
            };
        });
        await riaPipeline.run(
            () => apiClient.post('/government/ria', {
                regulation_title: regulationTitle || 'Digital Markets Regulation',
                impacts,
                regulation_type: regulationType,
                timeline_years: timelineYears,
                discount_rate_pct: discountRate,
                ai_systems_affected: aiAffected,
            }).then(r => r.data as RIAResult),
            { taskType: 'government_ria', module: 'government', operation: 'ria', params: { n_impacts: nImpacts } },
        );
        const r = riaPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'ria',
                label: `RIA: ${r.regulation_title} — BCR ${r.benefit_cost_ratio?.toFixed(2)} (${r.implementation_risk})`,
                params: { n_impacts: nImpacts, regulation_type: regulationType },
                result: r as unknown as Record<string, unknown>,
                amplitude: r.precision_proof?.amplitude,
                certainty: r.precision_proof?.certainty ? parseFloat(r.precision_proof.certainty) : undefined,
                engine: r.quantum_engine,
                qubits: r.qubits_used ?? nImpacts * 3,
                compute_ms: r.computation_time_ms,
                verified: !!riaPipeline.state.result?.verify?.verified,
                cert_id: riaPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleKPI() {
        const cofogCodes = ['01','02','03','04','05','06','07','08','09','10'];
        const agencyNames = ['Ministry of Finance','Ministry of Health','Ministry of Education','Ministry of Defence',
            'Ministry of Transport','Ministry of Agriculture','Ministry of Justice','Ministry of Interior',
            'Ministry of Culture','Ministry of Environment'];
        const agencies = Array.from({ length: nAgencies }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            return {
                agency_name: agencyNames[i % agencyNames.length],
                cofog_code: cofogCodes[i % cofogCodes.length],
                budget_allocated_m: 100 + (h % 900),
                budget_spent_m: 80 + (h % 700),
                staff_count: 200 + (h % 4800),
                services_count: 20 + (h % 180),
                services_digital_pct: 20 + (h % 80),
                avg_processing_days: 1 + (h % 29),
                citizen_satisfaction_0_100: 40 + (h % 55),
                open_data_score_0_100: 10 + (h % 80),
            };
        });
        await kpiPipeline.run(
            () => apiClient.post('/government/kpi', {
                agencies,
                country: kpiCountry,
                fiscal_year: '2026',
                benchmark_egdi_target: egdiTarget,
            }).then(r => r.data as KPIResult),
            { taskType: 'government_kpi', module: 'government', operation: 'kpi', params: { n_agencies: nAgencies } },
        );
        const r = kpiPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'kpi',
                label: `KPI: ${r.agencies_analyzed} agencies — DEA ${r.avg_dea_efficiency?.toFixed(3)}, EGDI ${r.avg_egdi_index?.toFixed(3)}`,
                params: { n_agencies: nAgencies, country: kpiCountry },
                result: r as unknown as Record<string, unknown>,
                engine: r.quantum_engine,
                qubits: r.qubits_used,
                compute_ms: r.computation_time_ms,
                verified: !!kpiPipeline.state.result?.verify?.verified,
                cert_id: kpiPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    async function handleProcurement() {
        const contractTypes = ['services', 'works', 'supplies', 'light_services'] as const;
        const authorityTypes = ['central', 'subcentral'] as const;
        const tenders = Array.from({ length: nTenders }, (_, i) => {
            const h = ((i * 2654435761) >>> 0) % 65536;
            const value = 50_000 + (h % 5_500_000);
            const above = value >= 143_000;
            return {
                tender_id: `TND-2026-${String(i + 1).padStart(4, '0')}`,
                contract_value_eur: value,
                contract_type: procContractType,
                authority_type: authorityTypes[i % 2],
                num_tenderers: 1 + (h % 7),
                award_duration_days: 25 + (h % 60),
                standstill_days: above ? (h % 3 === 0 ? 8 : 10) : 0,
                sole_source: h % 7 === 0,
                ojeu_published: above && h % 5 !== 0,
                price_score: 40 + (h % 55),
                quality_score: 45 + (h % 50),
                technical_score: 50 + (h % 45),
                environmental_score: 10 + (h % 60),
                social_score: 5 + (h % 45),
                lifecycle_cost_score: 20 + (h % 50),
            };
        });
        await procurementPipeline.run(
            () => apiClient.post('/government/procurement', {
                tenders,
                authority_name: procAuthority,
                currency_rate_to_eur: 1.0,
                meat_weights: { price_pct: 40, quality_pct: 30, technical_pct: 20, environmental_pct: 5, social_pct: 3, lifecycle_pct: 2 },
                fiscal_year: '2026',
            }).then(r => r.data as ProcurementResult),
            { taskType: 'government_procurement', module: 'government', operation: 'procurement', params: { n_tenders: nTenders } },
        );
        const r = procurementPipeline.state.result?.compute;
        if (r) {
            await history.save({
                operation: 'procurement',
                label: `Procurement: ${r.tenders_analyzed} tenders — compliance ${r.compliance_rate_pct?.toFixed(1)}%, MEAT ${r.avg_meat_score?.toFixed(1)}`,
                params: { n_tenders: nTenders, authority: procAuthority },
                result: r as unknown as Record<string, unknown>,
                engine: r.quantum_engine,
                qubits: r.qubits_used,
                compute_ms: r.computation_time_ms,
                verified: !!procurementPipeline.state.result?.verify?.verified,
                cert_id: procurementPipeline.state.result?.verify?.certificate_id ?? undefined,
            });
        }
    }

    function applyTemplate(op: string, params: Record<string, number | string>) {
        if (op === 'budget') {
            if (params.nDepts !== undefined) setNDepts(Number(params.nDepts));
            if (params.totalBudget !== undefined) setTotalBudget(Number(params.totalBudget));
            if (params.budgetQubits !== undefined) setBudgetQubits(Number(params.budgetQubits));
        } else if (op === 'audit') {
            if (params.nContracts !== undefined) setNContracts(Number(params.nContracts));
            if (params.auditQubits !== undefined) setAuditQubits(Number(params.auditQubits));
        } else if (op === 'urban') {
            if (params.nDistricts !== undefined) setNDistricts(Number(params.nDistricts));
            if (params.population !== undefined) setPopulation(Number(params.population));
            if (params.urbanQubits !== undefined) setUrbanQubits(Number(params.urbanQubits));
        } else if (op === 'emergency') {
            if (params.nIncidents !== undefined) setNIncidents(Number(params.nIncidents));
            if (params.nUnits !== undefined) setNUnits(Number(params.nUnits));
            if (params.emergencyQubits !== undefined) setEmergencyQubits(Number(params.emergencyQubits));
        } else if (op === 'tax') {
            if (params.nSectors !== undefined) setNSectors(Number(params.nSectors));
            if (params.totalGdp !== undefined) setTotalGdp(Number(params.totalGdp));
            if (params.taxSystem !== undefined) setTaxSystem(String(params.taxSystem));
        } else if (op === 'compliance') {
            if (params.complianceLevel !== undefined) setComplianceLevel(Number(params.complianceLevel));
            if (params.jurisdiction !== undefined) setJurisdiction(String(params.jurisdiction));
            if (params.agencyType !== undefined) setAgencyType(String(params.agencyType));
        } else if (op === 'debt') {
            if (params.nBonds !== undefined) setNBonds(Number(params.nBonds));
            if (params.gdpB !== undefined) setGdpB(Number(params.gdpB));
            if (params.creditRating !== undefined) setCreditRating(String(params.creditRating));
            if (params.riskFreeRate !== undefined) setRiskFreeRate(Number(params.riskFreeRate));
        } else if (op === 'ria') {
            if (params.regulationTitle !== undefined) setRegulationTitle(String(params.regulationTitle));
            if (params.regulationType !== undefined) setRegulationType(String(params.regulationType));
            if (params.nImpacts !== undefined) setNImpacts(Number(params.nImpacts));
            if (params.timelineYears !== undefined) setTimelineYears(Number(params.timelineYears));
            if (params.discountRate !== undefined) setDiscountRate(Number(params.discountRate));
        } else if (op === 'kpi') {
            if (params.nAgencies !== undefined) setNAgencies(Number(params.nAgencies));
            if (params.country !== undefined) setKpiCountry(String(params.country));
            if (params.egdiTarget !== undefined) setEgdiTarget(Number(params.egdiTarget));
        } else if (op === 'procurement') {
            if (params.nTenders !== undefined) setNTenders(Number(params.nTenders));
            if (params.authority !== undefined) setProcAuthority(String(params.authority));
            if (params.contractType !== undefined) setProcContractType(String(params.contractType));
        }
    }

    function exportJSON(data: unknown, prefix: string) {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${prefix}-${Date.now()}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
    }

    const historyEfficiencyScores = history.items
        .filter(it => it.operation === 'budget' && it.amplitude !== null)
        .slice(0, 20)
        .reverse()
        .map(it => (it.amplitude ?? 0) * 100);

    const budgetResult = budgetPipeline.state.result?.compute;
    const auditResult = auditPipeline.state.result?.compute;
    const urbanResult = urbanPipeline.state.result?.compute;
    const emergencyResult = emergencyPipeline.state.result?.compute;
    const taxResult = taxPipeline.state.result?.compute;
    const complianceResult = compliancePipeline.state.result?.compute;
    const debtResult = debtPipeline.state.result?.compute;
    const riaResult = riaPipeline.state.result?.compute;
    const kpiResult = kpiPipeline.state.result?.compute;
    const procurementResult = procurementPipeline.state.result?.compute;

    const tabs: TabDef[] = [
        {
            id: 'budget',
            label: 'Budget Optimization',
            icon: <BarChart2 size={14} />,
            content: (
                <BudgetTab
                    nDepts={nDepts} setNDepts={setNDepts}
                    totalBudget={totalBudget} setTotalBudget={setTotalBudget}
                    budgetQubits={budgetQubits} setBudgetQubits={setBudgetQubits}
                    pipeline={budgetPipeline}
                    onExport={() => {
                        void handleBudget();
                        if (budgetResult) exportJSON(budgetResult, 'budget');
                    }}
                />
            ),
        },
        {
            id: 'audit',
            label: 'Procurement Audit',
            icon: <ShieldCheck size={14} />,
            content: (
                <AuditTab
                    nContracts={nContracts} setNContracts={setNContracts}
                    auditQubits={auditQubits} setAuditQubits={setAuditQubits}
                    pipeline={auditPipeline}
                    onExport={() => {
                        void handleAudit();
                        if (auditResult) exportJSON(auditResult, 'audit');
                    }}
                />
            ),
        },
        {
            id: 'urban',
            label: 'Urban Planning',
            icon: <MapPin size={14} />,
            content: (
                <UrbanTab
                    nDistricts={nDistricts} setNDistricts={setNDistricts}
                    population={population} setPopulation={setPopulation}
                    urbanQubits={urbanQubits} setUrbanQubits={setUrbanQubits}
                    pipeline={urbanPipeline}
                    onExport={() => {
                        void handleUrban();
                        if (urbanResult) exportJSON(urbanResult, 'urban');
                    }}
                />
            ),
        },
        {
            id: 'emergency',
            label: 'Emergency Dispatch',
            icon: <Siren size={14} />,
            content: (
                <EmergencyTab
                    nIncidents={nIncidents} setNIncidents={setNIncidents}
                    nUnits={nUnits} setNUnits={setNUnits}
                    emergencyQubits={emergencyQubits} setEmergencyQubits={setEmergencyQubits}
                    pipeline={emergencyPipeline}
                    onExport={() => {
                        void handleEmergency();
                        if (emergencyResult) exportJSON(emergencyResult, 'emergency');
                    }}
                />
            ),
        },
        {
            id: 'tax',
            label: 'Tax Gap',
            icon: <Coins size={14} />,
            content: (
                <TaxTab
                    nSectors={nSectors} setNSectors={setNSectors}
                    totalGdp={totalGdp} setTotalGdp={setTotalGdp}
                    taxSystem={taxSystem} setTaxSystem={setTaxSystem}
                    pipeline={taxPipeline}
                    onRun={() => { void handleTax(); }}
                    onExport={() => {
                        const r = taxPipeline.state.result?.compute;
                        if (r) exportJSON(r, 'tax-gap');
                    }}
                />
            ),
        },
        {
            id: 'compliance',
            label: 'Compliance',
            icon: <ClipboardCheck size={14} />,
            content: (
                <ComplianceTab
                    agencyName={agencyName} setAgencyName={setAgencyName}
                    jurisdiction={jurisdiction} setJurisdiction={setJurisdiction}
                    agencyType={agencyType} setAgencyType={setAgencyType}
                    complianceLevel={complianceLevel} setComplianceLevel={setComplianceLevel}
                    pipeline={compliancePipeline}
                    onRun={() => { void handleCompliance(); }}
                    onExport={() => {
                        const r = compliancePipeline.state.result?.compute;
                        if (r) exportJSON(r, 'compliance');
                    }}
                />
            ),
        },
        {
            id: 'debt',
            label: 'Debt Portfolio',
            icon: <Landmark size={14} />,
            content: (
                <DebtTab
                    nBonds={nBonds} setNBonds={setNBonds}
                    gdpB={gdpB} setGdpB={setGdpB}
                    creditRating={creditRating} setCreditRating={setCreditRating}
                    riskFreeRate={riskFreeRate} setRiskFreeRate={setRiskFreeRate}
                    pipeline={debtPipeline}
                    onRun={() => { void handleDebt(); }}
                    onExport={() => { if (debtResult) exportJSON(debtResult, 'debt-portfolio'); }}
                />
            ),
        },
        {
            id: 'ria',
            label: 'Reg. Impact',
            icon: <Scale size={14} />,
            content: (
                <RIATab
                    regulationTitle={regulationTitle} setRegulationTitle={setRegulationTitle}
                    regulationType={regulationType} setRegulationType={setRegulationType}
                    nImpacts={nImpacts} setNImpacts={setNImpacts}
                    timelineYears={timelineYears} setTimelineYears={setTimelineYears}
                    discountRate={discountRate} setDiscountRate={setDiscountRate}
                    aiAffected={aiAffected} setAiAffected={setAiAffected}
                    pipeline={riaPipeline}
                    onRun={() => { void handleRia(); }}
                    onExport={() => { if (riaResult) exportJSON(riaResult, 'ria'); }}
                />
            ),
        },
        {
            id: 'kpi',
            label: 'KPI Dashboard',
            icon: <Activity size={14} />,
            content: (
                <KPITab
                    nAgencies={nAgencies} setNAgencies={setNAgencies}
                    kpiCountry={kpiCountry} setKpiCountry={setKpiCountry}
                    egdiTarget={egdiTarget} setEgdiTarget={setEgdiTarget}
                    pipeline={kpiPipeline}
                    onRun={() => { void handleKPI(); }}
                    onExport={() => { if (kpiResult) exportJSON(kpiResult, 'kpi-dashboard'); }}
                />
            ),
        },
        {
            id: 'procurement',
            label: 'EU Procurement',
            icon: <ShoppingCart size={14} />,
            content: (
                <ProcurementTab
                    nTenders={nTenders} setNTenders={setNTenders}
                    procAuthority={procAuthority} setProcAuthority={setProcAuthority}
                    procContractType={procContractType} setProcContractType={setProcContractType}
                    pipeline={procurementPipeline}
                    onRun={() => { void handleProcurement(); }}
                    onExport={() => { if (procurementResult) exportJSON(procurementResult, 'procurement'); }}
                />
            ),
        },
        {
            id: 'templates',
            label: 'Quick Templates',
            icon: <FileText size={14} />,
            content: <TemplatesTab onApply={applyTemplate} />,
        },
        {
            id: 'analytics',
            label: 'Analytics',
            icon: <TrendingUp size={14} />,
            content: (
                <AnalyticsTab
                    budgetResult={budgetResult}
                    auditResult={auditResult}
                    urbanResult={urbanResult}
                    emergencyResult={emergencyResult}
                    historyEfficiencyScores={historyEfficiencyScores}
                />
            ),
        },
    ];

    return (
        <ModuleLayout
            title="Government Analytics"
            subtitle="Budget · Audit · Urban · Emergency · Tax · Compliance · Debt · RIA · KPI · Procurement"
            accentColor="indigo"
            icon={<Building2 size={20} />}
            badge="COFOG · DEA · EGDI · EU Dir. 2014/24 · MEAT · v4.0"
            stats={[
                {
                    label: 'Budget efficiency',
                    value: budgetResult ? `${budgetResult.budget_efficiency_gain_pct?.toFixed(1) ?? '—'}%` : '—',
                },
                {
                    label: 'Audit findings',
                    value: auditResult ? `${auditResult.flagged_count ?? 0}` : '—',
                },
                {
                    label: 'Tax gap',
                    value: taxResult ? `${taxResult.tax_gap_pct?.toFixed(1) ?? '—'}%` : '—',
                },
                {
                    label: 'Compliance score',
                    value: complianceResult
                        ? `${complianceResult.overall_compliance_score?.toFixed(1) ?? '—'}%`
                        : '—',
                },
            ]}
            historyModule="government"
            tabs={tabs}
        >
            <CompetitiveEdge />
        </ModuleLayout>
    );
}
