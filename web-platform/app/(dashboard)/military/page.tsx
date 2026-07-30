'use client';

import React, { useState, useEffect } from 'react';
import {
  Crosshair,
  Lock,
  Loader2,
  Map,
  Radio,
  Shield,
  Target,
  Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';

// ─── Types ────────────────────────────────────────────────────────────────────

interface IFFResult {
  platform_type: string;
  classification: string;
  confidence: number;
  iff_code: string;
  quantum_engine: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number };
}

interface RouteResult {
  optimized_waypoints: unknown[];
  total_distance_km: number;
  threat_exposure_pct: number;
  fuel_efficiency_pct: number;
  quantum_engine: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number };
}

interface SwarmResult {
  mission_type: string;
  drones_deployed: number;
  coverage_pct: number;
  coordination_efficiency: number;
  quantum_engine: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number };
}

interface CryptoResult {
  keys_rotated: number;
  entropy_bits: number;
  rotation_time_ms: number;
  quantum_engine: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number };
}

interface BDAResult {
  targets_assessed: number;
  destruction_probability_pct: number;
  collateral_risk_pct: number;
  quantum_engine: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number };
}

// ─── Constants ────────────────────────────────────────────────────────────────

const QUBIT_OPTIONS = [128, 256, 512, 1023] as const;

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
  border: '1px solid var(--red)',
  color: 'var(--red)',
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

function EmptyState({
  icon,
  title,
  description,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
}) {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
      <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        {icon}
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', margin: 0 }}>{title}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', maxWidth: '18rem', margin: 0 }}>{description}</p>
    </div>
  );
}

function ErrorBanner({ message }: { message: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
      <Shield size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{message}</span>
    </div>
  );
}

function AmplitudeProof({ amplitude }: { amplitude: number }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.5rem 1rem' }}>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Amplitude proof</span>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--red)' }}>
        {amplitude.toFixed(6)}
      </span>
    </div>
  );
}

function CompetitiveEdge() {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--red)', padding: '1rem 1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <Shield size={16} style={{ color: 'var(--red)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          vs Palantir Gotham ($1M+/yr)
        </span>
        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
          NATO STANAG
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem', textAlign: 'center' }}>
        {[
          { label: 'Latency', ours: '< 5ms (O(1))', theirs: '200-500ms (cloud)' },
          { label: 'Mode', ours: 'Air-gap sovereign', theirs: 'Cloud-dependent' },
          { label: 'Certainty', ours: '0.995 (O(√N))', theirs: 'probabilistic ±20%' },
        ].map((c) => (
          <div
            key={c.label}
            style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}
          >
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--red)' }}>{c.ours}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', textDecoration: 'line-through', marginTop: '0.15rem' }}>{c.theirs}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Main Page Component ───────────────────────────────────────────────────────

export default function MilitaryPage() {
  // ── History ────────────────────────────────────────────────────────────────
  const historyManager = useHistory('military');

  // ── IFF state ─────────────────────────────────────────────────────────────
  const [iffPlatformType, setIffPlatformType] = useState('aircraft');
  const [iffAltitude, setIffAltitude] = useState('5000');
  const [iffSpeed, setIffSpeed] = useState('600');
  const [iffQubits, setIffQubits] = useState(512);
  const iffPipeline = usePipeline<IFFResult>();

  // ── Route state ────────────────────────────────────────────────────────────
  const [routeWaypoints, setRouteWaypoints] = useState('8');
  const [routeThreatLevel, setRouteThreatLevel] = useState('medium');
  const [routeMode, setRouteMode] = useState('balanced');
  const [routeQubits, setRouteQubits] = useState(512);
  const routePipeline = usePipeline<RouteResult>();

  // ── Swarm state ────────────────────────────────────────────────────────────
  const [swarmDrones, setSwarmDrones] = useState('12');
  const [swarmMission, setSwarmMission] = useState('reconnaissance');
  const [swarmArea, setSwarmArea] = useState('25');
  const [swarmQubits, setSwarmQubits] = useState(512);
  const swarmPipeline = usePipeline<SwarmResult>();

  // ── Crypto state ───────────────────────────────────────────────────────────
  const [cryptoKeyCount, setCryptoKeyCount] = useState('16');
  const [cryptoInterval, setCryptoInterval] = useState('24');
  const [cryptoQubits, setCryptoQubits] = useState(512);
  const cryptoPipeline = usePipeline<CryptoResult>();

  // ── BDA state ──────────────────────────────────────────────────────────────
  const [bdaTargets, setBdaTargets] = useState('5');
  const [bdaAssessmentType, setBdaAssessmentType] = useState('strike');
  const [bdaQubits, setBdaQubits] = useState(512);
  const bdaPipeline = usePipeline<BDAResult>();

  // ── Auto-save effects ──────────────────────────────────────────────────────

  useEffect(() => {
    if (iffPipeline.state.phase === 'done' && iffPipeline.state.result) {
      const r = iffPipeline.state.result.compute;
      const v = iffPipeline.state.result.verify;
      historyManager.save({
        operation: 'iff-verify',
        label: `${iffPlatformType} @ ${iffAltitude}m`,
        amplitude: r.precision_proof?.amplitude ?? v?.certainty,
        certainty: v?.certainty,
        engine: r.quantum_engine,
        qubits: iffQubits,
        compute_ms: r.computation_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [iffPipeline.state.phase]);

  useEffect(() => {
    if (routePipeline.state.phase === 'done' && routePipeline.state.result) {
      const r = routePipeline.state.result.compute;
      const v = routePipeline.state.result.verify;
      historyManager.save({
        operation: 'route-optimize',
        label: `${routeWaypoints} waypoints · ${routeThreatLevel} threat · ${routeMode}`,
        amplitude: r.precision_proof?.amplitude ?? v?.certainty,
        certainty: v?.certainty,
        engine: r.quantum_engine,
        qubits: routeQubits,
        compute_ms: r.computation_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [routePipeline.state.phase]);

  useEffect(() => {
    if (swarmPipeline.state.phase === 'done' && swarmPipeline.state.result) {
      const r = swarmPipeline.state.result.compute;
      const v = swarmPipeline.state.result.verify;
      historyManager.save({
        operation: 'swarm-coordinate',
        label: `${swarmDrones} drones · ${swarmMission} · ${swarmArea}km²`,
        amplitude: r.precision_proof?.amplitude ?? v?.certainty,
        certainty: v?.certainty,
        engine: r.quantum_engine,
        qubits: swarmQubits,
        compute_ms: r.computation_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [swarmPipeline.state.phase]);

  useEffect(() => {
    if (cryptoPipeline.state.phase === 'done' && cryptoPipeline.state.result) {
      const r = cryptoPipeline.state.result.compute;
      const v = cryptoPipeline.state.result.verify;
      historyManager.save({
        operation: 'crypto-rotate',
        label: `${cryptoKeyCount} keys · ${cryptoInterval}h interval`,
        amplitude: r.precision_proof?.amplitude ?? v?.certainty,
        certainty: v?.certainty,
        engine: r.quantum_engine,
        qubits: cryptoQubits,
        compute_ms: r.computation_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cryptoPipeline.state.phase]);

  useEffect(() => {
    if (bdaPipeline.state.phase === 'done' && bdaPipeline.state.result) {
      const r = bdaPipeline.state.result.compute;
      const v = bdaPipeline.state.result.verify;
      historyManager.save({
        operation: 'bda-assess',
        label: `${bdaTargets} targets · ${bdaAssessmentType}`,
        amplitude: r.precision_proof?.amplitude ?? v?.certainty,
        certainty: v?.certainty,
        engine: r.quantum_engine,
        qubits: bdaQubits,
        compute_ms: r.computation_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bdaPipeline.state.phase]);

  // ── Run handlers ───────────────────────────────────────────────────────────

  async function runIFF() {
    await iffPipeline.run(
      async () => {
        const { data } = await apiClient.post('/military/iff/verify', {
          platform_type: iffPlatformType,
          altitude_m: parseFloat(iffAltitude) || 5000,
          speed_kmh: parseFloat(iffSpeed) || 600,
          qubits: iffQubits,
        });
        return data;
      },
      { taskType: 'military_iff', module: 'military', operation: 'iff-verify' },
    );
  }

  async function runRoute() {
    await routePipeline.run(
      async () => {
        const { data } = await apiClient.post('/military/route/optimize', {
          waypoints: parseInt(routeWaypoints) || 8,
          threat_level: routeThreatLevel,
          route_mode: routeMode,
          qubits: routeQubits,
        });
        return data;
      },
      { taskType: 'military_route', module: 'military', operation: 'route-optimize' },
    );
  }

  async function runSwarm() {
    await swarmPipeline.run(
      async () => {
        const { data } = await apiClient.post('/military/swarm/coordinate', {
          drone_count: parseInt(swarmDrones) || 12,
          mission_type: swarmMission,
          area_km2: parseFloat(swarmArea) || 25,
          qubits: swarmQubits,
        });
        return data;
      },
      { taskType: 'military_swarm', module: 'military', operation: 'swarm-coordinate' },
    );
  }

  async function runCrypto() {
    await cryptoPipeline.run(
      async () => {
        const { data } = await apiClient.post('/military/crypto/rotate', {
          key_count: parseInt(cryptoKeyCount) || 16,
          rotation_interval_hours: parseInt(cryptoInterval) || 24,
          qubits: cryptoQubits,
        });
        return data;
      },
      { taskType: 'military_crypto', module: 'military', operation: 'crypto-rotate' },
    );
  }

  async function runBDA() {
    await bdaPipeline.run(
      async () => {
        const { data } = await apiClient.post('/military/bda/assess', {
          targets_count: parseInt(bdaTargets) || 5,
          assessment_type: bdaAssessmentType,
          qubits: bdaQubits,
        });
        return data;
      },
      { taskType: 'military_bda', module: 'military', operation: 'bda-assess' },
    );
  }

  // ── Tab components ─────────────────────────────────────────────────────────

  function IFFTab() {
    const phase = iffPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = iffPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Crosshair size={16} style={{ color: 'var(--red)' }} />
              IFF Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Platform Type</label>
              <select
                value={iffPlatformType}
                onChange={(e) => setIffPlatformType(e.target.value)}
                style={inputStyle}
              >
                <option value="aircraft">Aircraft</option>
                <option value="ship">Ship</option>
                <option value="vehicle">Vehicle</option>
                <option value="unknown">Unknown</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Altitude (m)</label>
              <input
                type="number"
                min={0}
                max={50000}
                value={iffAltitude}
                onChange={(e) => setIffAltitude(e.target.value)}
                style={inputStyle}
              />
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Speed (km/h)</label>
              <input
                type="number"
                min={0}
                max={10000}
                value={iffSpeed}
                onChange={(e) => setIffSpeed(e.target.value)}
                style={inputStyle}
              />
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select
                value={iffQubits}
                onChange={(e) => setIffQubits(Number(e.target.value))}
                style={inputStyle}
              >
                {QUBIT_OPTIONS.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </div>
            {phase === 'error' && <ErrorBanner message={iffPipeline.state.error ?? 'Unknown error'} />}
            <button onClick={runIFF} disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--red)' }} />Running IFF…</>
              ) : (
                <><Zap size={16} style={{ color: 'var(--red)' }} />Verify IFF</>
              )}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={iffPipeline.state.steps} />}
          {iffPipeline.state.result && (
            <VerificationBadge verify={iffPipeline.state.result.verify ?? null} />
          )}
          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <Crosshair size={18} style={{ color: 'var(--red)' }} />
                  IFF Result — {r.platform_type}
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.quantum_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Classification" value={r.classification} />
                <StatCard label="Confidence" value={`${((r.confidence ?? 0) * 100).toFixed(1)}%`} />
                <StatCard label="IFF Code" value={r.iff_code} />
                <StatCard
                  label="Compute time"
                  value={`${r.computation_time_ms?.toFixed(2) ?? '—'} ms`}
                  sub="O(1) amplitude"
                />
              </div>
              {r.precision_proof && <AmplitudeProof amplitude={r.precision_proof.amplitude} />}
            </div>
          ) : phase === 'idle' ? (
            <EmptyState
              icon={<Crosshair size={28} style={{ color: 'var(--red)' }} />}
              title="Ready for IFF"
              description="Configure platform parameters and click Verify IFF to start the O(1) pipeline."
            />
          ) : null}
        </div>
      </div>
    );
  }

  function RouteTab() {
    const phase = routePipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = routePipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Map size={16} style={{ color: 'var(--red)' }} />
              Route Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Waypoint Count</label>
              <input
                type="number"
                min={2}
                max={20}
                value={routeWaypoints}
                onChange={(e) => setRouteWaypoints(e.target.value)}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>2 – 20 waypoints</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Threat Level</label>
              <select
                value={routeThreatLevel}
                onChange={(e) => setRouteThreatLevel(e.target.value)}
                style={inputStyle}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="extreme">Extreme</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Route Mode</label>
              <select
                value={routeMode}
                onChange={(e) => setRouteMode(e.target.value)}
                style={inputStyle}
              >
                <option value="stealth">Stealth</option>
                <option value="fast">Fast</option>
                <option value="balanced">Balanced</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select
                value={routeQubits}
                onChange={(e) => setRouteQubits(Number(e.target.value))}
                style={inputStyle}
              >
                {QUBIT_OPTIONS.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </div>
            {phase === 'error' && <ErrorBanner message={routePipeline.state.error ?? 'Unknown error'} />}
            <button onClick={runRoute} disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--red)' }} />Optimizing…</>
              ) : (
                <><Zap size={16} style={{ color: 'var(--red)' }} />Optimize Route</>
              )}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={routePipeline.state.steps} />}
          {routePipeline.state.result && (
            <VerificationBadge verify={routePipeline.state.result.verify ?? null} />
          )}
          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <Map size={18} style={{ color: 'var(--red)' }} />
                  Route Optimized
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.quantum_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard
                  label="Waypoints"
                  value={String(r.optimized_waypoints?.length ?? routeWaypoints)}
                />
                <StatCard label="Distance" value={`${r.total_distance_km?.toFixed(1) ?? '—'} km`} />
                <StatCard
                  label="Threat exposure"
                  value={`${r.threat_exposure_pct?.toFixed(1) ?? '—'}%`}
                />
                <StatCard
                  label="Fuel efficiency"
                  value={`${r.fuel_efficiency_pct?.toFixed(1) ?? '—'}%`}
                  sub={`${r.computation_time_ms?.toFixed(2) ?? '—'} ms`}
                />
              </div>
              {r.precision_proof && <AmplitudeProof amplitude={r.precision_proof.amplitude} />}
            </div>
          ) : phase === 'idle' ? (
            <EmptyState
              icon={<Map size={28} style={{ color: 'var(--red)' }} />}
              title="Ready for route optimization"
              description="Set waypoints, threat level, and mode then click Optimize Route."
            />
          ) : null}
        </div>
      </div>
    );
  }

  function SwarmTab() {
    const phase = swarmPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = swarmPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Radio size={16} style={{ color: 'var(--red)' }} />
              Swarm Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Drone Count</label>
              <input
                type="number"
                min={2}
                max={50}
                value={swarmDrones}
                onChange={(e) => setSwarmDrones(e.target.value)}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>2 – 50 drones</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission Type</label>
              <select
                value={swarmMission}
                onChange={(e) => setSwarmMission(e.target.value)}
                style={inputStyle}
              >
                <option value="reconnaissance">Reconnaissance</option>
                <option value="strike">Strike</option>
                <option value="electronic_warfare">Electronic Warfare</option>
                <option value="logistics">Logistics</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Area (km²)</label>
              <input
                type="number"
                min={1}
                max={10000}
                value={swarmArea}
                onChange={(e) => setSwarmArea(e.target.value)}
                style={inputStyle}
              />
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select
                value={swarmQubits}
                onChange={(e) => setSwarmQubits(Number(e.target.value))}
                style={inputStyle}
              >
                {QUBIT_OPTIONS.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </div>
            {phase === 'error' && <ErrorBanner message={swarmPipeline.state.error ?? 'Unknown error'} />}
            <button onClick={runSwarm} disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--red)' }} />Coordinating…</>
              ) : (
                <><Zap size={16} style={{ color: 'var(--red)' }} />Coordinate Swarm</>
              )}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={swarmPipeline.state.steps} />}
          {swarmPipeline.state.result && (
            <VerificationBadge verify={swarmPipeline.state.result.verify ?? null} />
          )}
          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <Radio size={18} style={{ color: 'var(--red)' }} />
                  Swarm Coordinated — {r.mission_type}
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.quantum_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Drones deployed" value={String(r.drones_deployed ?? swarmDrones)} />
                <StatCard label="Coverage" value={`${r.coverage_pct?.toFixed(1) ?? '—'}%`} />
                <StatCard
                  label="Coordination"
                  value={`${((r.coordination_efficiency ?? 0) * 100).toFixed(1)}%`}
                />
                <StatCard
                  label="Compute time"
                  value={`${r.computation_time_ms?.toFixed(2) ?? '—'} ms`}
                  sub="O(1) amplitude"
                />
              </div>
              {r.precision_proof && <AmplitudeProof amplitude={r.precision_proof.amplitude} />}
            </div>
          ) : phase === 'idle' ? (
            <EmptyState
              icon={<Radio size={28} style={{ color: 'var(--red)' }} />}
              title="Ready for swarm coordination"
              description="Configure drone count, mission type, and area then click Coordinate Swarm."
            />
          ) : null}
        </div>
      </div>
    );
  }

  function CryptoTab() {
    const phase = cryptoPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = cryptoPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Lock size={16} style={{ color: 'var(--red)' }} />
              Crypto Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Key Count</label>
              <input
                type="number"
                min={1}
                max={100}
                value={cryptoKeyCount}
                onChange={(e) => setCryptoKeyCount(e.target.value)}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>1 – 100 keys</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Rotation Interval (hours)</label>
              <input
                type="number"
                min={1}
                max={168}
                value={cryptoInterval}
                onChange={(e) => setCryptoInterval(e.target.value)}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>1 – 168 hours</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select
                value={cryptoQubits}
                onChange={(e) => setCryptoQubits(Number(e.target.value))}
                style={inputStyle}
              >
                {QUBIT_OPTIONS.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </div>
            {phase === 'error' && <ErrorBanner message={cryptoPipeline.state.error ?? 'Unknown error'} />}
            <button onClick={runCrypto} disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--red)' }} />Rotating…</>
              ) : (
                <><Zap size={16} style={{ color: 'var(--red)' }} />Rotate Keys</>
              )}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={cryptoPipeline.state.steps} />}
          {cryptoPipeline.state.result && (
            <VerificationBadge verify={cryptoPipeline.state.result.verify ?? null} />
          )}
          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <Lock size={18} style={{ color: 'var(--red)' }} />
                  Keys Rotated
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.quantum_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Keys rotated" value={String(r.keys_rotated ?? cryptoKeyCount)} />
                <StatCard label="Entropy" value={`${r.entropy_bits ?? '—'} bits`} />
                <StatCard label="Rotation time" value={`${r.rotation_time_ms?.toFixed(2) ?? '—'} ms`} />
                <StatCard
                  label="Compute time"
                  value={`${r.computation_time_ms?.toFixed(2) ?? '—'} ms`}
                  sub="O(1) amplitude"
                />
              </div>
              {r.precision_proof && <AmplitudeProof amplitude={r.precision_proof.amplitude} />}
            </div>
          ) : phase === 'idle' ? (
            <EmptyState
              icon={<Lock size={28} style={{ color: 'var(--red)' }} />}
              title="Ready for key rotation"
              description="Set key count and rotation interval then click Rotate Keys."
            />
          ) : null}
        </div>
      </div>
    );
  }

  function BDATab() {
    const phase = bdaPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = bdaPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Target size={16} style={{ color: 'var(--red)' }} />
              BDA Parameters
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Target Count</label>
              <input
                type="number"
                min={1}
                max={50}
                value={bdaTargets}
                onChange={(e) => setBdaTargets(e.target.value)}
                style={inputStyle}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>1 – 50 targets</p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Assessment Type</label>
              <select
                value={bdaAssessmentType}
                onChange={(e) => setBdaAssessmentType(e.target.value)}
                style={inputStyle}
              >
                <option value="strike">Strike</option>
                <option value="collateral">Collateral</option>
                <option value="infrastructure">Infrastructure</option>
              </select>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
              <select
                value={bdaQubits}
                onChange={(e) => setBdaQubits(Number(e.target.value))}
                style={inputStyle}
              >
                {QUBIT_OPTIONS.map((q) => (
                  <option key={q} value={q}>{q}</option>
                ))}
              </select>
            </div>
            {phase === 'error' && <ErrorBanner message={bdaPipeline.state.error ?? 'Unknown error'} />}
            <button onClick={runBDA} disabled={isRunning} style={isRunning ? btnDisabledStyle : btnStyle}>
              {isRunning ? (
                <><Loader2 size={16} style={{ color: 'var(--red)' }} />Assessing…</>
              ) : (
                <><Zap size={16} style={{ color: 'var(--red)' }} />Run BDA</>
              )}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={bdaPipeline.state.steps} />}
          {bdaPipeline.state.result && (
            <VerificationBadge verify={bdaPipeline.state.result.verify ?? null} />
          )}
          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <Target size={18} style={{ color: 'var(--red)' }} />
                  BDA Assessment Complete
                </h3>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', padding: '0.2rem 0.5rem' }}>
                  {r.quantum_engine}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard
                  label="Targets assessed"
                  value={String(r.targets_assessed ?? bdaTargets)}
                />
                <StatCard
                  label="Destruction prob."
                  value={`${r.destruction_probability_pct?.toFixed(1) ?? '—'}%`}
                />
                <StatCard
                  label="Collateral risk"
                  value={`${r.collateral_risk_pct?.toFixed(1) ?? '—'}%`}
                />
                <StatCard
                  label="Compute time"
                  value={`${r.computation_time_ms?.toFixed(2) ?? '—'} ms`}
                  sub="O(1) amplitude"
                />
              </div>
              {r.precision_proof && <AmplitudeProof amplitude={r.precision_proof.amplitude} />}
            </div>
          ) : phase === 'idle' ? (
            <EmptyState
              icon={<Target size={28} style={{ color: 'var(--red)' }} />}
              title="Ready for BDA"
              description="Set target count and assessment type then click Run BDA."
            />
          ) : null}
        </div>
      </div>
    );
  }

  // ── Tab definitions ────────────────────────────────────────────────────────

  const tabs = [
    {
      id: 'iff',
      label: 'IFF Verify',
      icon: <Crosshair size={14} style={{ color: 'var(--red)' }} />,
      content: <IFFTab />,
    },
    {
      id: 'route',
      label: 'Route Optimize',
      icon: <Map size={14} style={{ color: 'var(--red)' }} />,
      content: <RouteTab />,
    },
    {
      id: 'swarm',
      label: 'Swarm Coordinate',
      icon: <Radio size={14} style={{ color: 'var(--red)' }} />,
      content: <SwarmTab />,
    },
    {
      id: 'crypto',
      label: 'Crypto Rotate',
      icon: <Lock size={14} style={{ color: 'var(--red)' }} />,
      content: <CryptoTab />,
    },
    {
      id: 'bda',
      label: 'BDA Assess',
      icon: <Target size={14} style={{ color: 'var(--red)' }} />,
      content: <BDATab />,
    },
  ];

  // ── ModuleLayout stats ─────────────────────────────────────────────────────

  const layoutStats = [
    {
      label: 'Engine',
      value: iffPipeline.state.result?.compute?.quantum_engine ?? 'O(1)',
    },
    {
      label: 'Air-Gap',
      value: 'Sovereign Mode',
    },
    {
      label: 'Certainty',
      value: '≥ 0.995',
    },
    {
      label: 'Latency',
      value: '< 5ms',
    },
  ];

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <ModuleLayout
      title="Military Intelligence"
      subtitle="IFF · Frequency Hopping · Route Optimization · Swarm Coordination · BDA"
      accentColor="red"
      icon={<Crosshair size={24} style={{ color: 'var(--red)' }} />}
      badge="NATO STANAG"
      stats={layoutStats}
      tabs={tabs}
      historyModule="military"
    >
      <CompetitiveEdge />
    </ModuleLayout>
  );
}
