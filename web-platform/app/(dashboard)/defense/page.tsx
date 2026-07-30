'use client';

import { useState } from 'react';
import {
  AlertCircle,
  CheckCircle,
  ClipboardList,
  Download,
  Eye,
  Key,
  Loader2,
  MapPin,
  Radio,
  Shield,
  ShieldAlert,
  Target,
  TrendingUp,
  Users,
  XCircle,
  Zap,
  BarChart2,
  Cpu,
  Lock,
  Activity,
  Satellite,
  Wifi,
  Antenna,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';
import { GaugeArc, SparkLine, BarChart } from '@/components/module/MiniChart';
import type { TabDef } from '@/components/module/ModuleLayout';

// ── Result interfaces ──────────────────────────────────────────────────────────

interface ThreatResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  threat_level: string;
  threat_score?: number;
  detection_confidence_pct: number;
  events_analyzed: number;
  threats_detected: number;
  threats: Array<{ type: string; severity: string; confidence: number }>;
  attack_patterns: string[];
  recommended_actions: string[];
  avg_decision_time_ms: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface IntelCluster {
  category: string;
  count: number;
  avg_value: number;
  avg_reliability: number;
  quantum_signal_strength: number;
  intelligence_weight: number;
}

interface IntelResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  data_points_analyzed: number;
  patterns_found: number;
  clusters: IntelCluster[];
  anomalies: Array<{ id: string; category: string; value: number; deviation_sigma: number; anomaly_score: number }>;
  confidence_score: number;   // 0–100 (already a percentage)
  intelligence_value: string; // descriptive string e.g. "HIGH — Actionable..."
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface CryptoResult {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  algorithm: string;
  key_bits: number;
  classical_security_bits: number;
  quantum_security_bits: number;
  is_quantum_resistant: boolean;
  shor_vulnerability: string;    // descriptive string
  grover_vulnerability: string;  // descriptive string
  estimated_break_time_classical: string;
  estimated_break_time_quantum: string;
  recommendation: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface PUFResult {
  status: string;
  quantum_engine: string;
  unit_id: string;
  qubits_used: number;
  authenticated: boolean;
  iff_status: string;
  certainty: number;
  puf_response_hash: string;
  intra_hamming_distance: number;
  inter_hamming_distance: number;
  entropy_bits: number;
  air_gap_capable: boolean;
  environment: string;
  computation_time_ms: number;
}

interface UnitSummary {
  unit_id: string;
  unit_type: string;
  readiness_score: number;
  status: 'GREEN' | 'AMBER' | 'RED';
  strength_pct: number;
  ammunition_pct: number;
  fuel_pct: number;
}

interface SitRepResult {
  status: string;
  quantum_engine: string;
  units_assessed: number;
  qubits_used: number;
  overall_readiness_pct: number;
  combat_effectiveness_score: number;
  logistics_score: number;
  comms_reliability_pct: number;
  critical_shortfalls: string[];
  mission_feasibility: string;
  estimated_duration_hours: number;
  recommendations: string[];
  unit_summary: UnitSummary[];
  computation_time_ms: number;
}

interface SystemResult {
  system_id: string;
  platform_type: string;
  loi_claimed: number;
  loi_description: string;
  compliance_score: number;
  certification: string;
  encryption_level: string;
  interface_type: string;
  latency_ms: number;
  meets_loi_requirement: boolean;
}

interface STANAGResult {
  status: string;
  quantum_engine: string;
  systems_assessed: number;
  qubits_used: number;
  avg_compliance_score: number;
  nato_certified_count: number;
  nato_qualified_count: number;
  nato_conditional_count: number;
  non_compliant_count: number;
  interoperability_index: number;
  system_results: SystemResult[];
  recommendations: string[];
  computation_time_ms: number;
}

interface SensorContribution {
  sensor_id: string;
  sensor_type: string;
  raw_pd: number;
  effective_pd: number;
  far: number;
  coverage_km2: number;
  synergy_factor: number;
  contribution_pct: number;
}

interface ISRResult {
  status: string;
  quantum_engine: string;
  sensors_fused: number;
  qubits_used: number;
  fused_pd: number;
  fused_pfa: number;
  combined_coverage_km2: number;
  fusion_efficiency: number;
  intelligence_value_score: number;
  avg_update_rate_hz: number;
  sensor_contributions: SensorContribution[];
  target_type: string;
  environment: string;
  recommendations: string[];
  computation_time_ms: number;
}

interface EmitterAnalysis {
  emitter_id: string;
  frequency_mhz: number;
  band: string;
  power_dbm: number;
  modulation: string;
  bandwidth_mhz: number;
  is_hostile: boolean;
  jamming_effectiveness: number;
  elint_value: number;
  threat_score: number;
  jam_resistant: boolean;
}

interface EWResult {
  status: string;
  quantum_engine: string;
  emitters_analyzed: number;
  qubits_used: number;
  spectrum_congestion_pct: number;
  hostile_emitter_count: number;
  avg_jamming_effectiveness: number;
  elint_value_score: number;
  band_distribution: Record<string, number>;
  emitter_analysis: EmitterAnalysis[];
  ew_effectiveness: string;
  recommendations: string[];
  computation_time_ms: number;
}

// ── Shared style objects ───────────────────────────────────────────────────────

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-elevated)',
  border: '1px solid var(--border)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.75rem',
  padding: '0.45rem 0.6rem',
  outline: 'none',
  boxSizing: 'border-box',
};

const QUBIT_OPTIONS = [256, 512, 1023] as const;

const THREAT_VECTORS = [
  'cyber_intrusion',
  'physical_access',
  'supply_chain',
  'insider_threat',
  'electronic_warfare',
  'kinetic',
] as const;

// ── Sub-components ─────────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  sub,
  danger,
  success,
  muted,
}: {
  label: string;
  value: string;
  sub?: string;
  danger?: boolean;
  success?: boolean;
  muted?: boolean;
}) {
  const valueColor = danger
    ? 'var(--red)'
    : success
    ? 'var(--mint)'
    : muted
    ? 'var(--text-dim)'
    : 'var(--text-primary)';
  const borderColor = danger ? 'var(--red)' : success ? 'var(--mint)' : 'var(--border)';
  return (
    <div style={{ background: 'var(--bg-void)', border: `1px solid ${borderColor}`, padding: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.25rem' }}>{label}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: valueColor, lineHeight: 1.2 }}>{value}</p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>{sub}</p>}
    </div>
  );
}

function ThreatLevelBadge({ level }: { level: string }) {
  const colorMap: Record<string, string> = {
    LOW: 'var(--mint)', MEDIUM: '#fbbf24', HIGH: '#fb923c', CRITICAL: 'var(--red)',
  };
  const color = colorMap[level] ?? colorMap.LOW;
  return (
    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${color}`, color, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
      {level === 'CRITICAL' && <span style={{ marginRight: '0.25rem' }}>⚠</span>}
      {level}
    </span>
  );
}

function FeasibilityBadge({ level }: { level: string }) {
  const colorMap: Record<string, string> = {
    GO: 'var(--mint)', CONDITIONAL: '#fbbf24', NO_GO: 'var(--red)',
  };
  const color = colorMap[level] ?? 'var(--text-dim)';
  return (
    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', border: `2px solid ${color}`, color, padding: '0.3rem 0.9rem', letterSpacing: '0.08em', fontWeight: 900 }}>
      {level.replace('_', '-')}
    </span>
  );
}

function ReadinessStatusDot({ status }: { status: string }) {
  const color = status === 'GREEN' ? 'var(--mint)' : status === 'AMBER' ? '#fbbf24' : 'var(--red)';
  return <span style={{ display: 'inline-block', width: '0.5rem', height: '0.5rem', borderRadius: '50%', background: color, flexShrink: 0 }} />;
}

function EngineBadge({ label }: { label: string }) {
  return (
    <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
      {label}
    </span>
  );
}

function ClassifiedBanner({ classification }: { classification: string }) {
  if (classification === 'UNCLASSIFIED') return null;
  const isTopSecret = classification === 'TOP_SECRET';
  return (
    <div style={{ textAlign: 'center', padding: '0.4rem 1rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.08em', background: isTopSecret ? 'var(--red)' : 'var(--amber)', color: isTopSecret ? '#fff' : '#000' }}>
      {'⚠'} {classification.replace(/_/g, ' ')} — AUTHORIZED PERSONNEL ONLY
    </div>
  );
}

function RunButton({ loading, disabled, icon: Icon, loadingText, text }: {
  loading: boolean; disabled?: boolean; icon: React.ElementType; loadingText: string; text: string;
}) {
  return (
    <button
      type="submit"
      disabled={loading || disabled}
      style={{ width: '100%', padding: '0.65rem 1.25rem', background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', cursor: loading || disabled ? 'not-allowed' : 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', opacity: loading || disabled ? 0.5 : 1 }}
    >
      {loading ? (
        <><Loader2 size={16} style={{ color: 'var(--red)' }} />{loadingText}</>
      ) : (
        <><Icon size={16} style={{ color: 'var(--red)' }} />{text}</>
      )}
    </button>
  );
}

function SliderField({ label, value, onChange, min = 0, max = 100, unit = '%' }: {
  label: string; value: number; onChange: (v: number) => void; min?: number; max?: number; unit?: string;
}) {
  const pct = ((value - min) / (max - min)) * 100;
  const color = value >= 75 ? 'var(--mint)' : value >= 50 ? '#fbbf24' : 'var(--red)';
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>{label}</label>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color }}>{value}{unit}</span>
      </div>
      <div style={{ position: 'relative', height: '4px', background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
        <div style={{ position: 'absolute', left: 0, top: 0, height: '100%', width: `${pct}%`, background: color }} />
      </div>
      <input
        type="range"
        min={min}
        max={max}
        value={value}
        onChange={e => onChange(Number(e.target.value))}
        style={{ width: '100%', opacity: 0, position: 'relative', marginTop: '-4px', cursor: 'pointer', height: '16px' }}
      />
    </div>
  );
}

// ── Main component ─────────────────────────────────────────────────────────────

export default function DefensePage() {
  // ── Threat state ──
  const [selectedVectors, setSelectedVectors] = useState<string[]>(['cyber_intrusion', 'physical_access']);
  const [threatQubits, setThreatQubits] = useState<number>(1023);
  const [classification, setClassification] = useState<string>('SECRET');

  // ── Intel state ──
  const [nAgents, setNAgents] = useState<number>(13);
  const [mission, setMission] = useState<string>('recon');
  const [intelQubits, setIntelQubits] = useState<number>(1023);

  // ── Crypto state ──
  const [nKeys, setNKeys] = useState<number>(100);
  const [algorithm, setAlgorithm] = useState<string>('KYBER-1024');
  const [cryptoQubits, setCryptoQubits] = useState<number>(512);

  // ── PUF state ──
  const [unitId, setUnitId] = useState<string>('UNIT-001');
  const [pufEnvironment, setPufEnvironment] = useState<string>('field');
  const [pufClassification, setPufClassification] = useState<string>('SECRET');
  const [pufChallengeBits, setPufChallengeBits] = useState<number>(256);
  const [pufCrps, setPufCrps] = useState<number>(8);

  // ── SitRep state ──
  const [sitrepUnits, setSitrepUnits] = useState<number>(10);
  const [sitrepMission, setSitrepMission] = useState<string>('defensive');
  const [sitrepArea, setSitrepArea] = useState<string>('open_terrain');
  const [sitrepThreat, setSitrepThreat] = useState<string>('MEDIUM');
  const [sitrepStrength, setSitrepStrength] = useState<number>(85);
  const [sitrepAmmo, setSitrepAmmo] = useState<number>(80);
  const [sitrepFuel, setSitrepFuel] = useState<number>(75);
  const [sitrepMedical, setSitrepMedical] = useState<number>(90);
  const [sitrepCommsPct, setSitrepCommsPct] = useState<number>(90);

  // ── STANAG state ──
  const [nSystems, setNSystems] = useState<number>(5);
  const [stanagLoi, setStanagLoi] = useState<number>(3);
  const [stanagEnc, setStanagEnc] = useState<string>('AES-256');

  // ── ISR state ──
  const [nSensors, setNSensors] = useState<number>(4);
  const [isrTarget, setIsrTarget] = useState<string>('vehicle');
  const [isrEnv, setIsrEnv] = useState<string>('clear');

  // ── EW state ──
  const [nEmitters, setNEmitters] = useState<number>(8);
  const [ewMission, setEwMission] = useState<string>('elint');
  const [jammerPower, setJammerPower] = useState<number>(40);

  // ── Pipelines ──
  const threatPipeline    = usePipeline<ThreatResult>();
  const intelPipeline     = usePipeline<IntelResult>();
  const cryptoPipeline    = usePipeline<CryptoResult>();
  const pufPipeline       = usePipeline<PUFResult>();
  const sitrepPipeline    = usePipeline<SitRepResult>();
  const stanagPipeline    = usePipeline<STANAGResult>();
  const isrPipeline       = usePipeline<ISRResult>();
  const ewPipeline        = usePipeline<EWResult>();

  // ── History ──
  const history = useHistory('defense');

  // ── Derived ──
  const threatResult  = threatPipeline.state.result?.compute  ?? null;
  const intelResult   = intelPipeline.state.result?.compute   ?? null;
  const cryptoResult  = cryptoPipeline.state.result?.compute  ?? null;
  const sitrepResult  = sitrepPipeline.state.result?.compute  ?? null;

  const isRunning = (p: { state: { phase: string } }) =>
    p.state.phase === 'computing' || p.state.phase === 'verifying' || p.state.phase === 'certifying';

  // ── Handlers ──────────────────────────────────────────────────────────────────

  function toggleVector(v: string) {
    setSelectedVectors(prev => prev.includes(v) ? prev.filter(x => x !== v) : [...prev, v]);
  }

  async function handleThreat(e: React.FormEvent) {
    e.preventDefault();
    const count = Math.max(selectedVectors.length * 50, 100);
    const events = Array.from({ length: count }, (_, i) => {
      const cat = selectedVectors[i % selectedVectors.length] ?? 'cyber_intrusion';
      const h = ((i * 2654435761) >>> 0) % 65536;
      return {
        event_id: `EVT-${String(i + 1).padStart(6, '0')}`,
        source_ip: `${10 + (h % 245)}.${h % 256}.${(h >> 8) % 256}.${(h >> 4) % 256}`,
        dest_port: [80, 443, 22, 3389, 53][h % 5],
        protocol: ['TCP', 'UDP', 'ICMP'][h % 3],
        bytes_transferred: 100 + h * 3,
        duration_ms: 10 + h % 5000,
        packets_per_sec: parseFloat((1 + (h % 10000) * 0.1).toFixed(1)),
        is_encrypted: h % 2 === 0,
        geo_country: ['UA', 'RU', 'CN', 'US', 'DE'][h % 5],
        flags: cat === 'cyber_intrusion' ? ['SYN', 'RST'] : null,
      };
    });
    const depthMap: Record<string, string> = { TOP_SECRET: 'deep', SECRET: 'deep', CONFIDENTIAL: 'standard', UNCLASSIFIED: 'quick' };
    await threatPipeline.run(
      () => apiClient.post('/defense/threat', { events, analysis_depth: depthMap[classification] ?? 'standard', threat_categories: selectedVectors }).then(r => r.data),
      { taskType: 'defense_threat', module: 'defense', operation: 'threat', params: { n_events: count, vectors: selectedVectors.length } }
    );
    const r = threatPipeline.state.result?.compute;
    if (r) {
      await history.save({
        operation: 'threat',
        label: `Threat level: ${r.threat_level} · ${r.detection_confidence_pct?.toFixed(1)}%`,
        amplitude: r.precision_proof?.amplitude,
        engine: r.quantum_engine,
        qubits: r.qubits_used,
        compute_ms: r.computation_time_ms,
        verified: !!threatPipeline.state.result?.verify?.verified,
        cert_id: threatPipeline.state.result?.verify?.certificate_id ?? undefined,
      });
    }
  }

  async function handleIntel(e: React.FormEvent) {
    e.preventDefault();
    const count = Math.min(nAgents * 20, 500);
    const missionToType: Record<string, string> = { recon: 'pattern', surveillance: 'cluster', intercept: 'correlation', analysis: 'anomaly' };
    const data_points = Array.from({ length: count }, (_, i) => {
      const h = ((i * 2654435761) >>> 0) % 65536;
      const cats = ['signal', 'imagery', 'humint', 'osint', 'sigint'] as const;
      return {
        id: `DP-${String(i + 1).padStart(5, '0')}`,
        category: cats[i % cats.length],
        raw_value: parseFloat(((h % 1000) / 1000).toFixed(4)),
        source_reliability: parseFloat((0.5 + (h % 50) / 100).toFixed(2)),
        timestamp_unix: Math.floor(Date.now() / 1000) - i * 60,
        geo_lat: parseFloat((46 + (h % 10) * 0.1).toFixed(4)),
        geo_lon: parseFloat((30 + (h % 10) * 0.1).toFixed(4)),
      };
    });
    await intelPipeline.run(
      () => apiClient.post('/defense/intel', { data_points, analysis_type: missionToType[mission] ?? 'pattern', classification_level: classification.toLowerCase() }).then(r => r.data),
      { taskType: 'defense_intel', module: 'defense', operation: 'intel', params: { n_data_points: count, mission } }
    );
    const r = intelPipeline.state.result?.compute;
    if (r) {
      await history.save({
        operation: 'intel',
        label: `Intel: ${r.intelligence_value?.slice(0, 30)} · confidence ${r.confidence_score?.toFixed(1)}%`,
        engine: r.quantum_engine,
        qubits: r.qubits_used,
        compute_ms: r.computation_time_ms,
        verified: !!intelPipeline.state.result?.verify?.verified,
        cert_id: intelPipeline.state.result?.verify?.certificate_id ?? undefined,
      });
    }
  }

  async function handleCrypto(e: React.FormEvent) {
    e.preventDefault();
    const keyBitsMap: Record<string, number> = {
      'RSA-2048': 2048, 'RSA-4096': 4096, 'AES-256': 256,
      'ECC-256': 256, 'ECC-521': 521,
      'KYBER-512': 512, 'KYBER-768': 768, 'KYBER-1024': 1024, 'FIPS-203': 768,
    };
    await cryptoPipeline.run(
      () => apiClient.post('/defense/crypto', { algorithm, key_bits: keyBitsMap[algorithm] ?? 256, assess_quantum_resistance: true }).then(r => r.data),
      { taskType: 'defense_crypto', module: 'defense', operation: 'crypto', params: { algorithm } }
    );
    const r = cryptoPipeline.state.result?.compute;
    if (r) {
      await history.save({
        operation: 'crypto',
        label: `Crypto: ${r.algorithm} — ${r.is_quantum_resistant ? 'Quantum-Safe' : 'VULNERABLE'}`,
        amplitude: r.precision_proof?.amplitude,
        engine: r.quantum_engine,
        qubits: r.qubits_used,
        compute_ms: r.computation_time_ms,
        verified: !!cryptoPipeline.state.result?.verify?.verified,
        cert_id: cryptoPipeline.state.result?.verify?.certificate_id ?? undefined,
      });
    }
  }

  async function handlePuf(e: React.FormEvent) {
    e.preventDefault();
    await pufPipeline.run(
      () => apiClient.post('/defense/puf', {
        unit_id: unitId,
        challenge_bits: pufChallengeBits,
        environment: pufEnvironment,
        classification: pufClassification,
        num_challenge_response_pairs: pufCrps,
      }).then(r => r.data),
      { taskType: 'defense_puf', module: 'defense', operation: 'puf', params: { unit_id: unitId } }
    );
    const r = pufPipeline.state.result?.compute;
    if (r) {
      await history.save({
        operation: 'puf',
        label: `PUF: ${r.unit_id} — ${r.iff_status} (${(r.certainty * 100).toFixed(1)}%)`,
        certainty: r.certainty,
        engine: r.quantum_engine,
        qubits: r.qubits_used,
        compute_ms: r.computation_time_ms,
        verified: r.authenticated,
      });
    }
  }

  async function handleSitrep(e: React.FormEvent) {
    e.preventDefault();
    const UNIT_TYPES = ['infantry', 'armor', 'artillery', 'logistics', 'medical'] as const;
    const units = Array.from({ length: sitrepUnits }, (_, i) => {
      const vary = (base: number) => Math.min(100, Math.max(0, base + ((i * 17 + 3) % 21) - 10));
      return {
        unit_id: `UNIT-${String(i + 1).padStart(3, '0')}`,
        unit_type: UNIT_TYPES[i % UNIT_TYPES.length],
        strength_pct: vary(sitrepStrength),
        ammunition_pct: vary(sitrepAmmo),
        fuel_pct: vary(sitrepFuel),
        comms_operational: i < Math.round(sitrepUnits * sitrepCommsPct / 100),
        medical_capacity_pct: vary(sitrepMedical),
      };
    });
    await sitrepPipeline.run(
      () => apiClient.post('/defense/sitrep', {
        units,
        mission_type: sitrepMission,
        operational_area: sitrepArea,
        threat_level: sitrepThreat,
      }).then(r => r.data),
      { taskType: 'defense_sitrep', module: 'defense', operation: 'sitrep', params: { n_units: sitrepUnits, mission: sitrepMission } }
    );
    const r = sitrepPipeline.state.result?.compute;
    if (r) {
      await history.save({
        operation: 'sitrep',
        label: `SitRep: ${r.mission_feasibility} · ${r.overall_readiness_pct.toFixed(1)}% ready · ${r.units_assessed} units`,
        engine: r.quantum_engine,
        qubits: r.qubits_used,
        compute_ms: r.computation_time_ms,
        verified: !!sitrepPipeline.state.result?.verify?.verified,
        cert_id: sitrepPipeline.state.result?.verify?.certificate_id ?? undefined,
      });
    }
  }

  // ── Threat form content ────────────────────────────────────────────────────────

  const threatContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <form onSubmit={handleThreat} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <ShieldAlert size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>Threat Assessment</h3>
        </div>

        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Threat Vectors</label>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
            {THREAT_VECTORS.map(v => (
              <label key={v} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
                <input type="checkbox" checked={selectedVectors.includes(v)} onChange={() => toggleVector(v)} style={{ accentColor: 'var(--red)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{v.replace(/_/g, ' ')}</span>
              </label>
            ))}
          </div>
        </div>

        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
          <select value={threatQubits} onChange={e => setThreatQubits(Number(e.target.value))} style={inputStyle}>
            {QUBIT_OPTIONS.map(q => <option key={q} value={q}>{q.toLocaleString()} qubits</option>)}
          </select>
        </div>

        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Classification</label>
          <select value={classification} onChange={e => setClassification(e.target.value)} style={inputStyle}>
            {['UNCLASSIFIED', 'CONFIDENTIAL', 'SECRET', 'TOP_SECRET'].map(c => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>

        {threatPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />{threatPipeline.state.error}
          </div>
        )}
        <RunButton loading={isRunning(threatPipeline)} disabled={selectedVectors.length === 0} icon={Target} loadingText="Analyzing…" text="Run Threat Assessment" />
      </form>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {threatPipeline.state.phase === 'idle' && (
          <div style={{ minHeight: '280px', border: '2px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.75rem' }}>
            <ShieldAlert size={40} style={{ opacity: 0.3 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Configure threat vectors and run assessment</p>
          </div>
        )}
        {threatPipeline.state.phase !== 'idle' && <PipelineProgress steps={threatPipeline.state.steps} />}
        {threatPipeline.state.result?.verify && <VerificationBadge verify={threatPipeline.state.result.verify} />}
        {threatPipeline.state.result && (() => {
          const r = threatPipeline.state.result.compute;
          return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <ClassifiedBanner classification={classification} />
              <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Threat Assessment Report</span>
                  <EngineBadge label={r.quantum_engine} />
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem', padding: '0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Overall Threat Level</span>
                  <ThreatLevelBadge level={r.threat_level} />
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{r.computation_time_ms?.toFixed(1)}ms</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Detection Confidence" value={`${r.detection_confidence_pct?.toFixed(1)}%`} success={r.detection_confidence_pct > 80} />
                  <StatCard label="Events Analyzed" value={(r.events_analyzed ?? 0).toLocaleString()} />
                  <StatCard label="Threats Detected" value={String(r.threats_detected ?? 0)} danger={(r.threats_detected ?? 0) > 0} success={(r.threats_detected ?? 0) === 0} />
                  <StatCard label="Qubits Used" value={r.qubits_used?.toLocaleString()} muted />
                </div>
              </div>
              {r.recommended_actions?.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--red)', padding: '1.25rem' }}>
                  <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem' }}>
                    <AlertCircle size={16} style={{ color: 'var(--red)' }} />Recommended Actions
                  </h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {r.recommended_actions.map((action, i) => (
                      <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.625rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                        <span style={{ flexShrink: 0, width: '1.25rem', height: '1.25rem', background: 'rgba(239,68,68,0.15)', color: 'var(--red)', fontSize: '0.55rem', fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '1px solid var(--red)' }}>{i + 1}</span>
                        <span style={{ color: 'var(--text-primary)', lineHeight: 1.4 }}>{action}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {r.precision_proof && (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.5rem 1rem', display: 'flex', alignItems: 'center', gap: '1rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                  <Download size={14} style={{ color: 'var(--text-dim)' }} />
                  <span>Amplitude: <strong style={{ color: 'var(--text-primary)' }}>{r.precision_proof.amplitude?.toFixed(6)}</strong></span>
                  <span>Certainty: <strong style={{ color: 'var(--text-primary)' }}>{r.precision_proof.certainty}</strong></span>
                </div>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );

  // ── Intel form content ────────────────────────────────────────────────────────

  const intelContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <form onSubmit={handleIntel} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Eye size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>Intelligence Analysis</h3>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Agents Deployed (1–50)</label>
          <input type="number" min={1} max={50} value={nAgents} onChange={e => setNAgents(Math.min(50, Math.max(1, Number(e.target.value))))} style={inputStyle} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission Type</label>
          <select value={mission} onChange={e => setMission(e.target.value)} style={inputStyle}>
            {['recon', 'surveillance', 'counter_intel', 'cyber_ops'].map(m => <option key={m} value={m}>{m.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
          <select value={intelQubits} onChange={e => setIntelQubits(Number(e.target.value))} style={inputStyle}>
            {QUBIT_OPTIONS.map(q => <option key={q} value={q}>{q.toLocaleString()} qubits</option>)}
          </select>
        </div>
        {intelPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />{intelPipeline.state.error}
          </div>
        )}
        <RunButton loading={isRunning(intelPipeline)} icon={Eye} loadingText="Deploying…" text="Deploy Agents" />
      </form>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {intelPipeline.state.phase === 'idle' && (
          <div style={{ minHeight: '280px', border: '2px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.75rem' }}>
            <Eye size={40} style={{ opacity: 0.3 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Configure and deploy Digital Specnaz agents</p>
          </div>
        )}
        {intelPipeline.state.phase !== 'idle' && <PipelineProgress steps={intelPipeline.state.steps} />}
        {intelPipeline.state.result?.verify && <VerificationBadge verify={intelPipeline.state.result.verify} />}
        {intelPipeline.state.result && (() => {
          const r = intelPipeline.state.result.compute;
          const clustersCount = r.clusters?.length ?? 0;
          const anomaliesCount = r.anomalies?.length ?? 0;
          return (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Intelligence Report</span>
                <EngineBadge label={r.quantum_engine} />
              </div>

              {/* Intelligence value assessment banner */}
              <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>
                {r.intelligence_value}
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Data Points" value={(r.data_points_analyzed ?? 0).toLocaleString()} />
                <StatCard label="Confidence" value={`${r.confidence_score?.toFixed(1)}%`} success={(r.confidence_score ?? 0) > 85} danger={(r.confidence_score ?? 0) < 60} />
                <StatCard label="Patterns Found" value={String(r.patterns_found ?? 0)} success={(r.patterns_found ?? 0) > 0} />
                <StatCard label="Clusters" value={String(clustersCount)} success={clustersCount > 0} />
                <StatCard label="Anomalies" value={String(anomaliesCount)} danger={anomaliesCount > 0} success={anomaliesCount === 0} />
                <StatCard label="Compute Time" value={`${r.computation_time_ms?.toFixed(1)}ms`} muted />
              </div>

              {r.clusters && r.clusters.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.5rem' }}>Top Signal Clusters</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                    {r.clusters.slice(0, 4).map((c, i) => (
                      <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.35rem 0.6rem' }}>
                        <span style={{ color: 'var(--text-dim)', textTransform: 'uppercase', width: '4rem', flexShrink: 0 }}>{c.category}</span>
                        <span style={{ color: 'var(--text-primary)' }}>{c.count} pts</span>
                        <span style={{ marginLeft: 'auto', color: 'var(--red)', fontWeight: 700 }}>sig {c.quantum_signal_strength?.toFixed(4)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {r.precision_proof && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                  <span>Amplitude: <strong style={{ color: 'var(--text-primary)' }}>{r.precision_proof.amplitude?.toFixed(6)}</strong></span>
                  <span>Certainty: <strong style={{ color: 'var(--text-primary)' }}>{r.precision_proof.certainty}</strong></span>
                </div>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );

  // ── Crypto form content ───────────────────────────────────────────────────────

  const cryptoContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <form onSubmit={handleCrypto} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Key size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>Crypto Verification</h3>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Keys to Verify (1–10 000)</label>
          <input type="number" min={1} max={10000} value={nKeys} onChange={e => setNKeys(Math.min(10000, Math.max(1, Number(e.target.value))))} style={inputStyle} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Algorithm</label>
          <select value={algorithm} onChange={e => setAlgorithm(e.target.value)} style={inputStyle}>
            {['KYBER-512', 'KYBER-768', 'KYBER-1024', 'FIPS-203', 'AES-256', 'RSA-2048', 'RSA-4096', 'ECC-256'].map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
          <select value={cryptoQubits} onChange={e => setCryptoQubits(Number(e.target.value))} style={inputStyle}>
            {QUBIT_OPTIONS.map(q => <option key={q} value={q}>{q.toLocaleString()} qubits</option>)}
          </select>
        </div>
        {cryptoPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />{cryptoPipeline.state.error}
          </div>
        )}
        <RunButton loading={isRunning(cryptoPipeline)} icon={Key} loadingText="Verifying…" text="Verify Keys" />
      </form>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {cryptoPipeline.state.phase === 'idle' && (
          <div style={{ minHeight: '280px', border: '2px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.75rem' }}>
            <Lock size={40} style={{ opacity: 0.3 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Configure cryptographic parameters</p>
          </div>
        )}
        {cryptoPipeline.state.phase !== 'idle' && <PipelineProgress steps={cryptoPipeline.state.steps} />}
        {cryptoPipeline.state.result?.verify && <VerificationBadge verify={cryptoPipeline.state.result.verify} />}
        {cryptoPipeline.state.result && (() => {
          const r = cryptoPipeline.state.result.compute;
          return (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Cryptographic Verification Report</span>
                <EngineBadge label={r.quantum_engine} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Classical Bits" value={String(r.classical_security_bits ?? 0)} success={(r.classical_security_bits ?? 0) >= 128} />
                <StatCard label="Quantum Bits" value={String(r.quantum_security_bits ?? 0)} success={(r.quantum_security_bits ?? 0) >= 64} danger={(r.quantum_security_bits ?? 0) < 64} />
                <StatCard label="Quantum Safe" value={r.is_quantum_resistant ? 'YES' : 'NO'} success={r.is_quantum_resistant} danger={!r.is_quantum_resistant} />
                <StatCard label="Break Time" value={r.estimated_break_time_quantum?.slice(0, 12) ?? '—'} muted />
              </div>

              {/* Shor/Grover assessment as text */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.4rem 0.6rem' }}>
                  <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>Shor: </span>{r.shor_vulnerability}
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.4rem 0.6rem' }}>
                  <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>Grover: </span>{r.grover_vulnerability}
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.45rem 0.75rem' }}>
                <Key size={14} style={{ color: 'var(--text-dim)' }} />
                Algorithm: <strong style={{ color: 'var(--text-primary)', marginLeft: '0.25rem' }}>{r.algorithm}</strong>
                <span style={{ marginLeft: 'auto' }}>{r.computation_time_ms?.toFixed(1)}ms · {r.qubits_used?.toLocaleString()} qubits</span>
              </div>

              {!r.is_quantum_resistant && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)' }}>
                  <XCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />
                  NOT quantum-resistant — {r.recommendation?.slice(0, 80)}
                </div>
              )}
            </div>
          );
        })()}
      </div>
    </div>
  );

  // ── PUF form content ──────────────────────────────────────────────────────────

  const pufContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <form onSubmit={handlePuf} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Radio size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>PUF Authentication</h3>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '-0.5rem' }}>SRAM Physical Unclonable Function · STANAG 4774 · NIST SP 800-193</p>

        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Unit ID</label>
          <input type="text" value={unitId} onChange={e => setUnitId(e.target.value)} placeholder="UNIT-001" style={inputStyle} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Environment</label>
          <select value={pufEnvironment} onChange={e => setPufEnvironment(e.target.value)} style={inputStyle}>
            {['field', 'base', 'exercise', 'simulation'].map(v => <option key={v} value={v}>{v}</option>)}
          </select>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Classification</label>
          <select value={pufClassification} onChange={e => setPufClassification(e.target.value)} style={inputStyle}>
            {['UNCLASSIFIED', 'CONFIDENTIAL', 'SECRET', 'TOP_SECRET'].map(c => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Challenge Bits</label>
            <select value={pufChallengeBits} onChange={e => setPufChallengeBits(Number(e.target.value))} style={inputStyle}>
              {[64, 128, 256, 512, 1024].map(b => <option key={b} value={b}>{b}</option>)}
            </select>
          </div>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>CRP Pairs</label>
            <select value={pufCrps} onChange={e => setPufCrps(Number(e.target.value))} style={inputStyle}>
              {[1, 4, 8, 16, 32, 64].map(n => <option key={n} value={n}>{n}</option>)}
            </select>
          </div>
        </div>

        {pufPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />{pufPipeline.state.error}
          </div>
        )}
        <RunButton loading={isRunning(pufPipeline)} disabled={!unitId.trim()} icon={Radio} loadingText="Authenticating…" text="Authenticate Unit" />
      </form>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {pufPipeline.state.phase === 'idle' && (
          <div style={{ minHeight: '280px', border: '2px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.75rem' }}>
            <Radio size={40} style={{ opacity: 0.3 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Enter unit credentials to authenticate</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', maxWidth: '240px' }}>IFF verification confirms FRIEND/UNKNOWN/FOE via challenge-response PUF</p>
          </div>
        )}
        {pufPipeline.state.phase !== 'idle' && <PipelineProgress steps={pufPipeline.state.steps} />}
        {pufPipeline.state.result?.verify && <VerificationBadge verify={pufPipeline.state.result.verify} />}
        {pufPipeline.state.result && (() => {
          const r = pufPipeline.state.result.compute;
          const iffColor = r.iff_status === 'FRIEND' ? 'var(--mint)' : r.iff_status === 'UNKNOWN' ? '#fbbf24' : 'var(--red)';
          return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div style={{ padding: '1rem', border: `2px solid ${iffColor}`, background: r.authenticated ? 'rgba(0,255,133,0.06)' : 'rgba(239,68,68,0.08)', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                {r.authenticated ? <CheckCircle size={28} style={{ color: 'var(--mint)', flexShrink: 0 }} /> : <XCircle size={28} style={{ color: 'var(--red)', flexShrink: 0 }} />}
                <div style={{ flex: 1 }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontWeight: 900, fontSize: '1rem', color: iffColor, letterSpacing: '0.05em' }}>{r.iff_status}</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>Unit: {r.unit_id} · {r.environment}</p>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: iffColor }}>{(r.certainty * 100).toFixed(2)}%</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>certainty</p>
                </div>
              </div>

              <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
                  <Radio size={16} style={{ color: 'var(--text-dim)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>PUF Hamming Distance Metrics</span>
                  <EngineBadge label={r.quantum_engine} />
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem', marginBottom: '0.75rem' }}>
                  <StatCard label="Intra-HD (stability)" value={r.intra_hamming_distance?.toFixed(4)} success={r.intra_hamming_distance < 0.10} danger={r.intra_hamming_distance >= 0.10} sub="< 0.10 = genuine" />
                  <StatCard label="Inter-HD (uniqueness)" value={r.inter_hamming_distance?.toFixed(4)} success={r.inter_hamming_distance >= 0.45} danger={r.inter_hamming_distance < 0.45} sub="≈ 0.50 = ideal" />
                  <StatCard label="Entropy Bits" value={r.entropy_bits?.toFixed(1)} success={r.entropy_bits > 100} muted={r.entropy_bits <= 100} />
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Air-Gap Capable" value={r.air_gap_capable ? 'YES' : 'NO'} success={r.air_gap_capable} />
                  <StatCard label="Qubits Used" value={r.qubits_used?.toLocaleString()} muted />
                  <StatCard label="Compute Time" value={`${r.computation_time_ms?.toFixed(2)}ms`} muted />
                </div>
                <div style={{ marginTop: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', wordBreak: 'break-all' }}>
                  PUF Hash: <span style={{ color: 'var(--text-primary)' }}>{r.puf_response_hash}</span>
                </div>
              </div>
            </div>
          );
        })()}
      </div>
    </div>
  );

  // ── SitRep form content ───────────────────────────────────────────────────────

  const sitrepContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <form onSubmit={handleSitrep} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <ClipboardList size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', margin: 0 }}>Force Readiness Assessment</h3>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '-0.5rem' }}>NATO ATP-3.2 · FM 6-0 · STANAG 2014 · fog-of-war O(1) correction</p>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Units (1–5000)</label>
            <input type="number" min={1} max={5000} value={sitrepUnits} onChange={e => setSitrepUnits(Math.min(5000, Math.max(1, Number(e.target.value))))} style={inputStyle} />
          </div>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission Type</label>
            <select value={sitrepMission} onChange={e => setSitrepMission(e.target.value)} style={inputStyle}>
              {['offensive', 'defensive', 'recon', 'logistics', 'cyber', 'medevac'].map(m => <option key={m} value={m}>{m}</option>)}
            </select>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Operational Area</label>
            <select value={sitrepArea} onChange={e => setSitrepArea(e.target.value)} style={inputStyle}>
              {['urban', 'open_terrain', 'mountain', 'maritime', 'cyberspace', 'arctic'].map(a => <option key={a} value={a}>{a.replace('_', ' ')}</option>)}
            </select>
          </div>
          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Threat Level</label>
            <select value={sitrepThreat} onChange={e => setSitrepThreat(e.target.value)} style={inputStyle}>
              {['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Force Status (avg across units)</p>
          <SliderField label="Personnel Strength" value={sitrepStrength} onChange={setSitrepStrength} />
          <SliderField label="Ammunition" value={sitrepAmmo} onChange={setSitrepAmmo} />
          <SliderField label="Fuel" value={sitrepFuel} onChange={setSitrepFuel} />
          <SliderField label="Medical Capacity" value={sitrepMedical} onChange={setSitrepMedical} />
          <SliderField label="Comms Operational" value={sitrepCommsPct} onChange={setSitrepCommsPct} />
        </div>

        {sitrepPipeline.state.error && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />{sitrepPipeline.state.error}
          </div>
        )}
        <RunButton loading={isRunning(sitrepPipeline)} icon={ClipboardList} loadingText="Assessing…" text="Generate SitRep" />
      </form>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {sitrepPipeline.state.phase === 'idle' && (
          <div style={{ minHeight: '280px', border: '2px dashed var(--border)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.75rem' }}>
            <ClipboardList size={40} style={{ opacity: 0.3 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Configure force status and generate situation report</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', maxWidth: '280px' }}>A.B.S.O.L.U.T.E. O(1) fog-of-war correction · up to 5000 units</p>
          </div>
        )}
        {sitrepPipeline.state.phase !== 'idle' && <PipelineProgress steps={sitrepPipeline.state.steps} />}
        {sitrepPipeline.state.result?.verify && <VerificationBadge verify={sitrepPipeline.state.result.verify} />}
        {sitrepPipeline.state.result && (() => {
          const r = sitrepPipeline.state.result.compute;
          const feasColor = r.mission_feasibility === 'GO' ? 'var(--mint)' : r.mission_feasibility === 'CONDITIONAL' ? '#fbbf24' : 'var(--red)';
          return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              {/* Mission Feasibility Header */}
              <div style={{ background: 'var(--bg-panel)', border: `2px solid ${feasColor}`, padding: '1.25rem', display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <div style={{ flex: 1 }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.4rem' }}>Mission Feasibility</p>
                  <FeasibilityBadge level={r.mission_feasibility} />
                </div>
                <div style={{ textAlign: 'right' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.8rem', fontWeight: 900, color: feasColor, lineHeight: 1 }}>{r.overall_readiness_pct.toFixed(1)}%</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>overall readiness</p>
                </div>
                <EngineBadge label={r.quantum_engine} />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Combat Effectiveness" value={`${(r.combat_effectiveness_score * 100).toFixed(1)}%`} success={r.combat_effectiveness_score > 0.75} danger={r.combat_effectiveness_score < 0.50} />
                <StatCard label="Logistics Score" value={`${(r.logistics_score * 100).toFixed(1)}%`} success={r.logistics_score > 0.75} danger={r.logistics_score < 0.50} />
                <StatCard label="Comms Up" value={`${r.comms_reliability_pct.toFixed(0)}%`} success={r.comms_reliability_pct >= 80} danger={r.comms_reliability_pct < 80} />
                <StatCard label="Est. Duration" value={`${r.estimated_duration_hours}h`} muted />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
                {/* Critical Shortfalls */}
                <div style={{ background: 'var(--bg-panel)', border: `1px solid ${r.critical_shortfalls.length > 0 ? 'var(--red)' : 'var(--border)'}`, padding: '1rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
                    <AlertCircle size={12} style={{ color: r.critical_shortfalls.length > 0 ? 'var(--red)' : 'var(--text-dim)' }} />
                    Critical Shortfalls ({r.critical_shortfalls.length})
                  </p>
                  {r.critical_shortfalls.length === 0 ? (
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)' }}>No critical shortfalls</p>
                  ) : (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                      {r.critical_shortfalls.map((s, i) => (
                        <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)', display: 'flex', gap: '0.4rem' }}>
                          <span style={{ flexShrink: 0 }}>▸</span>{s}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Recommendations */}
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
                    <CheckCircle size={12} style={{ color: 'var(--mint)' }} />
                    Recommendations
                  </p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                    {r.recommendations.map((rec, i) => (
                      <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', display: 'flex', gap: '0.4rem' }}>
                        <span style={{ flexShrink: 0, color: 'var(--mint)' }}>{i + 1}.</span>{rec}
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Unit Summary Table */}
              {r.unit_summary && r.unit_summary.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Users size={12} style={{ color: 'var(--text-dim)' }} />
                    Critical Units (lowest readiness first) — {r.units_assessed} assessed
                  </p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                    {r.unit_summary.slice(0, 8).map((u, i) => (
                      <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.3rem 0.5rem' }}>
                        <ReadinessStatusDot status={u.status} />
                        <span style={{ width: '5rem', flexShrink: 0, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{u.unit_id}</span>
                        <span style={{ width: '4rem', flexShrink: 0, color: 'var(--text-dim)' }}>{u.unit_type}</span>
                        <span style={{ marginLeft: 'auto', fontWeight: 700, color: u.status === 'GREEN' ? 'var(--mint)' : u.status === 'AMBER' ? '#fbbf24' : 'var(--red)' }}>{(u.readiness_score * 100).toFixed(0)}%</span>
                        <span style={{ color: 'var(--text-dim)', fontSize: '0.55rem' }}>str {u.strength_pct?.toFixed(0)}% · ammo {u.ammunition_pct?.toFixed(0)}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.45rem 0.75rem' }}>
                <MapPin size={14} style={{ color: 'var(--text-dim)' }} />
                {r.units_assessed} units · {sitrepArea.replace('_', ' ')} · threat {sitrepThreat}
                <span style={{ marginLeft: 'auto' }}>{r.computation_time_ms?.toFixed(1)}ms · {r.qubits_used?.toLocaleString()} qubits</span>
              </div>
            </div>
          );
        })()}
      </div>
    </div>
  );

  // ── Templates tab content ─────────────────────────────────────────────────────

  const templatesContent = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '1rem' }}>
        Quick-launch pre-configured defense scenarios.
      </p>
      {[
        {
          title: 'Eastern Border Threat Scan',
          desc: 'High-priority multi-vector threat assessment: cyber_intrusion + electronic_warfare + kinetic + insider_threat',
          tag: 'CRITICAL PRIORITY', tagColor: 'var(--red)', icon: ShieldAlert,
          action: () => { setSelectedVectors(['cyber_intrusion', 'electronic_warfare', 'kinetic', 'insider_threat']); setThreatQubits(1023); setClassification('TOP_SECRET'); },
        },
        {
          title: 'SIGINT Signal Analysis',
          desc: '8-agent multi-channel surveillance mission — signals intelligence over wide frequency bands',
          tag: 'SIGINT', tagColor: 'var(--amber)', icon: Activity,
          action: () => { setNAgents(8); setMission('surveillance'); setIntelQubits(1023); },
        },
        {
          title: 'NATO STANAG Crypto Verify',
          desc: 'KYBER-1024 key verification against STANAG 4774 / FIPS-203 post-quantum compliance requirements',
          tag: 'NATO STANAG', tagColor: 'var(--cyan)', icon: Key,
          action: () => { setNKeys(500); setAlgorithm('KYBER-1024'); setCryptoQubits(1023); },
        },
        {
          title: 'STM32H7 Field Unit PUF',
          desc: 'SRAM PUF IFF authentication for field unit — 256-bit challenge, 8 CRP pairs, air-gap environment',
          tag: 'AIR-GAP', tagColor: 'var(--mint)', icon: Cpu,
          action: () => { setUnitId('UNIT-STANAG-001'); setPufEnvironment('field'); setPufClassification('SECRET'); setPufChallengeBits(256); setPufCrps(8); },
        },
        {
          title: 'Battalion SitRep — Urban Defense',
          desc: '50 mixed units, defensive mission in urban environment, HIGH threat — NATO ATP-3.2 assessment',
          tag: 'SITREP', tagColor: '#fb923c', icon: ClipboardList,
          action: () => { setSitrepUnits(50); setSitrepMission('defensive'); setSitrepArea('urban'); setSitrepThreat('HIGH'); setSitrepStrength(80); setSitrepAmmo(75); setSitrepFuel(70); setSitrepMedical(85); setSitrepCommsPct(85); },
        },
      ].map((tpl, i) => {
        const Icon = tpl.icon;
        return (
          <div key={i} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--red)', padding: '1rem 1.25rem', display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
            <div style={{ flexShrink: 0, width: '2.25rem', height: '2.25rem', background: 'rgba(239,68,68,0.1)', border: '1px solid var(--red)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Icon size={16} style={{ color: 'var(--red)' }} />
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.25rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{tpl.title}</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${tpl.tagColor}`, color: tpl.tagColor, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>{tpl.tag}</span>
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.5 }}>{tpl.desc}</p>
            </div>
            <button onClick={tpl.action} style={{ flexShrink: 0, padding: '0.3rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, background: 'rgba(239,68,68,0.1)', border: '1px solid var(--red)', color: 'var(--red)', cursor: 'pointer' }}>
              Load
            </button>
          </div>
        );
      })}
    </div>
  );

  // ── Analytics tab content ─────────────────────────────────────────────────────

  const threatScoreHistory = history.items
    .filter(it => it.operation === 'threat' && it.amplitude !== null)
    .slice(0, 10).map(it => it.amplitude ?? 0).reverse();

  const recentThreatItems = history.items.filter(it => it.operation === 'threat').slice(0, 8);

  const intelBarData = intelResult
    ? [
        { label: 'Confidence', value: intelResult.confidence_score ?? 0, color: '#f87171' },
        { label: 'Patterns', value: Math.min(100, (intelResult.patterns_found ?? 0) * 5), color: '#fb923c' },
        { label: 'Clusters', value: Math.min(100, (intelResult.clusters?.length ?? 0) * 10), color: '#fbbf24' },
        { label: 'Anomalies', value: Math.min(100, (intelResult.anomalies?.length ?? 0) * 10), color: '#34d399' },
      ]
    : [];

  const analyticsContent = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem' }}>
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
            <TrendingUp size={14} style={{ color: 'var(--red)' }} />Current Threat Score
          </p>
          <div style={{ display: 'flex', justifyContent: 'center' }}>
            <GaugeArc
              value={threatResult?.threat_score ?? (threatResult ? (threatResult.detection_confidence_pct ?? 0) / 100 : 0)}
              label="threat level" color="#ef4444" size={120}
            />
          </div>
          {threatResult && <div style={{ marginTop: '0.5rem', textAlign: 'center' }}><ThreatLevelBadge level={threatResult.threat_level} /></div>}
          {!threatResult && <p style={{ textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.5rem' }}>Run threat assessment first</p>}
        </div>

        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
            <BarChart2 size={14} style={{ color: 'var(--amber)' }} />Intel Performance
          </p>
          {intelBarData.length > 0 ? (
            <BarChart data={intelBarData} height={90} showValues accentColor="#ef4444" />
          ) : (
            <div style={{ height: '90px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Run intel analysis first</div>
          )}
        </div>

        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
            <Activity size={14} style={{ color: 'var(--red)' }} />Threat Score Trend
          </p>
          {threatScoreHistory.length >= 2 ? (
            <>
              <SparkLine values={threatScoreHistory} width={200} height={60} color="#ef4444" showDots />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                Last {threatScoreHistory.length} — {threatScoreHistory[threatScoreHistory.length - 1] > threatScoreHistory[0] ? '↑ escalating' : '↓ de-escalating'}
              </p>
            </>
          ) : (
            <div style={{ height: '60px', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Run ≥2 threat assessments</div>
          )}
        </div>
      </div>

      {/* SitRep readiness gauge */}
      {sitrepResult && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem' }}>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem' }}>Force Readiness</p>
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <GaugeArc value={sitrepResult.overall_readiness_pct / 100} label="readiness" color="#ef4444" size={100} />
            </div>
            <div style={{ marginTop: '0.5rem', textAlign: 'center' }}><FeasibilityBadge level={sitrepResult.mission_feasibility} /></div>
          </div>
          <StatCard label="Combat Effectiveness" value={`${(sitrepResult.combat_effectiveness_score * 100).toFixed(1)}%`} success={sitrepResult.combat_effectiveness_score > 0.75} />
          <StatCard label="Logistics Score" value={`${(sitrepResult.logistics_score * 100).toFixed(1)}%`} success={sitrepResult.logistics_score > 0.75} />
        </div>
      )}

      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Shield size={14} style={{ color: 'var(--red)' }} />Threat Assessment Timeline
        </p>
        {recentThreatItems.length === 0 ? (
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1rem 0' }}>No threat assessments in history</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {recentThreatItems.map(item => (
              <div key={item.id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.5rem 0.75rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
                <div style={{ flexShrink: 0, width: '0.5rem', height: '0.5rem', background: 'var(--red)' }} />
                <span style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.label ?? item.operation}</span>
                {item.amplitude !== null && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--red)' }}>amp {item.amplitude.toFixed(4)}</span>}
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', flexShrink: 0 }}>{new Date(item.created_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}</span>
                {item.verified && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--mint)', fontWeight: 700, flexShrink: 0 }}>✓</span>}
              </div>
            ))}
          </div>
        )}
      </div>

      {history.summary && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', textAlign: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.5rem', fontWeight: 700, color: 'var(--red)' }}>{history.summary.total}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginTop: '0.25rem' }}>Total Ops</p>
          </div>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', textAlign: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.5rem', fontWeight: 700, color: 'var(--mint)' }}>{history.summary.verified}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginTop: '0.25rem' }}>Verified</p>
          </div>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', textAlign: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.5rem', fontWeight: 700, color: 'var(--amber)' }}>{history.summary.starred}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginTop: '0.25rem' }}>Starred</p>
          </div>
        </div>
      )}
    </div>
  );

  // ── STANAG handler ────────────────────────────────────────────────────────────

  async function handleSTANAG() {
    const encs = ['AES-256', 'NSA-Type1', 'AES-128', 'none'];
    const ifaces = ['CUCS', 'both', 'VSM', 'CUCS'];
    const platforms = ['uav', 'fixed_wing', 'rotary_wing', 'ugv'];
    const systems = Array.from({ length: nSystems }, (_, i) => ({
      system_id: `UCS-${String(i + 1).padStart(3, '0')}`,
      platform_type: platforms[i % platforms.length],
      loi_claimed: Math.min(stanagLoi + (i % 2), 5),
      interface_type: ifaces[i % ifaces.length],
      data_link: ['Link-16', 'TTNT', 'CDL', 'UHF'][i % 4],
      has_iff: i % 3 !== 2,
      encryption_level: encs[i % encs.length] === 'none' && stanagEnc !== 'none' ? stanagEnc : encs[i % encs.length],
      latency_ms: 20 + (i % 5) * 80,
      has_stanag_waveform: i % 4 !== 3,
    }));
    await stanagPipeline.run(
      () => apiClient.post('/defense/stanag', { systems, require_loi_level: stanagLoi }).then(r => r.data),
      { taskType: 'defense_stanag', module: 'defense', operation: 'stanag', params: { n_systems: nSystems, loi: stanagLoi } }
    );
  }

  // ── ISR handler ───────────────────────────────────────────────────────────────

  async function handleISR() {
    const types = ['radar', 'optical', 'ir', 'sar', 'sigint', 'acoustic'];
    const sensors = Array.from({ length: nSensors }, (_, i) => ({
      sensor_id: `SNS-${String(i + 1).padStart(2, '0')}`,
      sensor_type: types[i % types.length],
      probability_detection: 0.55 + (i % 4) * 0.10,
      false_alarm_rate: 0.02 + (i % 5) * 0.02,
      coverage_km2: 200 + i * 150,
      update_rate_hz: 0.5 + i * 0.5,
    }));
    await isrPipeline.run(
      () => apiClient.post('/defense/isr', { sensors, target_type: isrTarget, environment: isrEnv }).then(r => r.data),
      { taskType: 'defense_isr', module: 'defense', operation: 'isr', params: { n_sensors: nSensors, env: isrEnv } }
    );
  }

  // ── EW handler ────────────────────────────────────────────────────────────────

  async function handleEW() {
    const mods = ['FM', 'FHSS', 'PSK', 'LPI', 'OFDM', 'AM', 'CW', 'DSSS'];
    const freqs = [15.0, 150.0, 450.0, 1_200.0, 5_800.0, 10_500.0, 35_000.0, 77_000.0];
    const emitters = Array.from({ length: nEmitters }, (_, i) => ({
      emitter_id: `EM-${String(i + 1).padStart(3, '0')}`,
      frequency_mhz: freqs[i % freqs.length],
      power_dbm: 20 + (i % 6) * 10,
      modulation: mods[i % mods.length],
      bandwidth_mhz: 1 + (i % 8) * 5,
      is_hostile: i % 3 === 0,
    }));
    await ewPipeline.run(
      () => apiClient.post('/defense/ew', {
        emitters, jammer_power_dbm: jammerPower, mission_type: ewMission,
      }).then(r => r.data),
      { taskType: 'defense_ew', module: 'defense', operation: 'ew', params: { n_emitters: nEmitters, mission: ewMission } }
    );
  }

  // ── STANAG content ────────────────────────────────────────────────────────────

  const CERT_COLORS: Record<string, string> = {
    NATO_CERTIFIED: 'var(--mint)', NATO_QUALIFIED: '#fbbf24',
    NATO_CONDITIONAL: '#fb923c', NON_COMPLIANT: 'var(--red)',
  };

  const stanagContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Satellite size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>STANAG 4586 UCS</h3>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Systems to Assess — {nSystems}</label>
          <input type="range" min={1} max={50} value={nSystems} onChange={e => setNSystems(Number(e.target.value))} style={{ width: '100%', accentColor: 'var(--red)' }} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Min LOI Required</label>
          <select value={stanagLoi} onChange={e => setStanagLoi(Number(e.target.value))} style={inputStyle}>
            {[1,2,3,4,5].map(l => <option key={l} value={l}>LOI {l}</option>)}
          </select>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Encryption Level</label>
          <select value={stanagEnc} onChange={e => setStanagEnc(e.target.value)} style={inputStyle}>
            {['none','AES-128','AES-256','NSA-Type1'].map(e => <option key={e} value={e}>{e}</option>)}
          </select>
        </div>
        <RunButton loading={isRunning(stanagPipeline)} icon={Satellite} loadingText="Assessing…" text="Run STANAG Assessment" />
        {stanagPipeline.state.phase !== 'idle' && <PipelineProgress steps={stanagPipeline.state.steps} />}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {stanagPipeline.state.result?.verify && <VerificationBadge verify={stanagPipeline.state.result.verify} />}
        {stanagPipeline.state.result ? (() => {
          const r = stanagPipeline.state.result!.compute;
          return (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Systems" value={String(r.systems_assessed)} />
                <StatCard label="Avg Compliance" value={`${(r.avg_compliance_score * 100).toFixed(1)}%`} success={r.avg_compliance_score >= 0.70} danger={r.avg_compliance_score < 0.50} />
                <StatCard label="Interop Index" value={`${(r.interoperability_index * 100).toFixed(1)}%`} success={r.interoperability_index >= 0.70} />
                <StatCard label="Compute" value={`${r.computation_time_ms.toFixed(1)}ms`} muted />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                {(['NATO_CERTIFIED','NATO_QUALIFIED','NATO_CONDITIONAL','NON_COMPLIANT'] as const).map(cert => (
                  <div key={cert} style={{ background: 'var(--bg-void)', border: `1px solid ${CERT_COLORS[cert]}`, padding: '0.6rem', textAlign: 'center' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: CERT_COLORS[cert], fontWeight: 700, marginBottom: '0.2rem' }}>{cert.replace('_',' ')}</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.2rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                      {cert === 'NATO_CERTIFIED' ? r.nato_certified_count : cert === 'NATO_QUALIFIED' ? r.nato_qualified_count : cert === 'NATO_CONDITIONAL' ? r.nato_conditional_count : r.non_compliant_count}
                    </p>
                  </div>
                ))}
              </div>
              {r.system_results.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>System Results (top 8)</p>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
                    <thead><tr>{['ID','Platform','LOI','Score','Certification','Latency ms'].map(h => <th key={h} style={{ textAlign: 'left', padding: '0.3rem 0.4rem', borderBottom: '1px solid var(--border)', color: 'var(--text-dim)' }}>{h}</th>)}</tr></thead>
                    <tbody>
                      {r.system_results.slice(0, 8).map((s, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '0.3rem 0.4rem', color: 'var(--text-secondary)' }}>{s.system_id}</td>
                          <td style={{ padding: '0.3rem 0.4rem' }}>{s.platform_type}</td>
                          <td style={{ padding: '0.3rem 0.4rem', fontWeight: 700 }}>{s.loi_claimed}</td>
                          <td style={{ padding: '0.3rem 0.4rem', color: s.compliance_score >= 0.70 ? 'var(--mint)' : 'var(--red)', fontWeight: 700 }}>{(s.compliance_score * 100).toFixed(1)}%</td>
                          <td style={{ padding: '0.3rem 0.4rem', color: CERT_COLORS[s.certification] ?? 'var(--text-dim)', fontSize: '0.5rem', fontWeight: 700 }}>{s.certification}</td>
                          <td style={{ padding: '0.3rem 0.4rem', color: s.latency_ms > 200 ? 'var(--red)' : 'var(--text-secondary)' }}>{s.latency_ms.toFixed(0)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {r.recommendations.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {r.recommendations.map((rec, i) => (
                    <div key={i} style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                      <AlertCircle size={12} style={{ color: '#fbbf24', flexShrink: 0, marginTop: 2 }} />
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{rec}</span>
                    </div>
                  ))}
                </div>
              )}
            </>
          );
        })() : (
          <div style={{ minHeight: 200, border: '2px dashed var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>Configure UCS systems and run STANAG 4586 assessment</p>
          </div>
        )}
      </div>
    </div>
  );

  // ── ISR content ───────────────────────────────────────────────────────────────

  const isrContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Wifi size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ISR Sensor Fusion</h3>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Sensors to Fuse — {nSensors}</label>
          <input type="range" min={1} max={20} value={nSensors} onChange={e => setNSensors(Number(e.target.value))} style={{ width: '100%', accentColor: 'var(--red)' }} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Target Type</label>
          <select value={isrTarget} onChange={e => setIsrTarget(e.target.value)} style={inputStyle}>
            {['vehicle','personnel','aircraft','vessel','facility','submarine'].map(t => <option key={t} value={t}>{t}</option>)}
          </select>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Environment</label>
          <select value={isrEnv} onChange={e => setIsrEnv(e.target.value)} style={inputStyle}>
            {['clear','urban','jungle','night','adverse_weather','arctic'].map(e => <option key={e} value={e}>{e.replace('_',' ')}</option>)}
          </select>
        </div>
        <RunButton loading={isRunning(isrPipeline)} icon={Wifi} loadingText="Fusing…" text="Run ISR Fusion" />
        {isrPipeline.state.phase !== 'idle' && <PipelineProgress steps={isrPipeline.state.steps} />}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {isrPipeline.state.result?.verify && <VerificationBadge verify={isrPipeline.state.result.verify} />}
        {isrPipeline.state.result ? (() => {
          const r = isrPipeline.state.result!.compute;
          return (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Fused Pd" value={(r.fused_pd * 100).toFixed(1) + '%'} success={r.fused_pd >= 0.70} danger={r.fused_pd < 0.50} />
                <StatCard label="Fused FAR" value={(r.fused_pfa * 100).toFixed(1) + '%'} danger={r.fused_pfa > 0.20} success={r.fused_pfa <= 0.10} />
                <StatCard label="Fusion Eff." value={r.fusion_efficiency.toFixed(2) + '×'} success={r.fusion_efficiency >= 1.10} />
                <StatCard label="Intel Score" value={r.intelligence_value_score.toFixed(1) + '/100'} success={r.intelligence_value_score >= 60} />
                <StatCard label="Coverage" value={r.combined_coverage_km2.toLocaleString() + ' km²'} />
                <StatCard label="Sensors" value={String(r.sensors_fused)} />
                <StatCard label="Update Rate" value={r.avg_update_rate_hz.toFixed(2) + ' Hz'} />
                <StatCard label="Compute" value={`${r.computation_time_ms.toFixed(1)}ms`} muted />
              </div>
              <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem' }}>Sensor Contributions</p>
                {r.sensor_contributions.slice(0, 6).map((s, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.3rem 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ color: 'var(--text-dim)', width: '3.5rem', flexShrink: 0, textTransform: 'uppercase' }}>{s.sensor_type}</span>
                    <span style={{ color: 'var(--text-secondary)' }}>{s.sensor_id}</span>
                    <span style={{ marginLeft: 'auto', color: 'var(--red)' }}>Pd {(s.effective_pd * 100).toFixed(0)}%</span>
                    <div style={{ width: 80, height: 4, background: 'var(--bg-elevated)', flexShrink: 0 }}>
                      <div style={{ height: '100%', width: `${Math.min(s.contribution_pct * 3, 100)}%`, background: 'var(--red)' }} />
                    </div>
                    <span style={{ color: 'var(--text-dim)', width: '2.5rem', textAlign: 'right' }}>{s.contribution_pct.toFixed(1)}%</span>
                  </div>
                ))}
              </div>
              {r.recommendations.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {r.recommendations.map((rec, i) => (
                    <div key={i} style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                      <AlertCircle size={12} style={{ color: '#fbbf24', flexShrink: 0, marginTop: 2 }} />
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{rec}</span>
                    </div>
                  ))}
                </div>
              )}
            </>
          );
        })() : (
          <div style={{ minHeight: 200, border: '2px dashed var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>Configure sensors and run Bayesian ISR fusion</p>
          </div>
        )}
      </div>
    </div>
  );

  // ── EW content ────────────────────────────────────────────────────────────────

  const EFF_COLORS: Record<string, string> = { HIGH: 'var(--mint)', MEDIUM: '#fbbf24', LOW: 'var(--red)' };

  const ewContent = (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
          <Antenna size={16} style={{ color: 'var(--red)' }} />
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>EW Spectrum Analysis</h3>
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Emitters — {nEmitters}</label>
          <input type="range" min={1} max={50} value={nEmitters} onChange={e => setNEmitters(Number(e.target.value))} style={{ width: '100%', accentColor: 'var(--red)' }} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Jammer Power — {jammerPower} dBm</label>
          <input type="range" min={10} max={80} value={jammerPower} onChange={e => setJammerPower(Number(e.target.value))} style={{ width: '100%', accentColor: 'var(--red)' }} />
        </div>
        <div>
          <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission Type</label>
          <select value={ewMission} onChange={e => setEwMission(e.target.value)} style={inputStyle}>
            {['elint','jamming','deception','support','protect'].map(m => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
        <RunButton loading={isRunning(ewPipeline)} icon={Antenna} loadingText="Analysing…" text="Run EW Analysis" />
        {ewPipeline.state.phase !== 'idle' && <PipelineProgress steps={ewPipeline.state.steps} />}
        <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
          <p style={{ color: 'var(--text-primary)', fontWeight: 700, marginBottom: '0.25rem' }}>J/S Ratio Bands</p>
          <p>HF: 3–30 MHz</p><p>VHF: 30–300 MHz</p><p>UHF: 0.3–3 GHz</p>
          <p>SHF: 3–30 GHz</p><p>EHF: 30–300 GHz</p>
        </div>
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {ewPipeline.state.result?.verify && <VerificationBadge verify={ewPipeline.state.result.verify} />}
        {ewPipeline.state.result ? (() => {
          const r = ewPipeline.state.result!.compute;
          return (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Emitters" value={String(r.emitters_analyzed)} />
                <StatCard label="Hostile" value={String(r.hostile_emitter_count)} danger={r.hostile_emitter_count > 0} success={r.hostile_emitter_count === 0} />
                <StatCard label="Congestion" value={r.spectrum_congestion_pct.toFixed(1) + '%'} danger={r.spectrum_congestion_pct > 50} />
                <StatCard label="ELINT Score" value={r.elint_value_score.toFixed(1) + '/100'} success={r.elint_value_score >= 60} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem' }}>
                <div style={{ background: 'var(--bg-void)', border: `2px solid ${EFF_COLORS[r.ew_effectiveness] ?? 'var(--border)'}`, padding: '1rem', textAlign: 'center' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>EW EFFECTIVENESS</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.2rem', fontWeight: 900, color: EFF_COLORS[r.ew_effectiveness] ?? 'var(--text-primary)' }}>{r.ew_effectiveness}</p>
                </div>
                <StatCard label="Avg Jam Eff." value={(r.avg_jamming_effectiveness * 100).toFixed(1) + '%'} success={r.avg_jamming_effectiveness >= 0.60} danger={r.avg_jamming_effectiveness < 0.40} />
                <StatCard label="Compute" value={`${r.computation_time_ms.toFixed(1)}ms`} muted />
              </div>
              <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem' }}>Band Distribution</p>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                  {Object.entries(r.band_distribution).map(([band, cnt]) => (
                    <div key={band} style={{ background: cnt > 0 ? 'rgba(239,68,68,0.1)' : 'var(--bg-elevated)', border: `1px solid ${cnt > 0 ? 'var(--red)' : 'var(--border)'}`, padding: '0.3rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
                      <span style={{ color: 'var(--text-dim)' }}>{band} </span>
                      <span style={{ color: cnt > 0 ? 'var(--red)' : 'var(--text-dim)', fontWeight: 700 }}>{cnt}</span>
                    </div>
                  ))}
                </div>
              </div>
              {r.emitter_analysis.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.4rem' }}>Emitter Analysis (top 8)</p>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
                    <thead><tr>{['ID','Freq MHz','Band','Mod','Power dBm','J/S Eff','Hostile'].map(h => <th key={h} style={{ textAlign: 'left', padding: '0.25rem 0.35rem', borderBottom: '1px solid var(--border)', color: 'var(--text-dim)' }}>{h}</th>)}</tr></thead>
                    <tbody>
                      {r.emitter_analysis.slice(0, 8).map((e, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '0.25rem 0.35rem', color: 'var(--text-secondary)' }}>{e.emitter_id}</td>
                          <td style={{ padding: '0.25rem 0.35rem' }}>{e.frequency_mhz.toLocaleString()}</td>
                          <td style={{ padding: '0.25rem 0.35rem', color: 'var(--text-dim)' }}>{e.band}</td>
                          <td style={{ padding: '0.25rem 0.35rem', color: e.jam_resistant ? '#fbbf24' : 'var(--text-primary)', fontWeight: e.jam_resistant ? 700 : 400 }}>{e.modulation}{e.jam_resistant ? ' ⚠' : ''}</td>
                          <td style={{ padding: '0.25rem 0.35rem' }}>{e.power_dbm.toFixed(0)}</td>
                          <td style={{ padding: '0.25rem 0.35rem', color: e.jamming_effectiveness >= 0.60 ? 'var(--mint)' : e.jamming_effectiveness >= 0.40 ? '#fbbf24' : 'var(--red)', fontWeight: 700 }}>{(e.jamming_effectiveness * 100).toFixed(0)}%</td>
                          <td style={{ padding: '0.25rem 0.35rem' }}>{e.is_hostile ? <AlertCircle size={11} style={{ color: 'var(--red)' }} /> : <CheckCircle size={11} style={{ color: 'var(--mint)' }} />}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {r.recommendations.length > 0 && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {r.recommendations.map((rec, i) => (
                    <div key={i} style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                      <AlertCircle size={12} style={{ color: '#fbbf24', flexShrink: 0, marginTop: 2 }} />
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{rec}</span>
                    </div>
                  ))}
                </div>
              )}
            </>
          );
        })() : (
          <div style={{ minHeight: 200, border: '2px dashed var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>Configure emitters and run EW spectrum analysis</p>
          </div>
        )}
      </div>
    </div>
  );

  // ── Tab definitions ───────────────────────────────────────────────────────────

  const tabs: TabDef[] = [
    { id: 'threat',    label: 'Threat Assessment', icon: <ShieldAlert size={14} />,    content: threatContent },
    { id: 'intel',     label: 'Intelligence',       icon: <Eye size={14} />,            content: intelContent },
    { id: 'crypto',    label: 'Crypto Verification',icon: <Key size={14} />,            content: cryptoContent },
    { id: 'puf',       label: 'PUF Auth',           icon: <Radio size={14} />,          content: pufContent },
    { id: 'sitrep',    label: 'SitRep',             icon: <ClipboardList size={14} />,  content: sitrepContent },
    { id: 'stanag',    label: 'STANAG 4586',        icon: <Satellite size={14} />,      content: stanagContent },
    { id: 'isr',       label: 'ISR Fusion',         icon: <Wifi size={14} />,           content: isrContent },
    { id: 'ew',        label: 'EW Analysis',        icon: <Antenna size={14} />,        content: ewContent },
    { id: 'templates', label: 'Templates',          icon: <Target size={14} />,         content: templatesContent },
    { id: 'analytics', label: 'Analytics',          icon: <BarChart2 size={14} />,      content: analyticsContent },
  ];

  // ── Stats bar ─────────────────────────────────────────────────────────────────

  const stats = [
    { label: 'Threat level',    value: threatResult ? threatResult.threat_level : '—' },
    { label: 'Intel confidence', value: intelResult ? `${intelResult.confidence_score?.toFixed(1)}%` : '—' },
    { label: 'Force readiness', value: sitrepResult ? `${sitrepResult.overall_readiness_pct.toFixed(1)}% · ${sitrepResult.mission_feasibility}` : '—' },
    { label: 'STANAG interop',  value: stanagPipeline.state.result?.compute ? `${((stanagPipeline.state.result.compute as STANAGResult).interoperability_index * 100).toFixed(1)}%` : '—' },
    { label: 'ISR fused Pd',    value: isrPipeline.state.result?.compute ? `${((isrPipeline.state.result.compute as ISRResult).fused_pd * 100).toFixed(1)}%` : '—' },
    { label: 'EW effectiveness', value: ewPipeline.state.result?.compute ? (ewPipeline.state.result.compute as EWResult).ew_effectiveness : '—' },
  ];

  // ── Competitive edge footer ───────────────────────────────────────────────────

  const footer = (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.75rem' }}>Competitive Edge</p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Shield size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>vs Palantir Gotham ($1M+/yr):</strong> sovereign air-gap, $5 STM32 chip, zero cloud dependency</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Key size={14} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>Post-quantum crypto:</strong> KYBER-1024 / FIPS-203 / STANAG 4774 — Shor & Grover attack resistance rated</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Radio size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>PUF authentication:</strong> SRAM hardware fingerprint, intra-HD &lt;10%, inter-HD ≈50%, NIST SP 800-193</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <ClipboardList size={14} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>Force readiness:</strong> NATO ATP-3.2 / FM 6-0 SitRep, 5000 units O(1), fog-of-war correction ±15%</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Satellite size={14} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>STANAG 4586 Ed.4:</strong> UCS LOI 1–5 compliance O(1) vs NATO certification labs (weeks) — NATO_CERTIFIED in &lt;1ms</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Wifi size={14} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>ISR sensor fusion:</strong> Bayesian multi-sensor Pd fusion (radar+IR+SAR+SIGINT), fog-of-war correction, 8 sensor types</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
          <Antenna size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><strong style={{ color: 'var(--text-primary)' }}>EW spectrum analysis:</strong> J/S ratio sigmoid, ELINT signal value scoring, LPI/FHSS/DSSS resistance — vs Rohde &amp; Schwarz ($500K+)</span>
        </div>
      </div>
    </div>
  );

  // ── Render ────────────────────────────────────────────────────────────────────

  return (
    <ModuleLayout
      title="Defense Intelligence"
      subtitle="Threat · Intel · Crypto · PUF Auth · SitRep · STANAG 4586 · ISR · EW (NATO ATP-3.2)"
      accentColor="red"
      icon={<Shield size={20} />}
      badge="NATO STANAG 4586 · ISR · EW · v3.0"
      stats={stats}
      tabs={tabs}
      historyModule="defense"
    >
      {footer}
    </ModuleLayout>
  );
}
