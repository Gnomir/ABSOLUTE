'use client';

import React, { useState, useEffect } from 'react';
import {
  AlertCircle,
  BarChart3,
  CheckCircle,
  Loader2,
  Network,
  Users,
  Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';

// ─── Types ────────────────────────────────────────────────────────────────────

interface Alliance {
  id: string;
  use_case: string;
  agent_count: number;
  domain: string;
  agents: string[];
  price_usd_session?: number;
}

interface Agent {
  name: string;
  group: string;
  desc: string;
  price_usd?: number;
}

interface ExecuteResult {
  status: string;
  alliance_id?: string;
  mission: string;
  agents_deployed: number;
  certainty: number;
  result_hash: string;
  execution_time_ms: number;
  coalition_dissolved: boolean;
  quantum_engine?: string;
  computation_time_ms?: number;
  precision_proof?: { amplitude: number };
}

// ─── Shared inline styles ─────────────────────────────────────────────────────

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

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
  display: 'flex',
  flexDirection: 'column',
  gap: '1rem',
};

const btnPrimary: React.CSSProperties = {
  width: '100%',
  padding: '0.65rem 1.25rem',
  background: 'transparent',
  border: '1px solid var(--cyan)',
  color: 'var(--cyan)',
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

// ─── Sub-components ───────────────────────────────────────────────────────────

function StatCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{label}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1.2 }}>{value}</p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>{sub}</p>}
    </div>
  );
}

function CompetitiveEdge() {
  return (
    <div
      style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        borderLeft: '3px solid var(--cyan)',
        padding: '1rem 1.25rem',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <Network size={16} style={{ color: 'var(--cyan)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          Digital Specnaz — 15 AI agents, zero overlap
        </span>
        <span
          style={{
            marginLeft: 'auto',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.55rem',
            border: '1px solid var(--cyan)',
            color: 'var(--cyan)',
            padding: '0.15rem 0.5rem',
            letterSpacing: '0.06em',
            fontWeight: 700,
          }}
        >
          SHA-256 Sealed
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem', textAlign: 'center' }}>
        {[
          { label: 'Agents', ours: '15 Digital Specnaz', theirs: 'monolithic LLM' },
          { label: 'Certainty', ours: '0.96+ (O(√N))', theirs: 'probabilistic' },
          { label: 'Mission seal', ours: 'SHA-256 immutable', theirs: 'none / audit log only' },
        ].map(c => (
          <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.35rem' }}>{c.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--cyan)' }}>{c.ours}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textDecoration: 'line-through', marginTop: '0.2rem' }}>{c.theirs}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Main Page Component ───────────────────────────────────────────────────────

export default function CoalitionPage() {
  const historyManager = useHistory('coalition');

  // ── Shared data loaded on mount ────────────────────────────────────────────
  const [alliances, setAlliances] = useState<Alliance[]>([]);
  const [agents, setAgents]       = useState<Agent[]>([]);
  const [dataLoading, setDataLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const [a, ag] = await Promise.allSettled([
          apiClient.get('/coalition/alliances'),
          apiClient.get('/coalition/agents'),
        ]);
        if (a.status === 'fulfilled')  setAlliances(a.value.data?.alliances ?? a.value.data ?? []);
        if (ag.status === 'fulfilled') setAgents(ag.value.data?.agents ?? ag.value.data ?? []);
      } catch { /* silent */ } finally {
        setDataLoading(false);
      }
    }
    load();
  }, []);

  // ── Execute Alliance state ─────────────────────────────────────────────────
  const [selectedAlliance, setSelectedAlliance] = useState('');
  const [allianceMission, setAllianceMission]   = useState('');
  const alliancePipeline = usePipeline<ExecuteResult>();

  // ── Custom Mission state ───────────────────────────────────────────────────
  const [customAgents, setCustomAgents]   = useState('');
  const [customMission, setCustomMission] = useState('');
  const customPipeline = usePipeline<ExecuteResult>();

  // ── Auto-save: Alliance Execute ────────────────────────────────────────────
  useEffect(() => {
    if (alliancePipeline.state.phase === 'done' && alliancePipeline.state.result) {
      const r = alliancePipeline.state.result.compute;
      const v = alliancePipeline.state.result.verify;
      historyManager.save({
        operation: 'alliance_execute',
        label: `Alliance ${r.alliance_id ?? selectedAlliance} · ${r.agents_deployed} agents · ${((r.certainty ?? 0) * 100).toFixed(1)}%`,
        result: {
          alliance_id: r.alliance_id,
          mission: r.mission,
          agents_deployed: r.agents_deployed,
          certainty: r.certainty,
          result_hash: r.result_hash,
          coalition_dissolved: r.coalition_dissolved,
        },
        amplitude: v ? v.certainty : r.precision_proof?.amplitude,
        certainty: v?.certainty ?? r.certainty,
        engine: r.quantum_engine,
        qubits: 512,
        compute_ms: r.computation_time_ms ?? r.execution_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alliancePipeline.state.phase]);

  // ── Auto-save: Custom Mission ──────────────────────────────────────────────
  useEffect(() => {
    if (customPipeline.state.phase === 'done' && customPipeline.state.result) {
      const r = customPipeline.state.result.compute;
      const v = customPipeline.state.result.verify;
      historyManager.save({
        operation: 'custom_execute',
        label: `Custom mission · ${r.agents_deployed} agents · certainty ${((r.certainty ?? 0) * 100).toFixed(1)}%`,
        result: {
          mission: r.mission,
          agents_deployed: r.agents_deployed,
          certainty: r.certainty,
          result_hash: r.result_hash,
          coalition_dissolved: r.coalition_dissolved,
        },
        amplitude: v ? v.certainty : r.precision_proof?.amplitude,
        certainty: v?.certainty ?? r.certainty,
        engine: r.quantum_engine,
        qubits: 512,
        compute_ms: r.computation_time_ms ?? r.execution_time_ms,
        verified: v?.verified ?? false,
        cert_id: v?.certificate_id,
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customPipeline.state.phase]);

  // ── Run handlers ───────────────────────────────────────────────────────────

  async function runAlliance() {
    if (!selectedAlliance) return;
    await alliancePipeline.run(
      () =>
        apiClient
          .post('/coalition/alliance/execute', {
            alliance_id: selectedAlliance,
            mission: allianceMission || 'default_mission',
          })
          .then(r => r.data),
      {
        taskType: 'coalition_alliance',
        module: 'coalition',
        operation: 'alliance_execute',
        params: { alliance_id: selectedAlliance },
      },
    );
  }

  async function runCustom() {
    const agentList = customAgents
      .split(/[\n,]/)
      .map(s => s.trim())
      .filter(Boolean);
    if (!agentList.length) return;
    await customPipeline.run(
      () =>
        apiClient
          .post('/coalition/custom/execute', {
            agents: agentList,
            mission: customMission || 'default_mission',
          })
          .then(r => r.data),
      {
        taskType: 'coalition_custom',
        module: 'coalition',
        operation: 'custom_execute',
        params: { agent_count: agentList.length },
      },
    );
  }

  // ── Tab components ─────────────────────────────────────────────────────────

  function ExecuteAllianceTab() {
    const phase = alliancePipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = alliancePipeline.state.result?.compute;

    const selectedAllianceObj = alliances.find(a => a.id === selectedAlliance);

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Users size={16} style={{ color: 'var(--cyan)' }} />
              Execute Alliance
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Alliance</label>
              {dataLoading ? (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                  <Loader2 size={14} />Loading alliances…
                </div>
              ) : (
                <select value={selectedAlliance} onChange={e => setSelectedAlliance(e.target.value)} style={inputStyle}>
                  <option value="">Select an alliance…</option>
                  {alliances.map(a => (
                    <option key={a.id} value={a.id}>
                      {a.use_case} ({a.agent_count} agents)
                    </option>
                  ))}
                </select>
              )}
            </div>
            {selectedAllianceObj && (
              <div style={{ padding: '0.75rem', background: 'rgba(0,240,255,0.06)', border: '1px solid rgba(0,240,255,0.2)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <p style={{ fontWeight: 700, color: 'var(--cyan)', marginBottom: '0.25rem', marginTop: 0 }}>{selectedAllianceObj.use_case}</p>
                <p style={{ color: 'var(--text-dim)', textTransform: 'capitalize', margin: 0 }}>{selectedAllianceObj.domain} · {selectedAllianceObj.agent_count} agents</p>
              </div>
            )}
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission</label>
              <input
                type="text"
                value={allianceMission}
                onChange={e => setAllianceMission(e.target.value)}
                placeholder="e.g. threat_analysis"
                style={inputStyle}
              />
            </div>
            {phase === 'error' && (
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                <span>{alliancePipeline.state.error}</span>
              </div>
            )}
            <button
              onClick={runAlliance}
              disabled={isRunning || !selectedAlliance}
              style={{ ...btnPrimary, opacity: (isRunning || !selectedAlliance) ? 0.5 : 1, cursor: (isRunning || !selectedAlliance) ? 'not-allowed' : 'pointer' }}
            >
              {isRunning ? (
                <><Loader2 size={14} />Executing…</>
              ) : (
                <><Users size={14} />Execute Alliance</>
              )}
            </button>
          </div>

          {/* Alliance list as selection helper */}
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', overflow: 'hidden' }}>
            <div style={{ padding: '0.65rem 1rem', borderBottom: '1px solid var(--border)' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block' }}>Available Alliances</p>
            </div>
            {dataLoading ? (
              <div style={{ padding: '1rem', display: 'flex', justifyContent: 'center' }}><Loader2 size={18} style={{ color: 'var(--text-dim)' }} /></div>
            ) : alliances.length === 0 ? (
              <p style={{ padding: '1rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>No alliances loaded</p>
            ) : (
              <div style={{ maxHeight: '13rem', overflowY: 'auto' }}>
                {alliances.map(a => (
                  <button
                    key={a.id}
                    onClick={() => setSelectedAlliance(a.id)}
                    style={{
                      width: '100%',
                      textAlign: 'left',
                      padding: '0.65rem 1rem',
                      background: selectedAlliance === a.id ? 'rgba(0,240,255,0.06)' : 'transparent',
                      border: 'none',
                      borderBottom: '1px solid var(--border)',
                      cursor: 'pointer',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-primary)' }}>{a.use_case}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{a.agent_count}</span>
                    </div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textTransform: 'capitalize', marginTop: '0.2rem', marginBottom: 0 }}>{a.domain}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Results */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={alliancePipeline.state.steps} />}
          {alliancePipeline.state.result && (
            <VerificationBadge verify={alliancePipeline.state.result.verify ?? null} />
          )}

          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <CheckCircle size={18} style={{ color: 'var(--cyan)' }} />
                  Mission Complete
                </h3>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.55rem',
                  fontWeight: 700,
                  padding: '0.15rem 0.5rem',
                  border: `1px solid ${r.coalition_dissolved ? 'var(--mint)' : 'var(--border)'}`,
                  color: r.coalition_dissolved ? 'var(--mint)' : 'var(--text-dim)',
                }}>
                  {r.coalition_dissolved ? 'DISSOLVED' : 'ACTIVE'}
                </span>
                {r.quantum_engine && (
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.2rem 0.5rem' }}>
                    {r.quantum_engine}
                  </span>
                )}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0.75rem' }}>
                <StatCard label="Agents Deployed" value={String(r.agents_deployed ?? 0)} />
                <StatCard label="Certainty" value={`${((r.certainty ?? 0) * 100).toFixed(2)}%`} />
                <StatCard label="Execution Time" value={`${r.execution_time_ms?.toFixed(1) ?? '—'} ms`} />
                <StatCard label="Mission" value={r.mission ?? '—'} />
              </div>
              {r.result_hash && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>SHA-256 Mission Seal</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', wordBreak: 'break-all', margin: 0 }}>{r.result_hash}</p>
                </div>
              )}
            </div>
          ) : phase === 'idle' ? (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
              <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(0,240,255,0.06)', border: '1px solid var(--cyan)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Users size={28} style={{ color: 'var(--cyan)' }} />
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Ready to execute</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', maxWidth: '20rem' }}>
                Select an alliance and enter a mission, then click{' '}
                <strong style={{ color: 'var(--cyan)' }}>Execute Alliance</strong> to deploy the Digital Specnaz coalition.
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function CustomMissionTab() {
    const phase = customPipeline.state.phase;
    const isRunning = phase !== 'idle' && phase !== 'done' && phase !== 'error';
    const r = customPipeline.state.result?.compute;

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        {/* Form */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          <div style={panelStyle}>
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
              <Zap size={16} style={{ color: 'var(--cyan)' }} />
              Custom Mission
            </h3>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Agents (one per line or comma-separated)</label>
              <textarea
                rows={5}
                value={customAgents}
                onChange={e => setCustomAgents(e.target.value)}
                placeholder={'SHADOW_ANALYST\nQUANTUM_GUARDIAN\nCRYPTO_SENTINEL'}
                style={{ ...inputStyle, resize: 'none' }}
              />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                {customAgents.split(/[\n,]/).map(s => s.trim()).filter(Boolean).length} agents selected
              </p>
            </div>
            <div>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Mission Description</label>
              <input
                type="text"
                value={customMission}
                onChange={e => setCustomMission(e.target.value)}
                placeholder="e.g. critical_infrastructure_protection"
                style={inputStyle}
              />
            </div>
            {phase === 'error' && (
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <AlertCircle size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
                <span>{customPipeline.state.error}</span>
              </div>
            )}
            <button
              onClick={runCustom}
              disabled={isRunning || !customAgents.trim()}
              style={{ ...btnPrimary, opacity: (isRunning || !customAgents.trim()) ? 0.5 : 1, cursor: (isRunning || !customAgents.trim()) ? 'not-allowed' : 'pointer' }}
            >
              {isRunning ? (
                <><Loader2 size={14} />Executing…</>
              ) : (
                <><Zap size={14} />Execute Custom Mission</>
              )}
            </button>
          </div>

          {/* Quick-select agents from loaded list */}
          {!dataLoading && agents.length > 0 && (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', overflow: 'hidden' }}>
              <div style={{ padding: '0.65rem 1rem', borderBottom: '1px solid var(--border)' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block' }}>Quick-add Agents</p>
              </div>
              <div style={{ maxHeight: '13rem', overflowY: 'auto' }}>
                {agents.slice(0, 10).map(a => (
                  <button
                    key={a.name}
                    onClick={() => {
                      const current = customAgents.split(/[\n,]/).map(s => s.trim()).filter(Boolean);
                      if (!current.includes(a.name)) {
                        setCustomAgents(prev => prev ? `${prev}\n${a.name}` : a.name);
                      }
                    }}
                    style={{
                      width: '100%',
                      textAlign: 'left',
                      padding: '0.6rem 1rem',
                      background: 'transparent',
                      border: 'none',
                      borderBottom: '1px solid var(--border)',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.5rem',
                    }}
                  >
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-primary)' }}>{a.name}</span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--cyan)', color: 'var(--cyan)', padding: '0.1rem 0.4rem', fontWeight: 700 }}>
                      {a.group}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Results */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {phase !== 'idle' && <PipelineProgress steps={customPipeline.state.steps} />}
          {customPipeline.state.result && (
            <VerificationBadge verify={customPipeline.state.result.verify ?? null} />
          )}

          {r ? (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                  <CheckCircle size={18} style={{ color: 'var(--cyan)' }} />
                  Custom Mission Complete
                </h3>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.55rem',
                  fontWeight: 700,
                  padding: '0.15rem 0.5rem',
                  border: `1px solid ${r.coalition_dissolved ? 'var(--mint)' : 'var(--border)'}`,
                  color: r.coalition_dissolved ? 'var(--mint)' : 'var(--text-dim)',
                }}>
                  {r.coalition_dissolved ? 'DISSOLVED' : 'ACTIVE'}
                </span>
                {r.quantum_engine && (
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.2rem 0.5rem' }}>
                    {r.quantum_engine}
                  </span>
                )}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0.75rem' }}>
                <StatCard label="Agents Deployed" value={String(r.agents_deployed ?? 0)} />
                <StatCard label="Certainty" value={`${((r.certainty ?? 0) * 100).toFixed(2)}%`} />
                <StatCard label="Execution Time" value={`${r.execution_time_ms?.toFixed(1) ?? '—'} ms`} />
                <StatCard label="Mission" value={r.mission ?? '—'} />
              </div>
              {r.result_hash && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>SHA-256 Mission Seal</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', wordBreak: 'break-all', margin: 0 }}>{r.result_hash}</p>
                </div>
              )}
            </div>
          ) : phase === 'idle' ? (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
              <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(0,240,255,0.06)', border: '1px solid var(--cyan)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Zap size={28} style={{ color: 'var(--cyan)' }} />
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Ready for custom mission</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', maxWidth: '20rem' }}>
                Enter agent names and a mission, then click{' '}
                <strong style={{ color: 'var(--cyan)' }}>Execute Custom Mission</strong> to assemble a bespoke coalition.
              </p>
            </div>
          ) : null}
        </div>
      </div>
    );
  }

  function AgentsAlliancesTab() {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.5rem' }}>
        {/* Agents grid */}
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', overflow: 'hidden' }}>
          <div style={{ padding: '0.75rem 1.25rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Network size={14} style={{ color: 'var(--cyan)' }} />
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Digital Specnaz Agents</h3>
            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{agents.length} total</span>
          </div>
          {dataLoading ? (
            <div style={{ padding: '1.5rem', display: 'flex', justifyContent: 'center' }}><Loader2 size={18} style={{ color: 'var(--text-dim)' }} /></div>
          ) : agents.length === 0 ? (
            <p style={{ padding: '1.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>No agents loaded</p>
          ) : (
            <div style={{ maxHeight: '30rem', overflowY: 'auto' }}>
              {agents.map(a => (
                <div key={a.name} style={{ padding: '0.65rem 1.25rem', borderBottom: '1px solid var(--border)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-primary)' }}>{a.name}</span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--cyan)', color: 'var(--cyan)', padding: '0.1rem 0.4rem', fontWeight: 700 }}>
                      {a.group}
                    </span>
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', margin: 0 }}>{a.desc}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Alliances list */}
        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', overflow: 'hidden' }}>
          <div style={{ padding: '0.75rem 1.25rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Users size={14} style={{ color: 'var(--cyan)' }} />
            <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Pre-built Alliances</h3>
            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{alliances.length} alliances</span>
          </div>
          {dataLoading ? (
            <div style={{ padding: '1.5rem', display: 'flex', justifyContent: 'center' }}><Loader2 size={18} style={{ color: 'var(--text-dim)' }} /></div>
          ) : alliances.length === 0 ? (
            <p style={{ padding: '1.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>No alliances loaded</p>
          ) : (
            <div style={{ maxHeight: '30rem', overflowY: 'auto' }}>
              {alliances.map(a => (
                <div key={a.id} style={{ padding: '0.75rem 1.25rem', borderBottom: '1px solid var(--border)' }}>
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem', marginBottom: '0.25rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.3 }}>{a.use_case}</span>
                    <span style={{ flexShrink: 0, fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.1rem 0.35rem' }}>
                      {a.agent_count} agents
                    </span>
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textTransform: 'capitalize', marginBottom: '0.5rem', marginTop: 0 }}>{a.domain}</p>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', flexWrap: 'wrap' }}>
                    {a.agents.slice(0, 4).map(name => (
                      <span key={name} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', background: 'rgba(0,240,255,0.06)', border: '1px solid rgba(0,240,255,0.15)', color: 'var(--cyan)', padding: '0.1rem 0.35rem' }}>
                        {name}
                      </span>
                    ))}
                    {a.agents.length > 4 && (
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>+{a.agents.length - 4} more</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  }

  // ── Layout stats ───────────────────────────────────────────────────────────

  const lastResult = alliancePipeline.state.result?.compute ?? customPipeline.state.result?.compute;
  const layoutStats = [
    { label: 'Total Agents', value: dataLoading ? '…' : String(agents.length), delta: 'Digital Specnaz' },
    { label: 'Alliances', value: dataLoading ? '…' : String(alliances.length) },
    {
      label: 'Last certainty',
      value: lastResult ? `${((lastResult.certainty ?? 0) * 100).toFixed(1)}%` : '—',
    },
    {
      label: 'Last deployed',
      value: lastResult ? String(lastResult.agents_deployed) : '—',
    },
  ];

  // ── Tab definitions ────────────────────────────────────────────────────────

  const tabs = [
    {
      id: 'alliance',
      label: 'Execute Alliance',
      icon: <Users size={14} />,
      content: <ExecuteAllianceTab />,
    },
    {
      id: 'custom',
      label: 'Custom Mission',
      icon: <Zap size={14} />,
      content: <CustomMissionTab />,
    },
    {
      id: 'agents',
      label: 'Agents & Alliances',
      icon: <BarChart3 size={14} />,
      content: <AgentsAlliancesTab />,
    },
  ];

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div style={{ maxWidth: '80rem', margin: '0 auto', padding: '1.5rem 1rem' }}>
      <ModuleLayout
        title="Coalition Orchestrator"
        subtitle="15 Digital Specnaz agents · 7 alliances · SHA-256 mission seal"
        accentColor="indigo"
        icon={<Network size={24} />}
        badge="15 Specnaz Agents"
        stats={layoutStats}
        tabs={tabs}
        historyModule="coalition"
      >
        <CompetitiveEdge />
      </ModuleLayout>
    </div>
  );
}
