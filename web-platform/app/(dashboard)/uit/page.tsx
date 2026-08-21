'use client';

import React, { useState, useEffect } from 'react';
import {
  Layers, FlaskConical, Gauge, BookOpen, Loader2,
  CheckCircle2, ShieldCheck, Atom, BarChart3, Zap,
  AlertCircle, Download, ChevronDown,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline, isPipelineRunning } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';
import type { TabDef } from '@/components/module/ModuleLayout';

// ── Types ─────────────────────────────────────────────────────────────────────

interface SynthesisResult {
  synthesis_id: string;
  domain: string;
  target_type: string;
  target_value: number;
  status: 'CONVERGED' | 'MAX_ITER_REACHED';
  synthesized_parameters: Record<string, number>;
  achieved_value: number;
  epsilon_final: number;
  p_success: number;
  iterations: number;
  amplitude: number;
  engine: string;
  precision_proof: { proof_hash: string; value: number };
  certificate: {
    certificate_id: string;
    compliance_standards: string[];
    immutable_hash: string;
    issued_at: string;
  } | null;
  stage_times_ms: Record<string, number>;
  total_time_ms: number;
  brute_force_search_space: string;
  breakthrough_note: string;
  // Pipeline-compatible fields
  qubits_used?: number;
  quantum_engine?: string;
  computation_time_ms?: number;
  precision_proof_pipeline?: { amplitude?: number; certainty?: string };
}

interface BenchmarkResult {
  domain: string;
  target_type: string;
  target_value: number;
  achieved_value: number;
  epsilon_final: number;
  converged: boolean;
  iterations: number;
  amplitude_ms: number;
  synthesis_ms: number;
  p_success: number;
  engine: string;
}

interface BenchmarkResponse {
  benchmark_results: BenchmarkResult[];
  o1_amplitude_proof: { min_ms: number; max_ms: number; ratio: number; verdict: string };
  total_benchmark_ms: number;
  uit_equation: string;
  what_we_have_they_dont: string[];
}

// ── Domain & Target Config ────────────────────────────────────────────────────

const DOMAINS = ['pharma', 'materials', 'chemical', 'defense', 'energy'] as const;
type Domain = typeof DOMAINS[number];

const TARGET_TYPES: Record<Domain, { id: string; label: string; unit: string; default: number; min: number; max: number }[]> = {
  pharma: [
    { id: 'binding_affinity_kcal_mol', label: 'Binding Affinity',      unit: 'kcal/mol', default: -10.0, min: -15,   max: -4 },
    { id: 'solubility_mg_l',           label: 'Solubility',            unit: 'mg/L',     default: 100.0, min: 0.1,   max: 10000 },
    { id: 'oral_bioavailability',       label: 'Oral Bioavailability',  unit: '[0–1]',    default: 0.7,   min: 0,     max: 1 },
  ],
  materials: [
    { id: 'tensile_strength_mpa',       label: 'Tensile Strength',      unit: 'MPa',      default: 800.0, min: 100,   max: 2000 },
    { id: 'hardness_hv',                label: 'Hardness',              unit: 'HV',       default: 250.0, min: 50,    max: 1000 },
    { id: 'thermal_conductivity_w_mk',  label: 'Thermal Conductivity',  unit: 'W/mK',     default: 20.0,  min: 0.1,   max: 500 },
  ],
  chemical: [
    { id: 'reaction_yield_pct',         label: 'Reaction Yield',        unit: '%',        default: 85.0,  min: 0,     max: 99.9 },
    { id: 'selectivity_pct',            label: 'Selectivity',           unit: '%',        default: 90.0,  min: 0,     max: 99.9 },
    { id: 'space_time_yield_g_l_h',     label: 'Space–Time Yield',      unit: 'g/L·h',    default: 500.0, min: 0,     max: 5000 },
  ],
  defense: [
    { id: 'rcs_reduction_db',           label: 'RCS Reduction',         unit: 'dB',       default: 30.0,  min: 0,     max: 60 },
    { id: 'thermal_reduction_pct',      label: 'Thermal Reduction',     unit: '%',        default: 60.0,  min: 0,     max: 99 },
    { id: 'acoustic_reduction_db',      label: 'Acoustic Reduction',    unit: 'dB',       default: 20.0,  min: 0,     max: 40 },
  ],
  energy: [
    { id: 'energy_density_wh_kg',       label: 'Energy Density',        unit: 'Wh/kg',    default: 250.0, min: 50,    max: 500 },
    { id: 'power_density_w_kg',         label: 'Power Density',         unit: 'W/kg',     default: 1000.0,min: 100,   max: 5000 },
    { id: 'cycle_life',                 label: 'Cycle Life',            unit: 'cycles',   default: 2000.0,min: 100,   max: 10000 },
  ],
};

const DOMAIN_META: Record<Domain, { label: string; accent: string; icon: React.ElementType; desc: string }> = {
  pharma:    { label: 'Pharma',    accent: '#10B981', icon: FlaskConical, desc: 'Drug molecule inverse design' },
  materials: { label: 'Materials', accent: '#F59E0B', icon: Layers,       desc: 'Alloy & composite synthesis' },
  chemical:  { label: 'Chemical',  accent: '#00F0FF', icon: Atom,         desc: 'Catalyst & process synthesis' },
  defense:   { label: 'Defense',   accent: '#64748B', icon: ShieldCheck,  desc: 'Stealth material synthesis' },
  energy:    { label: 'Energy',    accent: '#EAB308', icon: Zap,          desc: 'Electrode & catalyst synthesis' },
};

// ── Shared styles ─────────────────────────────────────────────────────────────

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
  border: '1px solid var(--mint)',
  color: 'var(--mint)',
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

// ── Sub-components ────────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  sub,
  highlight,
  mono,
}: {
  label: string;
  value: string | number;
  sub?: string;
  highlight?: boolean;
  mono?: boolean;
}) {
  return (
    <div
      style={{
        background: 'var(--bg-void)',
        border: `1px solid ${highlight ? 'var(--mint)' : 'var(--border)'}`,
        padding: '0.75rem',
      }}
    >
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{label}</p>
      <p
        style={{
          fontFamily: mono ? 'var(--font-mono)' : undefined,
          fontSize: '0.9rem',
          fontWeight: 700,
          color: highlight ? 'var(--mint)' : 'var(--text-primary)',
        }}
      >
        {value}
      </p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{sub}</p>}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const ok = status === 'CONVERGED';
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.35rem',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.55rem',
        border: `1px solid ${ok ? 'var(--mint)' : 'var(--amber)'}`,
        color: ok ? 'var(--mint)' : 'var(--amber)',
        padding: '0.15rem 0.5rem',
        letterSpacing: '0.06em',
        fontWeight: 700,
      }}
    >
      {ok ? <CheckCircle2 size={12} style={{ color: 'var(--mint)' }} /> : <AlertCircle size={12} style={{ color: 'var(--amber)' }} />}
      {ok ? 'Converged' : 'Max Iterations'}
    </span>
  );
}

function SynthesisResultDisplay({ result }: { result: SynthesisResult }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
        <StatCard label="Status"         value={result.status} />
        <StatCard label="Achieved Value" value={result.achieved_value?.toFixed(4)} />
        <StatCard label="ε Final"        value={result.epsilon_final?.toFixed(6)} mono />
        <StatCard label="P(success)"     value={`${(result.p_success * 100).toFixed(2)}%`} highlight />
        <StatCard label="Iterations"     value={`${result.iterations}`} />
        <StatCard label="Total Time"     value={`${result.total_time_ms?.toFixed(1)}ms`} />
      </div>

      {result.certificate && (
        <div style={{ padding: '0.75rem', background: 'rgba(0,255,133,0.06)', border: '1px solid var(--mint)' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--mint)', marginBottom: '0.25rem' }}>EU AI Act Certificate</p>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', wordBreak: 'break-all' }}>{result.certificate.certificate_id}</p>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>{result.certificate.compliance_standards?.join(', ')}</p>
        </div>
      )}

      {result.breakthrough_note && (
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', fontStyle: 'italic' }}>{result.breakthrough_note}</p>
      )}
    </div>
  );
}

function CompetitiveEdge() {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--mint)', padding: '1rem 1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <Layers size={16} style={{ color: 'var(--mint)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>vs Traditional Inverse Design (months of simulation)</span>
        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
          O(1) Synthesis
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem', textAlign: 'center' }}>
        {[
          { label: 'Speed',    ours: 'O(1) amplitude scan',  theirs: 'DFT weeks/months' },
          { label: 'Domains',  ours: '5 simultaneously',     theirs: '1 domain / tool' },
          { label: 'Certainty',ours: 'EU AI Act certified',  theirs: 'no formal proof' },
        ].map(c => (
          <div
            key={c.label}
            style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}
          >
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--mint)' }}>{c.ours}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', textDecoration: 'line-through', marginTop: '0.15rem' }}>{c.theirs}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Benchmark Tab ─────────────────────────────────────────────────────────────

function BenchmarkTabContent() {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BenchmarkResponse | null>(null);
  const [error, setError] = useState('');

  const run = async () => {
    setLoading(true);
    setError('');
    try {
      const { data } = await apiClient.post('/uit/benchmark', {
        domains: ['pharma', 'materials', 'chemical', 'defense', 'energy'],
      });
      setResult(data as BenchmarkResponse);
    } catch (e: unknown) {
      setError(
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
          'Benchmark failed',
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <button onClick={run} disabled={loading} style={loading ? btnDisabledStyle : btnStyle}>
        {loading ? (
          <><Loader2 size={16} style={{ color: 'var(--mint)' }} />Running...</>
        ) : (
          <><Gauge size={16} style={{ color: 'var(--mint)' }} />Run UIT Benchmark</>
        )}
      </button>

      {error && (
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
          {error}
        </div>
      )}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          {/* O(1) verdict */}
          <div
            style={{
              padding: '1.25rem',
              border: `1px solid ${result.o1_amplitude_proof.verdict === 'O(1) CONFIRMED' ? 'var(--mint)' : 'var(--amber)'}`,
              background: result.o1_amplitude_proof.verdict === 'O(1) CONFIRMED' ? 'rgba(0,255,133,0.06)' : 'rgba(245,158,11,0.06)',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
              <CheckCircle2 size={18} style={{ color: 'var(--mint)' }} />
              <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--mint)' }}>
                {result.o1_amplitude_proof.verdict}
              </h4>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '1rem' }}>
              <div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.2rem' }}>Min amplitude time</p>
                <p style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.75rem' }}>
                  {result.o1_amplitude_proof.min_ms.toFixed(3)} ms
                </p>
              </div>
              <div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.2rem' }}>Max amplitude time</p>
                <p style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.75rem' }}>
                  {result.o1_amplitude_proof.max_ms.toFixed(3)} ms
                </p>
              </div>
              <div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.2rem' }}>Max/min ratio</p>
                <p style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--text-primary)', fontSize: '0.75rem' }}>
                  {result.o1_amplitude_proof.ratio.toFixed(2)}×
                </p>
              </div>
            </div>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.75rem' }}>
              Total benchmark: {result.total_benchmark_ms.toFixed(1)} ms across all 5 domains
            </p>
          </div>

          {/* UIT equation */}
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{result.uit_equation}</p>

          {/* Domain table */}
          <div style={{ overflowX: 'auto', border: '1px solid var(--border)' }}>
            <table style={{ borderCollapse: 'collapse', width: '100%' }}>
              <thead style={{ background: 'var(--bg-elevated)' }}>
                <tr>
                  {['Domain', 'Target', 'Converged', 'Iterations', 'Amplitude ms', 'Synthesis ms'].map(h => (
                    <th key={h} style={{ padding: '0.5rem 0.75rem', textAlign: 'left', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 600, color: 'var(--text-dim)', borderBottom: '1px solid var(--border)' }}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.benchmark_results.map((r, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-panel)' }}>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', textTransform: 'capitalize' }}>{r.domain}</td>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>{r.target_type}</td>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: r.converged ? 'var(--mint)' : 'var(--amber)' }}>
                      {r.converged ? '✓' : '~'}
                    </td>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>{r.iterations}</td>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>{r.amplitude_ms?.toFixed(3)}</td>
                    <td style={{ padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>{r.synthesis_ms?.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Competitive advantages */}
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)' }}>
            {result.what_we_have_they_dont?.join(' · ')}
          </p>
        </div>
      )}
    </div>
  );
}

// ── Capabilities Tab ──────────────────────────────────────────────────────────

function CapabilitiesTabContent() {
  const [loading, setLoading] = useState(false);
  const [caps, setCaps] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    apiClient
      .get('/uit/capabilities')
      .then(r => setCaps(r.data as Record<string, unknown>))
      .catch(() => setError('Failed to load capabilities'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Static domain capability grid */}
      <div style={panelStyle}>
        <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Module Capabilities</h3>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', margin: 0 }}>
          5 industrial domains · 15 target properties · O(1) synthesis
        </p>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {DOMAINS.map(d => {
            const meta = DOMAIN_META[d];
            const Icon = meta.icon;
            const targets = TARGET_TYPES[d];
            const bounds: Record<Domain, Record<string, string>> = {
              pharma:    { mw: '50–900 Da', logp: '−3 to 8', hbd: '0–10', hba: '0–15', rot_bonds: '0–15', tpsa: '0–250 Ų' },
              materials: { carbon_pct: '0–2 wt%', grain_size_um: '1–200 μm', porosity_pct: '0–40%', cr_pct: '0–30 wt%', temp_c: '500–1500 °C', cooling_rate: '0.1–100 °C/s' },
              chemical:  { temperature_k: '273–1200 K', pressure_bar: '0.1–300 bar', catalyst_pct: '0.01–10 wt%', residence_time_s: '1–3600 s', solvent_polarity: '0–1', ph: '0–14' },
              defense:   { layer_thickness_mm: '0.1–50 mm', permittivity: '1–20', permeability: '1–20', conductivity_sm: '0–1000 S/m', surface_roughness_um: '0.1–100 μm', coating_layers: '1–10' },
              energy:    { anode_capacity_mah_g: '100–3800 mAh/g', cathode_capacity_mah_g: '100–300 mAh/g', electrolyte_conc_m: '0.5–5 M', separator_porosity: '0.3–0.7', electrode_thickness_um: '10–500 μm', particle_size_nm: '5–1000 nm' },
            };

            return (
              <div key={d} style={{ border: '1px solid var(--border)', overflow: 'hidden' }}>
                <div style={{ background: meta.accent, padding: '0.75rem 1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Icon size={16} style={{ color: '#fff' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 600, color: '#fff', fontSize: '0.75rem' }}>{meta.label}</span>
                  <span style={{ fontFamily: 'var(--font-mono)', color: 'rgba(255,255,255,0.7)', fontSize: '0.6rem', marginLeft: '0.25rem' }}>· {meta.desc}</span>
                </div>
                <div style={{ padding: '1rem', display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.5rem' }}>Target Properties</p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                      {targets.map(t => (
                        <div key={t.id} style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{t.label}</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{t.min}–{t.max} {t.unit}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.5rem' }}>Parameter Space</p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                      {Object.entries(bounds[d]).map(([param, range]) => (
                        <div key={param} style={{ display: 'flex', justifyContent: 'space-between' }}>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{param.replace(/_/g, ' ')}</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{range}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Math foundation */}
      <div style={{ padding: '1.25rem', background: 'rgba(0,255,133,0.04)', border: '1px solid var(--mint)' }}>
        <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--mint)', marginBottom: '0.75rem' }}>Mathematical Foundation</h4>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          {[
            'G_q = 2ε · cos²(2εθ)          — A.B.S.O.L.U.T.E. oracle: smooth, bounded |G_q|≤2|ε|',
            'θ   = arcsin(1/√N)            — Grover rotation angle for N search space',
            'ε   = (f(X) − target) / target — relative synthesis error',
            'SHAKE: X ← proj_C(X − α·G_q·∇f̂) — O(V) null-space projection',
            'P_success = cos²(2εθ) → 1.0 at convergence (ε→0)',
          ].map((line, i) => (
            <p key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', margin: 0 }}>{line}</p>
          ))}
        </div>
      </div>

      {/* Live capabilities JSON */}
      {loading && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Loading capabilities...</p>}
      {error   && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{error}</p>}
      {caps && (
        <div style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.75rem' }}>API Capabilities Response</p>
          <pre style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', overflowX: 'auto', whiteSpace: 'pre-wrap', margin: 0 }}>
            {JSON.stringify(caps, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

// ── Synthesize Tab ────────────────────────────────────────────────────────────

interface SynthTabProps {
  synthPipeline: ReturnType<typeof usePipeline<SynthesisResult>>;
  historyManager: ReturnType<typeof useHistory>;
}

function SynthesizeTabContent({ synthPipeline, historyManager }: SynthTabProps) {
  const [domain, setDomain]         = useState<Domain>('pharma');
  const [targetTypeIdx, setTargetTypeIdx] = useState(0);
  const [targetValue, setTargetValue]     = useState('');
  const [nParams, setNParams]             = useState(8);
  const [maxIterations, setMaxIterations] = useState(100);
  const [qubits, setQubits]               = useState(512);

  const currentTargets  = TARGET_TYPES[domain];
  const currentTarget   = currentTargets[targetTypeIdx];
  const targetTypeId    = currentTarget.id;

  const isRunning = isPipelineRunning(synthPipeline.state.phase);

  function handleDomainChange(d: Domain) {
    setDomain(d);
    setTargetTypeIdx(0);
    setTargetValue('');
    synthPipeline.reset();
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const tv = parseFloat(targetValue || String(currentTarget.default));
    await synthPipeline.run(
      async () => {
        const { data } = await apiClient.post('/uit/synthesize', {
          domain,
          target_type: targetTypeId,
          target_value: tv,
          n_params: nParams,
          max_iterations: maxIterations,
          qubits,
        });
        const d2 = data as SynthesisResult;
        return {
          ...d2,
          qubits_used: d2.qubits_used ?? qubits,
          quantum_engine: d2.engine,
          computation_time_ms: d2.total_time_ms,
          precision_proof: d2.precision_proof,
        } as SynthesisResult;
      },
      { taskType: 'uit_synthesis', module: 'uit', operation: 'synthesize', params: { domain } },
    );
  }

  useEffect(() => {
    if (synthPipeline.state.phase === 'done' && synthPipeline.state.result) {
      const r = synthPipeline.state.result.compute;
      const v = synthPipeline.state.result.verify;
      historyManager.save({
        operation: 'synthesize',
        label: `${domain} · ${targetTypeId} → ${r.achieved_value?.toFixed(4)}`,
        result: {
          domain,
          target_type: targetTypeId,
          achieved: r.achieved_value,
          status: r.status,
        },
        amplitude:  r.amplitude,
        certainty:  v?.certainty,
        engine:     r.engine,
        qubits,
        compute_ms: r.total_time_ms,
        verified:   v?.verified ?? false,
        cert_id:    v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [synthPipeline.state.phase]);

  function exportResult() {
    const result = synthPipeline.state.result?.compute;
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement('a');
    a.href     = url;
    a.download = `uit-synthesis-${domain}-${result.synthesis_id}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  const computeResult = synthPipeline.state.result?.compute ?? null;
  const verifyResult  = synthPipeline.state.result?.verify  ?? null;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
      {/* ── Left: Form ─────────────────────────────────────────────────── */}
      <form
        onSubmit={handleSubmit}
        style={panelStyle}
      >
        <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
          <Layers size={18} style={{ color: 'var(--mint)' }} />
          Inverse Design Parameters
        </h3>

        {/* Domain selector */}
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.5rem' }}>Domain</label>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '0.5rem' }}>
            {DOMAINS.map(d => {
              const meta = DOMAIN_META[d];
              const Icon = meta.icon;
              const selected = domain === d;
              return (
                <button
                  key={d}
                  type="button"
                  onClick={() => handleDomainChange(d)}
                  style={{
                    padding: '0.6rem',
                    border: `2px solid ${selected ? meta.accent : 'var(--border)'}`,
                    background: selected ? `${meta.accent}22` : 'var(--bg-elevated)',
                    textAlign: 'center',
                    cursor: 'pointer',
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    gap: '0.25rem',
                  }}
                >
                  <Icon size={14} style={{ color: selected ? meta.accent : 'var(--text-dim)' }} />
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', fontWeight: 600, color: selected ? meta.accent : 'var(--text-dim)', margin: 0 }}>{meta.label}</p>
                </button>
              );
            })}
          </div>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>{DOMAIN_META[domain].desc}</p>
        </div>

        {/* Target type */}
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Target Property</label>
          <div style={{ position: 'relative' }}>
            <select
              value={targetTypeIdx}
              onChange={e => {
                setTargetTypeIdx(Number(e.target.value));
                setTargetValue('');
              }}
              style={{ ...inputStyle, appearance: 'none', paddingRight: '1.5rem' }}
            >
              {currentTargets.map((t, i) => (
                <option key={t.id} value={i}>
                  {t.label} [{t.unit}]
                </option>
              ))}
            </select>
            <ChevronDown size={14} style={{ position: 'absolute', right: '0.5rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)', pointerEvents: 'none' }} />
          </div>
        </div>

        {/* Target value */}
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>
            Target Value{' '}
            <span style={{ color: 'var(--text-dim)', fontWeight: 400 }}>
              ({currentTarget.unit}, range {currentTarget.min}–{currentTarget.max})
            </span>
          </label>
          <input
            type="number"
            step="any"
            placeholder={String(currentTarget.default)}
            value={targetValue}
            onChange={e => setTargetValue(e.target.value)}
            min={currentTarget.min}
            max={currentTarget.max}
            style={inputStyle}
          />
        </div>

        {/* n_params + max_iterations row */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Parameters (N)</label>
            <input
              type="number"
              value={nParams}
              onChange={e => setNParams(Number(e.target.value))}
              min={4}
              max={32}
              style={inputStyle}
            />
          </div>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Max Iterations</label>
            <input
              type="number"
              value={maxIterations}
              onChange={e => setMaxIterations(Number(e.target.value))}
              min={10}
              max={500}
              style={inputStyle}
            />
          </div>
        </div>

        {/* Qubits select */}
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
          <div style={{ position: 'relative' }}>
            <select
              value={qubits}
              onChange={e => setQubits(Number(e.target.value))}
              style={{ ...inputStyle, appearance: 'none', paddingRight: '1.5rem' }}
            >
              {[64, 128, 256, 512, 1023].map(q => (
                <option key={q} value={q}>{q}</option>
              ))}
            </select>
            <ChevronDown size={14} style={{ position: 'absolute', right: '0.5rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)', pointerEvents: 'none' }} />
          </div>
        </div>

        {/* Error */}
        {synthPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={14} style={{ color: 'var(--red)', flexShrink: 0 }} />
            {synthPipeline.state.error}
          </div>
        )}

        <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
          {isRunning ? (
            <><Loader2 size={18} style={{ color: 'var(--mint)' }} />Synthesizing...</>
          ) : (
            <><Layers size={18} style={{ color: 'var(--mint)' }} />Synthesize</>
          )}
        </button>
      </form>

      {/* ── Right: Pipeline + Result ─────────────────────────────────── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <PipelineProgress steps={synthPipeline.state.steps} />

        {computeResult && (
          <div style={panelStyle}>
            {/* Header row */}
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <StatusBadge status={computeResult.status} />
              <button
                onClick={exportResult}
                style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.35rem 0.75rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', cursor: 'pointer' }}
              >
                <Download size={12} style={{ color: 'var(--text-dim)' }} /> Export
              </button>
            </div>

            {/* Engine + search space tags */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                {computeResult.engine}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                Space: {computeResult.brute_force_search_space}
              </span>
            </div>

            <SynthesisResultDisplay result={computeResult} />

            {/* Synthesized parameters */}
            {Object.keys(computeResult.synthesized_parameters ?? {}).length > 0 && (
              <div style={{ marginTop: '0.5rem' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.5rem' }}>Synthesized Parameters</p>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.35rem' }}>
                  {Object.entries(computeResult.synthesized_parameters).map(([k, v]) => (
                    <div
                      key={k}
                      style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.25rem 0.5rem', background: 'var(--bg-elevated)' }}
                    >
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{k.replace(/_/g, ' ')}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 600, color: 'var(--text-primary)' }}>{v}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {verifyResult && <VerificationBadge verify={verifyResult} />}

        {/* Empty state */}
        {!computeResult && synthPipeline.state.phase === 'idle' && (
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
            <div style={{ width: '3rem', height: '3rem', background: 'rgba(0,255,133,0.08)', border: '1px solid var(--mint)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Layers size={28} style={{ color: 'var(--mint)' }} />
            </div>
            <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Ready to Synthesize</h4>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', margin: 0 }}>
              Select a domain, target property and desired value. UIT will find the parameter recipe using O(1) amplitude gradient descent.
            </p>
            <div style={{ marginTop: '0.5rem', padding: '0.5rem 0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', textAlign: 'left', width: '100%', boxSizing: 'border-box' as const }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.15rem' }}>Example — strongest pharma binder:</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', margin: 0 }}>
                domain=pharma · binding_affinity → −12.0 kcal/mol
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function UITPage() {
  const synthPipeline  = usePipeline<SynthesisResult>();
  const historyManager = useHistory('uit');

  const computeResult = synthPipeline.state.result?.compute ?? null;

  const tabs: TabDef[] = [
    {
      id:      'synthesize',
      label:   'Synthesize',
      icon:    <FlaskConical size={14} style={{ color: 'var(--mint)' }} />,
      content: <SynthesizeTabContent synthPipeline={synthPipeline} historyManager={historyManager} />,
    },
    {
      id:      'benchmark',
      label:   'Benchmark',
      icon:    <Gauge size={14} style={{ color: 'var(--mint)' }} />,
      content: <BenchmarkTabContent />,
    },
    {
      id:      'capabilities',
      label:   'Capabilities',
      icon:    <BookOpen size={14} style={{ color: 'var(--mint)' }} />,
      content: <CapabilitiesTabContent />,
    },
  ];

  return (
    <ModuleLayout
      title="UIT — Universal Inverse Transducer"
      subtitle="Inverse design synthesis · 5 domains · G_q = 2ε·cos²(2εθ)"
      accentColor="violet"
      icon={<Layers size={24} style={{ color: 'var(--mint)' }} />}
      badge="O(1) Synthesis"
      stats={[
        { label: 'Domains',      value: '5' },
        { label: 'Search Space', value: computeResult?.brute_force_search_space ?? 'N/A' },
        { label: 'Engine',       value: computeResult?.engine ?? 'Rust Native' },
        {
          label: 'Certainty',
          value: computeResult?.p_success
            ? `${(computeResult.p_success * 100).toFixed(1)}%`
            : '—',
        },
      ]}
      tabs={tabs}
      historyModule="uit"
    >
      <CompetitiveEdge />
    </ModuleLayout>
  );
}
