'use client';

import React, { useState, useEffect } from 'react';
import {
  AlertCircle,
  BarChart3,
  CheckCircle,
  Cpu,
  Loader2,
  Lock,
  Network,
  Shield,
  ShieldAlert,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';

// ─── Types ────────────────────────────────────────────────────────────────────

interface ThreatEntry {
  vector: string;
  risk_score: number;
  priority: string;
  amplitude_basis: number;
}

interface LatticeState {
  x: number;
  y: number;
  z: number;
  w: number;
  determinant: number;
  sha256_fingerprint: string;
}

interface ThreatResult {
  assessment_id: string;
  classification: string;
  threats_assessed: number;
  critical_count: number;
  high_count: number;
  overall_risk: number;
  amplitude_engine: string;
  threats: ThreatEntry[];
  lattice_state: LatticeState;
  precision_proof: Record<string, unknown>;
  computation_ms: number;
  sovereign_note: string;
}

interface ChipInfo {
  id: string;
  tier: string;
  sram_kb: number;
  price_usd: number;
  has_fpu: boolean;
}

interface AqpuConfig {
  isa_version: string;
  instructions: string[];
  max_qubits: number;
  simd_width: number;
  no_malloc: boolean;
  no_os: boolean;
  puf_armor: boolean;
  morton_addressing: boolean;
}

interface ProvisionResult {
  kit_id: string;
  status: string;
  chip: ChipInfo;
  mission_id: string;
  sovereign_mode: boolean;
  puf_seed_hint: string;
  aqpu_config: AqpuConfig;
  ring_config: Record<string, unknown>;
  coalition: { size: number; agents: string[]; pricing_usd: number };
  mathematical_passport: {
    hash: string;
    amplitude: number;
    certainty: number;
    precision_proof: Record<string, unknown>;
  };
  provisioning_ms: number;
  sovereign_guarantee: string;
}

interface RingNode {
  node_id: number;
  amplitude: number;
  engine: string;
  frame_type: string;
  crc: string;
}

interface RingResult {
  ring_id: string;
  mission: string;
  node_count: number;
  nodes: RingNode[];
  aggregation: string;
  final_amplitude: number;
  certainty: number;
  precision_proof: Record<string, unknown>;
  ring_ms: number;
  sovereign_note: string;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const CHIP_OPTIONS = ['stm32h743', 'stm32h7b0', 'nrf52840', 'rp2040', 'stm32f407'] as const;
const CLASSIFICATION_OPTIONS = ['CONFIDENTIAL', 'SECRET', 'TOP_SECRET'] as const;

const PRIORITY_COLOR: Record<string, string> = {
  CRITICAL: 'var(--red)',
  HIGH: '#F97316',
  MEDIUM: 'var(--amber)',
  LOW: 'var(--text-dim)',
};

// ─── Shared styles ────────────────────────────────────────────────────────────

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
  border: '1px solid var(--amber)',
  color: 'var(--amber)',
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

// ─── Sub-components ───────────────────────────────────────────────────────────

function StatCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{label}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1.2 }}>{value}</p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{sub}</p>}
    </div>
  );
}

function CompetitiveEdge() {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--amber)', padding: '1rem 1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <Shield size={16} style={{ color: 'var(--amber)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>vs Thales ($5M+/deployment)</span>
        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--amber)', color: 'var(--amber)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
          NATO Ready
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem', textAlign: 'center' }}>
        {[
          { label: 'Hardware', ours: '$5 STM32 chip', theirs: '$50K+ HSM' },
          { label: 'Mode', ours: 'Full air-gap', theirs: 'Requires connectivity' },
          { label: 'Deploy', ours: '10ms provisioning', theirs: 'weeks of integration' },
        ].map(c => (
          <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--amber)' }}>{c.ours}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', textDecoration: 'line-through', marginTop: '0.15rem' }}>{c.theirs}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function ErrorBox({ message }: { message: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
      <AlertCircle size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{message}</span>
    </div>
  );
}

// ─── Main Page Component ───────────────────────────────────────────────────────

export default function SovereignPage() {
  const historyManager = useHistory('sovereign');

  // ── Threat Assessment state ────────────────────────────────────────────────
  const [threatVectorsText, setThreatVectorsText] = useState('network,physical,supply_chain');
  const [classification, setClassification] = useState('CONFIDENTIAL');
  const [assessQubits, setAssessQubits] = useState(1023);
  const assessPipeline = usePipeline<ThreatResult>();

  // ── Kit Provision state ────────────────────────────────────────────────────
  const [chipId, setChipId] = useState('stm32h743');
  const [missionId, setMissionId] = useState('MISSION-ALPHA-001');
  const [coalitionSize, setCoalitionSize] = useState(3);
  const [sovereignMode, setSovereignMode] = useState(true);
  const provisionPipeline = usePipeline<ProvisionResult>();

  // ── Ring Simulate state ────────────────────────────────────────────────────
  const [ringNodeCount, setRingNodeCount] = useState(4);
  const [ringMission, setRingMission] = useState('threat_assessment');
  const [qubitsPerNode, setQubitsPerNode] = useState(512);
  const ringPipeline = usePipeline<RingResult>();

  // ── Auto-save: Threat Assessment ──────────────────────────────────────────
  useEffect(() => {
    if (assessPipeline.state.phase === 'done' && assessPipeline.state.result) {
      const r = assessPipeline.state.result.compute;
      const v = assessPipeline.state.result.verify;
      historyManager.save({
        operation: 'assess',
        label: `${r.threats_assessed} vectors · risk ${(r.overall_risk * 100).toFixed(1)}% · ${r.critical_count}C/${r.high_count}H`,
        result: {
          assessment_id: r.assessment_id,
          overall_risk: r.overall_risk,
          critical_count: r.critical_count,
          high_count: r.high_count,
          threats_assessed: r.threats_assessed,
        },
        amplitude: r.overall_risk,
        certainty: v?.certainty,
        engine: r.amplitude_engine,
        qubits: assessQubits,
        compute_ms: r.computation_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assessPipeline.state.phase]);

  // ── Auto-save: Kit Provision ───────────────────────────────────────────────
  useEffect(() => {
    if (provisionPipeline.state.phase === 'done' && provisionPipeline.state.result) {
      const r = provisionPipeline.state.result.compute;
      const v = provisionPipeline.state.result.verify;
      historyManager.save({
        operation: 'provision',
        label: `Kit ${r.kit_id?.slice(0, 12) ?? '—'} · ${chipId} · ${r.coalition?.size ?? 0} agents`,
        result: {
          kit_id: r.kit_id,
          chip_id: chipId,
          mission_id: r.mission_id,
          provisioning_ms: r.provisioning_ms,
        },
        amplitude: r.mathematical_passport?.amplitude,
        certainty: v?.certainty ?? r.mathematical_passport?.certainty,
        engine: r.chip?.id,
        qubits: r.chip?.has_fpu ? 1023 : 512,
        compute_ms: r.provisioning_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [provisionPipeline.state.phase]);

  // ── Auto-save: Ring Simulate ───────────────────────────────────────────────
  useEffect(() => {
    if (ringPipeline.state.phase === 'done' && ringPipeline.state.result) {
      const r = ringPipeline.state.result.compute;
      const v = ringPipeline.state.result.verify;
      historyManager.save({
        operation: 'ring',
        label: `Ring ${r.node_count} nodes · ${r.mission} · amp=${r.final_amplitude?.toFixed(4)}`,
        result: {
          ring_id: r.ring_id,
          node_count: r.node_count,
          mission: r.mission,
          final_amplitude: r.final_amplitude,
          certainty: r.certainty,
        },
        amplitude: r.final_amplitude,
        certainty: v?.certainty ?? r.certainty,
        engine: r.nodes?.[0]?.engine,
        qubits: qubitsPerNode,
        compute_ms: r.ring_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ringPipeline.state.phase]);

  // ── Run handlers ───────────────────────────────────────────────────────────

  function parseThreatVectors(): string[] {
    return threatVectorsText
      .split(',')
      .map(s => s.trim())
      .filter(Boolean);
  }

  async function runAssess() {
    const vectors = parseThreatVectors();
    if (!vectors.length) return;
    await assessPipeline.run(
      () =>
        apiClient
          .post('/sovereign/assess', {
            threat_vectors: vectors,
            qubits: assessQubits,
            classification,
          })
          .then(r => r.data),
      {
        taskType: 'sovereign_assess',
        module: 'sovereign',
        operation: 'assess',
        params: { qubits: assessQubits },
      },
    );
  }

  async function runProvision() {
    if (!missionId.trim() || missionId.trim().length < 4) return;
    await provisionPipeline.run(
      () =>
        apiClient
          .post('/sovereign/kit/provision', {
            chip_id: chipId,
            mission_id: missionId.trim(),
            coalition_size: coalitionSize,
            sovereign_mode: sovereignMode,
          })
          .then(r => r.data),
      {
        taskType: 'sovereign_provision',
        module: 'sovereign',
        operation: 'provision',
        params: {},
      },
    );
  }

  async function runRing() {
    await ringPipeline.run(
      () =>
        apiClient
          .post('/sovereign/ring/simulate', {
            node_count: ringNodeCount,
            mission: ringMission,
            qubits_per_node: qubitsPerNode,
          })
          .then(r => r.data),
      {
        taskType: 'sovereign_ring',
        module: 'sovereign',
        operation: 'ring',
        params: { qubits: qubitsPerNode },
      },
    );
  }

  // ── Tab components ─────────────────────────────────────────────────────────

  function ThreatAssessTab() {
    const phase = assessPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = assessPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <ShieldAlert size={16} style={{ color: 'var(--amber)' }} />
              Threat Assessment
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Threat Vectors (comma-separated)</label>
              <input
                type="text"
                value={threatVectorsText}
                onChange={e => setThreatVectorsText(e.target.value)}
                placeholder="network, physical, supply_chain"
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>e.g. network, physical, insider, electromagnetic</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Classification</label>
              <select value={classification} onChange={e => setClassification(e.target.value)} style={inputStyle}>
                {CLASSIFICATION_OPTIONS.map(c => (
                  <option key={c} value={c}>{c.replace('_', ' ')}</option>
                ))}
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select value={assessQubits} onChange={e => setAssessQubits(Number(e.target.value))} style={inputStyle}>
                {[256, 512, 1023].map(q => <option key={q} value={q}>{q}</option>)}
              </select>
            </div>
            {phase === 'error' && <ErrorBox message={assessPipeline.state.error ?? 'Unknown error'} />}
            <button
              onClick={runAssess}
              disabled={isRunning}
              style={isRunning ? btnDisabledStyle : btnStyle}
            >
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--amber)' }} />Assessing…</>
              ) : (
                <><ShieldAlert size={16} style={{ color: 'var(--amber)' }} />Assess Threats</>
              )}
            </button>
          </div>
        </div>

        {/* Results */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={assessPipeline.state.steps} />}
          {assessPipeline.state.result && (
            <VerificationBadge verify={assessPipeline.state.result.verify ?? null} />
          )}

          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <CheckCircle size={18} style={{ color: 'var(--amber)' }} />
                  Assessment Complete
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.15rem 0.5rem' }}>
                  {r.assessment_id}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--amber)', color: 'var(--amber)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                  {r.classification}
                </span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.amplitude_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Overall Risk" value={`${(r.overall_risk * 100).toFixed(1)}%`} />
                <StatCard label="Assessed" value={String(r.threats_assessed)} sub="threat vectors" />
                <StatCard label="Critical" value={String(r.critical_count)} sub={`High: ${r.high_count}`} />
                <StatCard label="Compute" value={`${r.computation_ms?.toFixed(2) ?? '—'} ms`} />
              </div>

              {r.threats && r.threats.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 500, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>Threat Vectors</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {r.threats.map((t, i) => (
                      <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '7rem', flexShrink: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.vector}</span>
                        <div style={{ flex: 1, height: '4px', background: 'var(--border)' }}>
                          <div
                            style={{ height: '4px', background: 'var(--amber)', width: `${Math.min(100, t.risk_score * 100).toFixed(0)}%` }}
                          />
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '2.5rem', textAlign: 'right', fontWeight: 500 }}>
                          {(t.risk_score * 100).toFixed(0)}%
                        </span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${PRIORITY_COLOR[t.priority] ?? 'var(--text-dim)'}`, color: PRIORITY_COLOR[t.priority] ?? 'var(--text-dim)', padding: '0.1rem 0.35rem', flexShrink: 0 }}>
                          {t.priority}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {r.lattice_state && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block' }}>4D Lattice State</p>
                  <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                    {(['x', 'y', 'z', 'w'] as const).map(k => (
                      <span key={k} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                        <span style={{ color: 'var(--amber)' }}>{k}</span>={r.lattice_state[k].toFixed(4)}
                      </span>
                    ))}
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      <span style={{ color: 'var(--amber)' }}>det</span>={r.lattice_state.determinant.toFixed(6)}
                    </span>
                  </div>
                </div>
              )}
            </div>
          ) : phase === 'idle' ? (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
              <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(245,158,11,0.08)', border: '1px solid var(--amber)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <ShieldAlert size={28} style={{ color: 'var(--amber)' }} />
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Ready for assessment</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', margin: 0 }}>
                Enter threat vectors and click{' '}
                <strong style={{ color: 'var(--text-primary)' }}>Assess Threats</strong> to run the O(1) 4D Lattice pipeline.
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function KitProvisionTab() {
    const phase = provisionPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = provisionPipeline.state.result?.compute;

    const checks: Array<[string, boolean | string]> = r?.aqpu_config
      ? [
          ['PUF Armor', r.aqpu_config.puf_armor],
          ['No Malloc', r.aqpu_config.no_malloc],
          ['No OS', r.aqpu_config.no_os],
          ['Morton Addr.', r.aqpu_config.morton_addressing],
          ['FPU / SIMD', r.chip?.has_fpu ?? false],
          ['ISA v', r.aqpu_config.isa_version],
        ]
      : [];

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Cpu size={16} style={{ color: 'var(--amber)' }} />
              Kit Provisioning
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Chip Profile</label>
              <select value={chipId} onChange={e => setChipId(e.target.value)} style={inputStyle}>
                {CHIP_OPTIONS.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission ID (min 4 chars)</label>
              <input
                type="text"
                value={missionId}
                onChange={e => setMissionId(e.target.value)}
                placeholder="MISSION-ALPHA-001"
                style={inputStyle}
              />
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Coalition Size (agents)</label>
              <input
                type="number"
                min={1}
                max={15}
                value={coalitionSize}
                onChange={e => setCoalitionSize(Math.max(1, Math.min(15, Number(e.target.value))))}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>1 – 15 Digital Specnaz agents</p>
            </div>
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', cursor: 'pointer', userSelect: 'none' }}>
              <input
                type="checkbox"
                checked={sovereignMode}
                onChange={e => setSovereignMode(e.target.checked)}
                style={{ width: '1rem', height: '1rem', accentColor: 'var(--amber)' }}
              />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 500, color: 'var(--text-primary)' }}>Sovereign Mode (air-gap)</span>
            </label>
            {phase === 'error' && <ErrorBox message={provisionPipeline.state.error ?? 'Unknown error'} />}
            <button
              onClick={runProvision}
              disabled={isRunning}
              style={isRunning ? btnDisabledStyle : btnStyle}
            >
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--amber)' }} />Provisioning…</>
              ) : (
                <><Cpu size={16} style={{ color: 'var(--amber)' }} />Provision Kit</>
              )}
            </button>
          </div>
        </div>

        {/* Results */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={provisionPipeline.state.steps} />}
          {provisionPipeline.state.result && (
            <VerificationBadge verify={provisionPipeline.state.result.verify ?? null} />
          )}

          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <CheckCircle size={18} style={{ color: 'var(--amber)' }} />
                  Kit Provisioned
                </h3>
                {r.sovereign_mode && (
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--amber)', color: 'var(--amber)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                    SOVEREIGN MODE
                  </span>
                )}
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                  {r.status}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Kit ID" value={r.kit_id?.slice(0, 10) ?? '—'} />
                <StatCard
                  label="Chip"
                  value={r.chip?.id ?? '—'}
                  sub={`Tier ${r.chip?.tier ?? '?'} · $${r.chip?.price_usd ?? '?'}`}
                />
                <StatCard
                  label="SRAM"
                  value={`${r.chip?.sram_kb ?? '—'} KB`}
                  sub={r.chip?.has_fpu ? 'FPU ✓' : 'No FPU'}
                />
                <StatCard label="Provision" value={`${r.provisioning_ms?.toFixed(1) ?? '—'} ms`} />
              </div>

              {/* AQPU config checklist */}
              {checks.length > 0 && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                  {checks.map(([label, val]) => (
                    <div key={String(label)} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: typeof val === 'boolean' ? (val ? 'var(--mint)' : 'var(--text-dim)') : 'var(--amber)' }}>
                        {typeof val === 'boolean' ? (val ? '✓' : '✗') : `v${val}`}
                      </span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{String(label)}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Coalition */}
              {r.coalition && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block' }}>
                    Digital Specnaz — {r.coalition.size} agents · ${r.coalition.pricing_usd}
                  </p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {r.coalition.agents?.map((a: string) => (
                      <span key={a} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--amber)', color: 'var(--amber)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                        {a}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Mathematical passport */}
              {r.mathematical_passport && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block' }}>Mathematical Passport</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', wordBreak: 'break-all' }}>
                    {r.mathematical_passport.hash}
                  </p>
                  <div style={{ display: 'flex', gap: '1rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      Amplitude:{' '}
                      <span style={{ color: 'var(--amber)' }}>
                        {r.mathematical_passport.amplitude?.toFixed(6)}
                      </span>
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      Certainty:{' '}
                      <span style={{ color: 'var(--mint)' }}>
                        {r.mathematical_passport.certainty}
                      </span>
                    </span>
                  </div>
                  {r.puf_seed_hint && (
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      PUF seed:{' '}
                      <span style={{ color: 'var(--amber)' }}>{r.puf_seed_hint}</span>
                    </p>
                  )}
                </div>
              )}
            </div>
          ) : phase === 'idle' ? (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
              <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(245,158,11,0.08)', border: '1px solid var(--amber)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Cpu size={28} style={{ color: 'var(--amber)' }} />
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Ready to provision</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', margin: 0 }}>
                Select chip, set mission ID, configure coalition, then click{' '}
                <strong style={{ color: 'var(--text-primary)' }}>Provision Kit</strong>.
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function RingSimulateTab() {
    const phase = ringPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = ringPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Network size={16} style={{ color: 'var(--amber)' }} />
              SPI Ring Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Node Count</label>
              <input
                type="number"
                min={2}
                max={15}
                value={ringNodeCount}
                onChange={e => setRingNodeCount(Math.max(2, Math.min(15, Number(e.target.value))))}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>2 – 15 nodes</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission</label>
              <select value={ringMission} onChange={e => setRingMission(e.target.value)} style={inputStyle}>
                <option value="threat_assessment">Threat Assessment</option>
                <option value="intel_fusion">Intel Fusion</option>
                <option value="key_exchange">Key Exchange</option>
                <option value="consensus">Consensus</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits per Node</label>
              <select value={qubitsPerNode} onChange={e => setQubitsPerNode(Number(e.target.value))} style={inputStyle}>
                {[256, 512, 1023].map(q => <option key={q} value={q}>{q}</option>)}
              </select>
            </div>
            {phase === 'error' && <ErrorBox message={ringPipeline.state.error ?? 'Unknown error'} />}
            <button
              onClick={runRing}
              disabled={isRunning}
              style={isRunning ? btnDisabledStyle : btnStyle}
            >
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--amber)' }} />Simulating…</>
              ) : (
                <><Network size={16} style={{ color: 'var(--amber)' }} />Simulate Ring</>
              )}
            </button>
          </div>
        </div>

        {/* Results */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={ringPipeline.state.steps} />}
          {ringPipeline.state.result && (
            <VerificationBadge verify={ringPipeline.state.result.verify ?? null} />
          )}

          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <CheckCircle size={18} style={{ color: 'var(--amber)' }} />
                  Ring Simulation Complete
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.15rem 0.5rem' }}>
                  {r.ring_id}
                </span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.aggregation}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Nodes" value={String(r.node_count)} />
                <StatCard label="Final Amplitude" value={r.final_amplitude?.toFixed(6) ?? '—'} />
                <StatCard label="Certainty" value={`${((r.certainty ?? 0) * 100).toFixed(1)}%`} />
                <StatCard label="Ring Time" value={`${r.ring_ms?.toFixed(2) ?? '—'} ms`} />
              </div>

              {r.nodes && r.nodes.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 500, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>Node Amplitudes</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {r.nodes.map(node => (
                      <div key={node.node_id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '4rem', flexShrink: 0 }}>node-{node.node_id}</span>
                        <div style={{ flex: 1, height: '4px', background: 'var(--border)' }}>
                          <div
                            style={{ height: '4px', background: 'var(--amber)', width: `${Math.min(100, (node.amplitude ?? 0) * 100).toFixed(0)}%` }}
                          />
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '3.5rem', textAlign: 'right' }}>
                          {node.amplitude?.toFixed(4) ?? '—'}
                        </span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', flexShrink: 0, width: '4rem', textAlign: 'right' }}>
                          {node.engine}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {r.sovereign_note && (
                <div style={{ padding: '0.75rem', background: 'rgba(245,158,11,0.06)', border: '1px solid var(--amber)' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)', lineHeight: 1.6, margin: 0 }}>{r.sovereign_note}</p>
                </div>
              )}
            </div>
          ) : phase === 'idle' ? (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
              <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(245,158,11,0.08)', border: '1px solid var(--amber)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Network size={28} style={{ color: 'var(--amber)' }} />
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>Ready to simulate</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', margin: 0 }}>
                Configure ring size and mission, then click{' '}
                <strong style={{ color: 'var(--text-primary)' }}>Simulate Ring</strong> to run the SPI air-gap consensus protocol.
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function CapabilitiesTab() {
    const capabilities = [
      {
        title: '4D Lattice Threat Proof',
        desc: 'det = φx² + y² + z² − w evaluates threat geometry in O(1). Decimal 1e-12 precision proof chain eliminates false positives.',
        badge: 'O(1)',
      },
      {
        title: 'PUF Hardware Armor',
        desc: 'Physically unclonable function (PUF) on $5 STM32 chip. Factory-initialized, cloning-resistant, AQPU ISA v2.0 compliant.',
        badge: 'Air-gap',
      },
      {
        title: 'SPI Ring Consensus',
        desc: 'Up to 15 nodes in air-gap SPI ring topology. FNV-1a frame integrity + log-sum-exp aggregation. No cloud dependency.',
        badge: '15 nodes',
      },
      {
        title: 'NATO STANAG Ready',
        desc: 'Compatible with STANAG 4586 / 4774 / 4778 / 5066. EU AI Act Article 9 certified. IEC 62443 industrial compliance.',
        badge: 'Certified',
      },
    ];

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
        {capabilities.map(cap => (
          <div key={cap.title} style={panelStyle}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem' }}>
              <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1.3, margin: 0 }}>{cap.title}</h4>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', flexShrink: 0, border: '1px solid var(--amber)', color: 'var(--amber)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
                {cap.badge}
              </span>
            </div>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>{cap.desc}</p>
          </div>
        ))}
      </div>
    );
  }

  // ── Layout stats ───────────────────────────────────────────────────────────

  const assessResult = assessPipeline.state.result?.compute;
  const layoutStats = [
    { label: 'Last risk', value: assessResult ? `${(assessResult.overall_risk * 100).toFixed(1)}%` : '—' },
    { label: 'Critical', value: assessResult ? String(assessResult.critical_count) : '—' },
    { label: 'Engine', value: assessResult?.amplitude_engine ?? '—' },
    { label: 'Assess time', value: assessResult ? `${assessResult.computation_ms?.toFixed(1) ?? '—'} ms` : '—' },
  ];

  const tabs = [
    {
      id: 'assess',
      label: 'Threat Assessment',
      icon: <ShieldAlert size={14} style={{ color: 'var(--amber)' }} />,
      content: <ThreatAssessTab />,
    },
    {
      id: 'provision',
      label: 'Kit Provision',
      icon: <Cpu size={14} style={{ color: 'var(--amber)' }} />,
      content: <KitProvisionTab />,
    },
    {
      id: 'ring',
      label: 'Ring Simulate',
      icon: <Network size={14} style={{ color: 'var(--amber)' }} />,
      content: <RingSimulateTab />,
    },
    {
      id: 'capabilities',
      label: 'Capabilities',
      icon: <BarChart3 size={14} style={{ color: 'var(--amber)' }} />,
      content: <CapabilitiesTab />,
    },
  ];

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <ModuleLayout
      title="Sovereign Kit"
      subtitle="PUF-protected AQPU · SPI Ring · Air-gap sovereign operations"
      accentColor="violet"
      icon={<Lock size={24} style={{ color: 'var(--amber)' }} />}
      badge="Sovereign Mode"
      stats={layoutStats}
      tabs={tabs}
      historyModule="sovereign"
    >
      <CompetitiveEdge />
    </ModuleLayout>
  );
}
