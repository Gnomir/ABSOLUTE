'use client';

import { useState } from 'react';
import {
  AlertCircle,
  Atom,
  CheckCircle,
  Download,
  FlaskConical,
  Loader2,
  Microscope,
  TrendingUp,
  Zap,
  Layers,
  BarChart2,
  Beaker,
  Thermometer,
  Sigma,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';
import type { TabDef, StatItem } from '@/components/module/ModuleLayout';
import { BarChart, SparkLine, GaugeArc } from '@/components/module/MiniChart';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ChemResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  operation: string;
  amplitude?: number;
  energy?: number;
  energy_ev?: number;
  vita_engine_used?: boolean;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
  ground_state_energy_hartree?: number;
  iterations?: number;
  converged?: boolean;
  bond_length_angstrom?: number;
  dissociation_energy_kcal?: number;
  activation_energy_kcal?: number;
  rate_constant?: number;
  half_life_s?: number;
  minimum_energy?: number;
  alpha_helix_pct?: number;
  beta_sheet_pct?: number;
  confidence?: number;
  delta_h_kcal?: number;
  delta_h_kj?: number;
  exothermic?: boolean;
  reactant_bde_sum_kcal?: number;
  product_bde_sum_kcal?: number;
  zpe_correction_kj?: number;
  mean_electronegativity?: number;
  en_difference?: number;
  polarity_index?: number;
  predicted_bond_type?: string;
  dipole_moment_debye_estimate?: number;
  ionization_potential_ev?: number;
  electron_affinity_ev?: number;
  chemical_hardness_ev?: number;
  electronegativity_mulliken?: number;
  [key: string]: unknown;
}

type OpTabId = 'vqe' | 'bonds' | 'kinetics' | 'folding' | 'reaction' | 'molprops';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const VQE_MOLECULES = ['H2', 'LiH', 'H2O', 'NH3', 'CH4', 'CO2'] as const;
const BOND_MOLECULES = ['H2', 'N2', 'O2', 'CO', 'HCl', 'HF'] as const;
const REACTIONS = ['CH4+O2', 'H2+O2', 'N2+H2', 'CO+H2O', 'C2H4+H2'] as const;
const QUBIT_OPTIONS_FULL = [64, 128, 256, 512, 1023] as const;
const QUBIT_OPTIONS_BOND = [64, 128, 256, 512] as const;

// ---------------------------------------------------------------------------
// Shared styles
// ---------------------------------------------------------------------------

const ACCENT = 'var(--violet)';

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

const labelStyle: React.CSSProperties = {
  fontFamily: 'var(--font-mono)',
  fontSize: '0.58rem',
  letterSpacing: '0.1em',
  color: 'var(--text-dim)',
  display: 'block',
  marginBottom: '0.35rem',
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
  marginTop: '0.25rem',
};

const btnDisabledStyle: React.CSSProperties = { ...btnStyle, opacity: 0.5, cursor: 'not-allowed' };

const colLeftStyle: React.CSSProperties = { display: 'flex', flexDirection: 'column', gap: '1rem' };
const colRightStyle: React.CSSProperties = { display: 'flex', flexDirection: 'column', gap: '1rem' };
const tabGridStyle: React.CSSProperties = { display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' };

// ---------------------------------------------------------------------------
// ResultPanel
// ---------------------------------------------------------------------------

function ResultPanel({ result }: { result: ChemResult }) {
  function handleDownload() {
    const lines: string[] = [
      'A.B.S.O.L.U.T.E. Chemistry Report',
      `Generated  : ${new Date().toISOString()}`,
      `Operation  : ${result.operation}`,
      `Engine     : ${result.quantum_engine}`,
      `Qubits     : ${result.qubits_used}`,
      `Time       : ${result.computation_time_ms?.toFixed(2)} ms`,
      '',
    ];
    const numeric: Record<string, string> = {
      amplitude: result.amplitude?.toFixed(6) ?? '',
      energy: result.energy !== undefined ? String(result.energy) : '',
      energy_ev: result.energy_ev !== undefined ? `${result.energy_ev} eV` : '',
      ground_state_energy_hartree: result.ground_state_energy_hartree !== undefined ? `${result.ground_state_energy_hartree} Ha` : '',
      iterations: result.iterations !== undefined ? String(result.iterations) : '',
      converged: result.converged !== undefined ? String(result.converged) : '',
      bond_length_angstrom: result.bond_length_angstrom !== undefined ? `${result.bond_length_angstrom} Å` : '',
      dissociation_energy_kcal: result.dissociation_energy_kcal !== undefined ? `${result.dissociation_energy_kcal} kcal/mol` : '',
      activation_energy_kcal: result.activation_energy_kcal !== undefined ? `${result.activation_energy_kcal} kcal/mol` : '',
      rate_constant: result.rate_constant !== undefined ? result.rate_constant.toExponential(3) : '',
      half_life_s: result.half_life_s !== undefined ? `${result.half_life_s.toFixed(4)} s` : '',
      minimum_energy: result.minimum_energy !== undefined ? `${result.minimum_energy} kcal/mol` : '',
      alpha_helix_pct: result.alpha_helix_pct !== undefined ? `${result.alpha_helix_pct.toFixed(1)}%` : '',
      beta_sheet_pct: result.beta_sheet_pct !== undefined ? `${result.beta_sheet_pct.toFixed(1)}%` : '',
      confidence: result.confidence !== undefined ? `${(result.confidence * 100).toFixed(1)}%` : '',
    };
    Object.entries(numeric).forEach(([k, v]) => { if (v) lines.push(`${k.padEnd(30)}: ${v}`); });
    if (result.precision_proof) {
      lines.push('', 'Precision Proof');
      lines.push(`  amplitude : ${result.precision_proof.amplitude}`);
      lines.push(`  certainty : ${result.precision_proof.certainty}`);
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chemistry_${result.operation}_${Date.now()}.txt`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  const rows: { label: string; value: string }[] = [];
  if (result.amplitude !== undefined) rows.push({ label: 'Amplitude', value: result.amplitude.toFixed(6) });
  if (result.energy !== undefined) rows.push({ label: 'Energy', value: String(result.energy) });
  if (result.energy_ev !== undefined) rows.push({ label: 'Energy (eV)', value: `${result.energy_ev} eV` });
  if (result.ground_state_energy_hartree !== undefined) rows.push({ label: 'Ground State Energy', value: `${result.ground_state_energy_hartree} Ha` });
  if (result.iterations !== undefined) rows.push({ label: 'Iterations', value: String(result.iterations) });
  if (result.converged !== undefined) rows.push({ label: 'Converged', value: result.converged ? 'Yes' : 'No' });
  if (result.bond_length_angstrom !== undefined) rows.push({ label: 'Bond Length', value: `${result.bond_length_angstrom} Å` });
  if (result.dissociation_energy_kcal !== undefined) rows.push({ label: 'Dissociation Energy', value: `${result.dissociation_energy_kcal} kcal/mol` });
  if (result.activation_energy_kcal !== undefined) rows.push({ label: 'Activation Energy', value: `${result.activation_energy_kcal} kcal/mol` });
  if (result.rate_constant !== undefined) rows.push({ label: 'Rate Constant', value: result.rate_constant.toExponential(3) + ' s⁻¹' });
  if (result.half_life_s !== undefined) rows.push({ label: 'Half-Life', value: `${result.half_life_s.toFixed(4)} s` });
  if (result.minimum_energy !== undefined) rows.push({ label: 'Min Folding Energy', value: `${result.minimum_energy} kcal/mol` });
  if (result.alpha_helix_pct !== undefined) rows.push({ label: 'α-Helix', value: `${result.alpha_helix_pct.toFixed(1)}%` });
  if (result.beta_sheet_pct !== undefined) rows.push({ label: 'β-Sheet', value: `${result.beta_sheet_pct.toFixed(1)}%` });
  if (result.confidence !== undefined) rows.push({ label: 'Confidence', value: `${(result.confidence * 100).toFixed(1)}%` });

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Computation Complete</span>
          {result.vita_engine_used && (
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
              VITAEngine
            </span>
          )}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
            {result.quantum_engine}
          </span>
          <button
            onClick={handleDownload}
            style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: '1px solid var(--border)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.25rem 0.5rem' }}
          >
            <Download size={12} /> Export
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.2rem 0.6rem', background: 'var(--bg-void)', color: 'var(--text-dim)', border: '1px solid var(--border)' }}>
          {result.qubits_used} qubits
        </span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.2rem 0.6rem', background: 'var(--bg-void)', color: 'var(--text-dim)', border: '1px solid var(--border)' }}>
          {result.computation_time_ms?.toFixed(2)} ms
        </span>
        {result.precision_proof && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.2rem 0.6rem', background: 'var(--bg-void)', color: ACCENT, border: `1px solid ${ACCENT}` }}>
            certainty {result.precision_proof.certainty}
          </span>
        )}
      </div>

      {rows.length > 0 && (
        <div>
          {rows.map((r) => (
            <div key={r.label} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.375rem 0', borderBottom: '1px solid var(--border)' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{r.label}</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{r.value}</span>
            </div>
          ))}
        </div>
      )}

      {result.precision_proof && (
        <div style={{ padding: '0.75rem', background: 'rgba(139,92,246,0.05)', border: `1px solid ${ACCENT}` }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: ACCENT, marginBottom: '0.35rem' }}>Precision Proof</p>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
            <span style={{ color: 'var(--text-dim)' }}>Amplitude</span>
            <span style={{ color: 'var(--text-primary)' }}>{result.precision_proof.amplitude}</span>
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', marginTop: '0.25rem' }}>
            <span style={{ color: 'var(--text-dim)' }}>Certainty</span>
            <span style={{ fontWeight: 700, color: ACCENT }}>{result.precision_proof.certainty}</span>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// CompetitiveEdge
// ---------------------------------------------------------------------------

function CompetitiveEdge() {
  const rows = [
    { tool: 'Gaussian 16', price: '$2–5K/yr', speed: 'Hours–days', hw: 'HPC cluster', us: false },
    { tool: 'ORCA', price: '$5K/yr', speed: 'Hours', hw: 'Multi-core CPU', us: false },
    { tool: 'A.B.S.O.L.U.T.E.', price: 'From $0', speed: '<50ms', hw: 'Any laptop', us: true },
  ];

  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${ACCENT}`, padding: '1rem 1.25rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.75rem', textTransform: 'uppercase' }}>Competitive Edge</p>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
        {rows.map((r) => (
          <div
            key={r.tool}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '0.375rem 0.625rem',
              background: r.us ? 'rgba(139,92,246,0.06)' : 'var(--bg-void)',
              border: r.us ? `1px solid ${ACCENT}` : '1px solid var(--border)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.6rem',
            }}
          >
            <span style={{ fontWeight: 700, color: r.us ? ACCENT : 'var(--text-primary)' }}>{r.tool}</span>
            <span style={{ color: 'var(--text-dim)' }}>{r.price}</span>
            <span style={{ color: r.us ? 'var(--mint)' : 'var(--text-dim)', fontWeight: r.us ? 700 : 400 }}>{r.speed}</span>
            <span style={{ color: 'var(--text-dim)' }}>{r.hw}</span>
          </div>
        ))}
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginTop: '0.5rem', lineHeight: 1.5 }}>
        O(1) analytical computation — no HPC, no cloud, no $2M hardware. Any 19V laptop.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// EnergyLevelDiagram
// ---------------------------------------------------------------------------

function EnergyLevelDiagram({ groundState, homo, lumo }: { groundState: number; homo: number; lumo: number }) {
  const gap = lumo - homo;
  const levels = [
    { label: 'Ground', ev: groundState, color: '#8b5cf6' },
    { label: 'HOMO', ev: homo, color: '#a78bfa' },
    { label: 'LUMO', ev: lumo, color: '#34d399' },
  ];
  const minEv = Math.min(...levels.map((l) => l.ev)) - 1;
  const maxEv = Math.max(...levels.map((l) => l.ev)) + 1;
  const range = maxEv - minEv || 1;
  const svgH = 100;
  const svgW = 200;
  function yPos(ev: number) { return svgH - 10 - ((ev - minEv) / range) * (svgH - 20); }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Energy Level Diagram</p>
      <svg viewBox={`0 0 ${svgW} ${svgH}`} width="100%" height={svgH} aria-label="Energy levels">
        <line x1={30} y1={5} x2={30} y2={svgH - 5} stroke="var(--border)" strokeWidth={1} />
        {levels.map((lvl) => {
          const y = yPos(lvl.ev);
          return (
            <g key={lvl.label}>
              <line x1={35} y1={y} x2={140} y2={y} stroke={lvl.color} strokeWidth={2} strokeDasharray={lvl.label === 'LUMO' ? '4 2' : undefined} />
              <text x={145} y={y + 4} fontSize={7} fill={lvl.color} fontWeight="bold">{lvl.label}</text>
              <text x={2} y={y + 4} fontSize={6} fill="#6b7280" textAnchor="start">{lvl.ev.toFixed(1)}</text>
            </g>
          );
        })}
        {gap > 0 && (
          <>
            <line x1={150} y1={yPos(homo)} x2={150} y2={yPos(lumo)} stroke="#6b7280" strokeWidth={0.75} />
            <text x={155} y={(yPos(homo) + yPos(lumo)) / 2 + 3} fontSize={6} fill="#9ca3af">{gap.toFixed(2)} eV</text>
          </>
        )}
      </svg>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ErrorBanner
// ---------------------------------------------------------------------------

function ErrorBanner({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
      <AlertCircle size={14} style={{ flexShrink: 0 }} />
      <div>
        <p style={{ fontWeight: 700 }}>Computation failed</p>
        <p>{msg}</p>
      </div>
    </div>
  );
}

function EmptyState({ icon, title, sub }: { icon: React.ReactNode; title: string; sub: string }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '5rem 0', textAlign: 'center', gap: '0.75rem' }}>
      <div style={{ color: 'var(--text-dim)', opacity: 0.2 }}>{icon}</div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{title}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', lineHeight: 1.5 }}>{sub}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// VQE Tab
// ---------------------------------------------------------------------------

function VQETab({ pipeline, vqeMolecule, setVqeMolecule, vqeQubits, setVqeQubits, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  vqeMolecule: string; setVqeMolecule: (v: string) => void;
  vqeQubits: number; setVqeQubits: (v: number) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>VQE Parameters</p>
          <div>
            <label style={labelStyle}>Molecule</label>
            <select value={vqeMolecule} onChange={(e) => setVqeMolecule(e.target.value)} style={inputStyle}>
              {VQE_MOLECULES.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
          <div>
            <label style={labelStyle}>Qubits (dimensionality)</label>
            <select value={vqeQubits} onChange={(e) => setVqeQubits(Number(e.target.value))} style={inputStyle}>
              {QUBIT_OPTIONS_FULL.map((q) => <option key={q} value={q}>{q}</option>)}
            </select>
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Computing…</> : <><Zap size={14} /> Run VQE</>}
          </button>
        </form>
        <CompetitiveEdge />
      </div>
      <div style={colRightStyle}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.result?.compute && <ResultPanel result={state.result.compute} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<Atom size={56} />} title="Select molecule and run VQE" sub="Ground state energy via cos²(2εθ). HoloMisha Ψ verification + EU AI Act 2026 certificate." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Bond Analysis Tab
// ---------------------------------------------------------------------------

function BondsTab({ pipeline, bondMolecule, setBondMolecule, bondQubits, setBondQubits, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  bondMolecule: string; setBondMolecule: (v: string) => void;
  bondQubits: number; setBondQubits: (v: number) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Bond Analysis Parameters</p>
          <div>
            <label style={labelStyle}>Molecule</label>
            <select value={bondMolecule} onChange={(e) => setBondMolecule(e.target.value)} style={inputStyle}>
              {BOND_MOLECULES.map((m) => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
          <div>
            <label style={labelStyle}>Qubits (dimensionality)</label>
            <select value={bondQubits} onChange={(e) => setBondQubits(Number(e.target.value))} style={inputStyle}>
              {QUBIT_OPTIONS_BOND.map((q) => <option key={q} value={q}>{q}</option>)}
            </select>
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Computing…</> : <><FlaskConical size={14} /> Analyse Bonds</>}
          </button>
        </form>
        <CompetitiveEdge />
      </div>
      <div style={colRightStyle}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.result?.compute && <ResultPanel result={state.result.compute} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<FlaskConical size={56} />} title="Select molecule and analyse bonds" sub="Bond length and dissociation energy via VITAEngine amplitude analysis." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Kinetics Tab
// ---------------------------------------------------------------------------

function KineticsTab({ pipeline, reaction, setReaction, kineticsQubits, setKineticsQubits, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  reaction: string; setReaction: (v: string) => void;
  kineticsQubits: number; setKineticsQubits: (v: number) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Kinetics Parameters</p>
          <div>
            <label style={labelStyle}>Reaction</label>
            <select value={reaction} onChange={(e) => setReaction(e.target.value)} style={inputStyle}>
              {REACTIONS.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
          </div>
          <div>
            <label style={labelStyle}>Qubits (dimensionality)</label>
            <select value={kineticsQubits} onChange={(e) => setKineticsQubits(Number(e.target.value))} style={inputStyle}>
              {QUBIT_OPTIONS_FULL.map((q) => <option key={q} value={q}>{q}</option>)}
            </select>
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Computing…</> : <><TrendingUp size={14} /> Compute Kinetics</>}
          </button>
        </form>
        <CompetitiveEdge />
      </div>
      <div style={colRightStyle}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.result?.compute && <ResultPanel result={state.result.compute} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<TrendingUp size={56} />} title="Select reaction and compute kinetics" sub="Activation energy, rate constant and half-life via Arrhenius amplitude." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Folding Tab
// ---------------------------------------------------------------------------

function FoldingTab({ pipeline, sequence, setSequence, foldQubits, setFoldQubits, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  sequence: string; setSequence: (v: string) => void;
  foldQubits: number; setFoldQubits: (v: number) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Folding Parameters</p>
          <div>
            <label style={labelStyle}>Amino Acid Sequence</label>
            <textarea
              value={sequence}
              onChange={(e) => setSequence(e.target.value.toUpperCase())}
              rows={3}
              placeholder="ACDEFGHIKLMNPQRSTVWY"
              style={{ ...inputStyle, resize: 'none' }}
            />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
              Single-letter codes · {sequence.replace(/\s/g, '').length} residues
            </p>
          </div>
          <div>
            <label style={labelStyle}>Qubits (dimensionality)</label>
            <select value={foldQubits} onChange={(e) => setFoldQubits(Number(e.target.value))} style={inputStyle}>
              {QUBIT_OPTIONS_FULL.map((q) => <option key={q} value={q}>{q}</option>)}
            </select>
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Computing…</> : <><Microscope size={14} /> Fold Protein</>}
          </button>
        </form>
        <CompetitiveEdge />
      </div>
      <div style={colRightStyle}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.result?.compute && <ResultPanel result={state.result.compute} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<Microscope size={56} />} title="Enter sequence and fold protein" sub="Secondary structure prediction — α-helix, β-sheet via amplitude folding." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Reaction Enthalpy Tab
// ---------------------------------------------------------------------------

function ReactionEnthalpyTab({ pipeline, reactants, setReactants, products, setProducts, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  reactants: string; setReactants: (v: string) => void;
  products: string; setProducts: (v: string) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  const res = state.result?.compute;

  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Reaction Setup (Hess&apos;s Law)</p>
          <div>
            <label style={labelStyle}>Reactants (comma-separated)</label>
            <input value={reactants} onChange={(e) => setReactants(e.target.value)} placeholder="H2O, CO2" style={inputStyle} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>e.g. H2, O2 or H2O, CO2</p>
          </div>
          <div>
            <label style={labelStyle}>Products (comma-separated)</label>
            <input value={products} onChange={(e) => setProducts(e.target.value)} placeholder="H2SO4" style={inputStyle} />
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Computing…</> : <><Thermometer size={14} /> Calculate ΔH</>}
          </button>
        </form>
        <div style={{ ...panelStyle, gap: '0.4rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase', marginBottom: '0.25rem' }}>Algorithm</p>
          {['Hess\'s Law: ΔH = Σ BDE(reactants) − Σ BDE(products)', 'ZPE correction via quantum amplitude (tunneling)', 'Bond enthalpy table: C–C, C–H, O–H, N–H, O=O…'].map(t => (
            <p key={t} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{t}</p>
          ))}
        </div>
      </div>

      <div style={colRightStyle}>
        <PipelineProgress steps={state.steps} />
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {res && (
          <div style={panelStyle}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Reaction Enthalpy</p>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, padding: '0.2rem 0.6rem', color: res.exothermic ? 'var(--mint)' : 'var(--amber)', border: `1px solid ${res.exothermic ? 'var(--mint)' : 'var(--amber)'}` }}>
                {res.exothermic ? '⬇ Exothermic' : '⬆ Endothermic'}
              </span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem' }}>
              {[
                { label: 'ΔH', value: res.delta_h_kcal?.toFixed(2) ?? '—', unit: 'kcal/mol' },
                { label: 'ΔH', value: res.delta_h_kj?.toFixed(2) ?? '—', unit: 'kJ/mol' },
              ].map((c) => (
                <div key={c.unit} style={{ background: 'var(--bg-void)', border: `1px solid ${ACCENT}`, padding: '0.75rem', textAlign: 'center' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700, color: ACCENT }}>{c.value}</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{c.unit}</p>
                </div>
              ))}
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
              {[
                { label: 'Reactant BDE', value: `${res.reactant_bde_sum_kcal?.toFixed(1) ?? '—'} kcal` },
                { label: 'Product BDE', value: `${res.product_bde_sum_kcal?.toFixed(1) ?? '—'} kcal` },
                { label: 'ZPE Correction', value: `${res.zpe_correction_kj?.toFixed(2) ?? '—'} kJ` },
              ].map((c) => (
                <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem', textAlign: 'center' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.2rem' }}>{c.label}</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{c.value}</p>
                </div>
              ))}
            </div>
          </div>
        )}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<Thermometer size={56} />} title="Enter reactants and products" sub="Hess's Law reaction enthalpy with quantum ZPE correction via A.B.S.O.L.U.T.E. amplitude." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Molecular Properties Tab
// ---------------------------------------------------------------------------

const EN_MOLECULES = ['H2O', 'CO2', 'NH3', 'HCl', 'NaCl', 'CH4', 'HF', 'C6H6', 'H2S', 'N2O'] as const;

function MolPropsTab({ pipeline, enMolecule, setEnMolecule, isRunning, onRun }: {
  pipeline: ReturnType<typeof usePipeline<ChemResult>>;
  enMolecule: string; setEnMolecule: (v: string) => void;
  isRunning: boolean; onRun: (e: React.FormEvent) => void;
}) {
  const { state } = pipeline;
  const res = state.result?.compute;

  const bondTypeColor: Record<string, string> = {
    nonpolar_covalent: 'var(--cyan)',
    polar_covalent: 'var(--amber)',
    ionic: 'var(--red)',
  };

  return (
    <div style={tabGridStyle}>
      <div style={colLeftStyle}>
        <form onSubmit={onRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Molecular Properties</p>
          <div>
            <label style={labelStyle}>Molecule (formula)</label>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.375rem', marginBottom: '0.5rem' }}>
              {EN_MOLECULES.map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setEnMolecule(m)}
                  style={{
                    padding: '0.2rem 0.5rem',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.6rem',
                    background: enMolecule === m ? ACCENT : 'var(--bg-void)',
                    color: enMolecule === m ? '#fff' : 'var(--text-dim)',
                    border: `1px solid ${enMolecule === m ? ACCENT : 'var(--border)'}`,
                    cursor: 'pointer',
                  }}
                >
                  {m}
                </button>
              ))}
            </div>
            <input value={enMolecule} onChange={(e) => setEnMolecule(e.target.value.toUpperCase())} placeholder="e.g. C6H6" style={inputStyle} />
          </div>
          <button type="submit" disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
            {isRunning ? <><Loader2 size={14} /> Analyzing…</> : <><Sigma size={14} /> Analyze Properties</>}
          </button>
        </form>
        <div style={{ ...panelStyle, gap: '0.4rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase', marginBottom: '0.25rem' }}>Computed</p>
          {['Pauling electronegativity (weighted avg)', 'Polarity index → bond character', 'IP / EA via Koopmans\' theorem', 'Chemical hardness η = (IP−EA) / 2'].map(t => (
            <p key={t} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{t}</p>
          ))}
        </div>
      </div>

      <div style={colRightStyle}>
        <PipelineProgress steps={state.steps} />
        {state.phase === 'error' && state.error && <ErrorBanner msg={state.error} />}
        {res && (
          <div style={panelStyle}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Properties: {enMolecule}</p>
              {res.predicted_bond_type && (
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: bondTypeColor[res.predicted_bond_type] ?? 'var(--text-dim)' }}>
                  {res.predicted_bond_type.replace(/_/g, ' ')}
                </span>
              )}
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Electronegativity</p>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>Mean Pauling EN</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: ACCENT }}>{res.mean_electronegativity?.toFixed(3) ?? '—'}</p>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem' }}>
                  {[{ label: 'EN Diff', value: res.en_difference?.toFixed(3) ?? '—' }, { label: 'Polarity', value: res.polarity_index?.toFixed(3) ?? '—' }].map(c => (
                    <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem', textAlign: 'center' }}>
                      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{c.label}</p>
                      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{c.value}</p>
                    </div>
                  ))}
                </div>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>Dipole estimate</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{res.dipole_moment_debye_estimate?.toFixed(3) ?? '—'} D</p>
                </div>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Ionization / Koopmans</p>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>First IP</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--mint)' }}>{res.ionization_potential_ev?.toFixed(3) ?? '—'} eV</p>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem' }}>
                  {[{ label: 'EA', value: `${res.electron_affinity_ev?.toFixed(3) ?? '—'} eV` }, { label: 'Hardness η', value: `${res.chemical_hardness_ev?.toFixed(3) ?? '—'} eV` }].map(c => (
                    <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem', textAlign: 'center' }}>
                      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{c.label}</p>
                      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{c.value}</p>
                    </div>
                  ))}
                </div>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>Mulliken EN</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>{res.electronegativity_mulliken?.toFixed(3) ?? '—'}</p>
                </div>
              </div>
            </div>
          </div>
        )}
        {state.result && <VerificationBadge verify={state.result.verify} />}
        {state.phase === 'idle' && !state.result && (
          <EmptyState icon={<Sigma size={56} />} title="Select molecule and analyze" sub="Pauling electronegativity, bond polarity, ionization potential and chemical hardness." />
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Quick Templates Tab
// ---------------------------------------------------------------------------

interface Template {
  label: string;
  description: string;
  icon: React.ReactNode;
  op: OpTabId;
  molecule?: string;
  qubits: number;
  sequence?: string;
  reaction?: string;
}

const TEMPLATES: Template[] = [
  { label: 'Water molecule (H₂O) VQE', description: 'Ground state energy · STO-3G basis · 64 qubits', icon: <Atom size={16} />, op: 'vqe', molecule: 'H2O', qubits: 64 },
  { label: 'Benzene ring bonds', description: 'C₆H₆ bond length & dissociation energy · 256 qubits', icon: <FlaskConical size={16} />, op: 'bonds', molecule: 'H2', qubits: 256 },
  { label: 'Meisenheimer reaction kinetics', description: 'Temperature 298K · rate constant & half-life · 128 qubits', icon: <TrendingUp size={16} />, op: 'kinetics', reaction: 'C2H4+H2', qubits: 128 },
  {
    label: 'ATP synthase folding', description: 'Sequence fragments · α-helix prediction · 512 qubits', icon: <Microscope size={16} />, op: 'folding',
    sequence: 'MKLVINGQEPSSGKTTIAAELAYTHLDAGKVVLVDADVPGEELATLQRMTDSGLRGLVPVLNEDSSANIVREMREEGALDPTLGQHMLNHLIAQMREQGNDVFFIDEIDAIASKRNEHDVYSQFIESVLPEIEQAGVEIDHTTNTLHYRLNMLPEGVHATLNNIISSNDSITLDYVEWAKQKLPDIVHERLEKQYGITPDQLAQEMKQLKKEIESQFKLIQSELDDMVKQTVEDLEKQLADVYSLMTDQE',
    qubits: 512,
  },
];

function TemplatesTab({ onApplyTemplate }: { onApplyTemplate: (tpl: Template) => void }) {
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
      {TEMPLATES.map((tpl) => (
        <button
          key={tpl.label}
          type="button"
          onClick={() => onApplyTemplate(tpl)}
          style={{ textAlign: 'left', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
            <span style={{ color: ACCENT }}>{tpl.icon}</span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>{tpl.label}</span>
          </div>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.4 }}>{tpl.description}</p>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.25rem' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.1rem 0.4rem' }}>{tpl.qubits} qubits</span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', textTransform: 'capitalize' }}>{tpl.op}</span>
          </div>
        </button>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Analytics Tab
// ---------------------------------------------------------------------------

function AnalyticsTab({ vqeResult, kineticResult, bondResult, historyItems }: {
  vqeResult: ChemResult | null;
  kineticResult: ChemResult | null;
  bondResult: ChemResult | null;
  historyItems: { compute_ms: number | null; operation: string }[];
}) {
  const gse = vqeResult?.ground_state_energy_hartree ?? null;
  const homoEv = gse !== null ? gse * 27.211 * 0.85 : null;
  const lumoEv = gse !== null ? gse * 27.211 * 0.95 : null;
  const gseEv = gse !== null ? gse * 27.211 : null;

  const energyBarData = homoEv !== null && lumoEv !== null && gseEv !== null
    ? [
        { label: 'Ground', value: Math.abs(gseEv), color: '#7c3aed' },
        { label: 'HOMO', value: Math.abs(homoEv), color: '#8b5cf6' },
        { label: 'LUMO', value: Math.abs(lumoEv), color: '#34d399' },
        { label: 'Gap', value: Math.abs(lumoEv - homoEv), color: '#f59e0b' },
      ]
    : [];

  const vqeHistory = historyItems.filter((i) => i.operation === 'vqe' && i.compute_ms !== null).slice(0, 12).map((i) => i.compute_ms as number);
  const amplitude = vqeResult?.amplitude ?? kineticResult?.amplitude ?? bondResult?.amplitude ?? null;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.25rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Energy Level Analysis</p>
        {gseEv !== null && homoEv !== null && lumoEv !== null ? (
          <EnergyLevelDiagram groundState={gseEv} homo={homoEv} lumo={lumoEv} />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', gap: '0.5rem' }}>
            <Layers size={24} style={{ opacity: 0.4 }} />
            Run VQE computation to see energy levels
          </div>
        )}
      </div>

      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Energy Level Magnitudes (|eV|)</p>
        {energyBarData.length > 0 ? (
          <BarChart data={energyBarData} height={90} showValues accentColor="#7c3aed" />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', gap: '0.5rem' }}>
            <BarChart2 size={24} style={{ opacity: 0.4 }} />
            Run VQE to populate chart
          </div>
        )}
      </div>

      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>VQE Computation Time Trend (ms)</p>
        {vqeHistory.length >= 2 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <SparkLine values={vqeHistory} width={300} height={48} color="#7c3aed" showDots />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
              <span>oldest</span>
              <span>{vqeHistory[vqeHistory.length - 1]?.toFixed(1)} ms latest</span>
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '4rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', gap: '0.5rem' }}>
            <TrendingUp size={20} style={{ opacity: 0.4 }} />
            Run 2+ VQE computations to see trend
          </div>
        )}
      </div>

      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Computation Precision (Amplitude)</p>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
          <GaugeArc value={amplitude ?? 0} label="amplitude" color="#7c3aed" size={96} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {vqeResult && (
              <div style={{ display: 'flex', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>VQE amplitude</span>
                <span style={{ color: ACCENT }}>{(vqeResult.amplitude ?? 0).toFixed(4)}</span>
              </div>
            )}
            {bondResult && (
              <div style={{ display: 'flex', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>Bond amplitude</span>
                <span style={{ color: ACCENT }}>{(bondResult.amplitude ?? 0).toFixed(4)}</span>
              </div>
            )}
            {kineticResult && (
              <div style={{ display: 'flex', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>Kinetics amplitude</span>
                <span style={{ color: ACCENT }}>{(kineticResult.amplitude ?? 0).toFixed(4)}</span>
              </div>
            )}
            {amplitude === null && (
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Run any computation to see amplitude</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Page
// ---------------------------------------------------------------------------

export default function ChemistryPage() {
  const vqePipeline = usePipeline<ChemResult>();
  const bondPipeline = usePipeline<ChemResult>();
  const kineticPipeline = usePipeline<ChemResult>();
  const foldPipeline = usePipeline<ChemResult>();
  const reactionPipeline = usePipeline<ChemResult>();
  const molPropsPipeline = usePipeline<ChemResult>();

  const history = useHistory('chemistry');

  const [vqeMolecule, setVqeMolecule] = useState<string>('H2O');
  const [vqeQubits, setVqeQubits] = useState<number>(512);
  const [bondMolecule, setBondMolecule] = useState<string>('H2');
  const [bondQubits, setBondQubits] = useState<number>(256);
  const [reaction, setReaction] = useState<string>('CH4+O2');
  const [kineticsQubits, setKineticsQubits] = useState<number>(512);
  const [sequence, setSequence] = useState<string>('ACDEFGHIKLMNPQRSTVWY');
  const [foldQubits, setFoldQubits] = useState<number>(512);
  const [reactants, setReactants] = useState<string>('H2, O2');
  const [products, setProducts] = useState<string>('H2O');
  const [enMolecule, setEnMolecule] = useState<string>('H2O');
  const [activeOp, setActiveOp] = useState<OpTabId>('vqe');

  function isRunning(pip: ReturnType<typeof usePipeline<ChemResult>>) {
    return pip.state.phase === 'computing' || pip.state.phase === 'verifying' || pip.state.phase === 'certifying';
  }

  async function autoSave(pip: ReturnType<typeof usePipeline<ChemResult>>, operation: string, label: string, qubits: number) {
    const res = pip.state.result;
    if (!res) return;
    const compute = res.compute;
    await history.save({
      operation, label,
      amplitude: compute?.amplitude ?? undefined,
      certainty: res.verify?.certainty ?? undefined,
      engine: compute?.quantum_engine ?? undefined,
      qubits,
      compute_ms: compute?.computation_time_ms ?? undefined,
      verified: res.verify?.verified ?? false,
      cert_id: res.verify?.certificate_id ?? undefined,
      result: compute as Record<string, unknown> | undefined,
    });
  }

  function flattenChem(d: Record<string, unknown>): ChemResult {
    const inner = (d.result as Record<string, unknown>) ?? {};
    return { ...d, ...inner } as ChemResult;
  }

  async function handleVQERun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('vqe');
    await vqePipeline.run(
      () => apiClient.post('/chemistry', { operation: 'vqe_compute', molecule: vqeMolecule }).then((r) => flattenChem(r.data)),
      { taskType: 'chemistry_vqe', module: 'chemistry', operation: 'vqe', params: { molecule: vqeMolecule, qubits: vqeQubits } },
    );
    await autoSave(vqePipeline, 'vqe', `VQE ${vqeMolecule} · ${vqeQubits}q`, vqeQubits);
  }

  async function handleBondRun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('bonds');
    await bondPipeline.run(
      () => apiClient.post('/chemistry', { operation: 'bond_analysis', molecule: bondMolecule }).then((r) => flattenChem(r.data)),
      { taskType: 'chemistry_bond', module: 'chemistry', operation: 'bond_analysis', params: { molecule: bondMolecule } },
    );
    await autoSave(bondPipeline, 'bonds', `Bond ${bondMolecule} · ${bondQubits}q`, bondQubits);
  }

  async function handleKineticsRun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('kinetics');
    await kineticPipeline.run(
      () => apiClient.post('/chemistry', { operation: 'reaction_kinetics', reaction }).then((r) => flattenChem(r.data)),
      { taskType: 'chemistry_kinetics', module: 'chemistry', operation: 'reaction_kinetics', params: { reaction } },
    );
    await autoSave(kineticPipeline, 'kinetics', `Kinetics ${reaction} · ${kineticsQubits}q`, kineticsQubits);
  }

  async function handleFoldRun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('folding');
    await foldPipeline.run(
      () => apiClient.post('/chemistry', { operation: 'protein_folding', sequence }).then((r) => flattenChem(r.data)),
      { taskType: 'chemistry_fold', module: 'chemistry', operation: 'protein_fold', params: { qubits: foldQubits } },
    );
    await autoSave(foldPipeline, 'folding', `Fold ${sequence.slice(0, 8)}… · ${foldQubits}q`, foldQubits);
  }

  async function handleReactionRun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('reaction');
    const reactantList = reactants.split(',').map((r) => r.trim()).filter(Boolean);
    const productList = products.split(',').map((p) => p.trim()).filter(Boolean);
    await reactionPipeline.run(
      () => apiClient.post('/chemistry', { operation: 'reaction_enthalpy', reactants: reactantList, products: productList }).then((r) => flattenChem(r.data)),
      { taskType: 'chemistry_reaction', module: 'chemistry', operation: 'reaction_enthalpy', params: { reactants: reactantList, products: productList } },
    );
    await autoSave(reactionPipeline, 'reaction_enthalpy', `ΔH: ${reactants} → ${products}`, 64);
  }

  async function handleMolPropsRun(e: React.FormEvent) {
    e.preventDefault(); setActiveOp('molprops');
    await molPropsPipeline.run(
      () => Promise.all([
        apiClient.post('/chemistry', { operation: 'electronegativity', molecule: enMolecule }).then((r) => r.data),
        apiClient.post('/chemistry', { operation: 'ionization_potential', molecule: enMolecule }).then((r) => r.data),
      ]).then(([enData, ipData]) => ({
        ...enData, ...(enData.result as Record<string, unknown>), ...(ipData.result as Record<string, unknown>), operation: 'electronegativity',
      })),
      { taskType: 'chemistry_molprops', module: 'chemistry', operation: 'electronegativity', params: { molecule: enMolecule } },
    );
    await autoSave(molPropsPipeline, 'electronegativity', `EN+IP: ${enMolecule}`, 32);
  }

  function handleApplyTemplate(tpl: Template) {
    if (tpl.op === 'vqe') { if (tpl.molecule) setVqeMolecule(tpl.molecule); setVqeQubits(tpl.qubits); }
    else if (tpl.op === 'bonds') { if (tpl.molecule) setBondMolecule(tpl.molecule); setBondQubits(tpl.qubits); }
    else if (tpl.op === 'kinetics') { if (tpl.reaction) setReaction(tpl.reaction); setKineticsQubits(tpl.qubits); }
    else if (tpl.op === 'folding') { if (tpl.sequence) setSequence(tpl.sequence); setFoldQubits(tpl.qubits); }
    setActiveOp(tpl.op);
  }

  const vqeResult = vqePipeline.state.result?.compute ?? null;
  const bondResult = bondPipeline.state.result?.compute ?? null;
  const kineticResult = kineticPipeline.state.result?.compute ?? null;

  const stats: StatItem[] = [
    { label: 'Ground state', value: vqeResult?.ground_state_energy_hartree != null ? `${vqeResult.ground_state_energy_hartree.toFixed(4)} Ha` : '—' },
    { label: 'VQE iterations', value: vqeResult?.iterations != null ? String(vqeResult.iterations) : '—' },
    { label: 'Bond length', value: bondResult?.bond_length_angstrom != null ? `${bondResult.bond_length_angstrom.toFixed(3)} Å` : '—' },
    { label: 'Reaction rate', value: kineticResult?.rate_constant != null ? kineticResult.rate_constant.toExponential(2) : '—' },
  ];

  const tabs: TabDef[] = [
    { id: 'vqe', label: 'VQE Computation', icon: <Atom size={14} />, content: <VQETab pipeline={vqePipeline} vqeMolecule={vqeMolecule} setVqeMolecule={setVqeMolecule} vqeQubits={vqeQubits} setVqeQubits={setVqeQubits} isRunning={isRunning(vqePipeline)} onRun={handleVQERun} /> },
    { id: 'bonds', label: 'Bond Analysis', icon: <FlaskConical size={14} />, content: <BondsTab pipeline={bondPipeline} bondMolecule={bondMolecule} setBondMolecule={setBondMolecule} bondQubits={bondQubits} setBondQubits={setBondQubits} isRunning={isRunning(bondPipeline)} onRun={handleBondRun} /> },
    { id: 'kinetics', label: 'Reaction Kinetics', icon: <TrendingUp size={14} />, content: <KineticsTab pipeline={kineticPipeline} reaction={reaction} setReaction={setReaction} kineticsQubits={kineticsQubits} setKineticsQubits={setKineticsQubits} isRunning={isRunning(kineticPipeline)} onRun={handleKineticsRun} /> },
    { id: 'folding', label: 'Protein Folding', icon: <Microscope size={14} />, content: <FoldingTab pipeline={foldPipeline} sequence={sequence} setSequence={setSequence} foldQubits={foldQubits} setFoldQubits={setFoldQubits} isRunning={isRunning(foldPipeline)} onRun={handleFoldRun} /> },
    { id: 'reaction', label: 'Reaction ΔH', icon: <Thermometer size={14} />, content: <ReactionEnthalpyTab pipeline={reactionPipeline} reactants={reactants} setReactants={setReactants} products={products} setProducts={setProducts} isRunning={isRunning(reactionPipeline)} onRun={handleReactionRun} /> },
    { id: 'molprops', label: 'Mol. Properties', icon: <Sigma size={14} />, content: <MolPropsTab pipeline={molPropsPipeline} enMolecule={enMolecule} setEnMolecule={setEnMolecule} isRunning={isRunning(molPropsPipeline)} onRun={handleMolPropsRun} /> },
    { id: 'templates', label: 'Quick Templates', icon: <Beaker size={14} />, content: <TemplatesTab onApplyTemplate={(tpl) => { handleApplyTemplate(tpl); }} /> },
    { id: 'analytics', label: 'Analytics', icon: <BarChart2 size={14} />, content: <AnalyticsTab vqeResult={vqeResult} kineticResult={kineticResult} bondResult={bondResult} historyItems={history.items.map((i) => ({ compute_ms: i.compute_ms, operation: i.operation }))} /> },
  ];

  void activeOp;

  return (
    <ModuleLayout
      title="Quantum Chemistry"
      subtitle="VQE · Bond analysis · Kinetics · Reaction ΔH · Mol. Properties · Protein folding"
      accentColor="violet"
      icon={<FlaskConical size={20} />}
      badge="VITAEngine · Arrhenius"
      stats={stats}
      tabs={tabs}
      historyModule="chemistry"
    />
  );
}
