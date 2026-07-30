'use client'

import { useState, useEffect, useCallback } from 'react'
import { Network, Server, Cpu, Globe, Activity, CheckCircle, AlertCircle, RefreshCw, Play, Shield, Zap } from 'lucide-react'
import apiClient from '@/lib/api-client'

// ── Types ─────────────────────────────────────────────────────────────────────

interface AQPUNode {
  node_id: string
  node_type: string
  endpoint: string
  aqpu_version: string
  capabilities: string[]
  max_qubits: number
  location: string
  region: string
  status: 'active' | 'inactive' | 'degraded'
  registered_at: number
  last_heartbeat: number | null
  jobs_completed: number
}

interface NetworkStats {
  total_nodes: number
  active_nodes: number
  total_jobs_completed: number
  network_consensus_rate: number
  genesis_nodes: number
  registered_nodes: number
  avg_max_qubits: number
  capabilities_union: string[]
}

interface NetworkTopology {
  nodes: AQPUNode[]
  edges: Array<{ source: string; target: string; weight: number }>
  merkle_root: string
  topology_hash: string
}

interface FederatedJob {
  job_id: string
  status: string
  amplitude: number
  consensus_probability: number
  merkle_root: string
  nodes_participated: number
  elapsed_ms: number
}

interface ComputePayload {
  qubits: number
  targets: number[]
  node_ids?: string[]
  min_consensus?: number
}

// ── Styles ────────────────────────────────────────────────────────────────────

const ACCENT = 'var(--cyan)'

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
  display: 'flex',
  flexDirection: 'column',
  gap: '1rem',
}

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
}

const labelStyle: React.CSSProperties = {
  fontFamily: 'var(--font-mono)',
  fontSize: '0.58rem',
  letterSpacing: '0.1em',
  color: 'var(--text-dim)',
  display: 'block',
  marginBottom: '0.35rem',
}

const btnStyle: React.CSSProperties = {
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
  gap: '0.5rem',
}

const btnDisabledStyle: React.CSSProperties = { ...btnStyle, opacity: 0.5, cursor: 'not-allowed' }

// ── Helpers ───────────────────────────────────────────────────────────────────

function statusColor(status: string): string {
  if (status === 'active') return 'var(--mint)'
  if (status === 'degraded') return 'var(--amber)'
  return 'var(--red)'
}

function nodeTypeIcon(type: string) {
  if (type.includes('sovereign') || type.includes('ukraine')) return '🇺🇦'
  if (type.includes('nato')) return '🛡️'
  if (type.includes('eu')) return '🇪🇺'
  if (type.includes('commercial')) return '💼'
  return '🌐'
}

function formatQubits(n: number): string {
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)}B`
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`
  return String(n)
}

function StatCard({ icon: Icon, label, value, sub, accent = ACCENT }: {
  icon: React.ElementType
  label: string
  value: string | number
  sub?: string
  accent?: string
}) {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem' }}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)', margin: '0 0 0.25rem' }}>{label}</p>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.35rem', fontWeight: 700, color: 'var(--text-primary)', lineHeight: 1, margin: 0 }}>{value}</p>
          {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', margin: '0.2rem 0 0' }}>{sub}</p>}
        </div>
        <Icon size={16} style={{ color: accent, opacity: 0.8 }} />
      </div>
    </div>
  )
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function FederatedPage() {
  const [nodes, setNodes] = useState<AQPUNode[]>([])
  const [stats, setStats] = useState<NetworkStats | null>(null)
  const [topology, setTopology] = useState<NetworkTopology | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [activeTab, setActiveTab] = useState<'nodes' | 'compute' | 'topology' | 'verify'>('nodes')

  const [computeQubits, setComputeQubits] = useState(1000)
  const [computeTarget, setComputeTarget] = useState(1.0)
  const [minConsensus, setMinConsensus] = useState(0.67)
  const [selectedNodes, setSelectedNodes] = useState<string[]>([])
  const [computeResult, setComputeResult] = useState<FederatedJob | null>(null)
  const [computing, setComputing] = useState(false)

  const [verifyAmplitude, setVerifyAmplitude] = useState(0.9999)
  const [verifyQubits, setVerifyQubits] = useState(1000)
  const [verifyResult, setVerifyResult] = useState<any>(null)
  const [verifying, setVerifying] = useState(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [nodesRes, statsRes, topoRes] = await Promise.allSettled([
        apiClient.get('/federated/nodes'),
        apiClient.get('/federated/stats'),
        apiClient.get('/federated/topology'),
      ])
      if (nodesRes.status === 'fulfilled') {
        const data = nodesRes.value.data
        setNodes(Array.isArray(data) ? data : data?.nodes ?? [])
      }
      if (statsRes.status === 'fulfilled') setStats(statsRes.value.data)
      if (topoRes.status === 'fulfilled') setTopology(topoRes.value.data)
    } catch (e: any) {
      setError(e?.message ?? 'Failed to load federated network data')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadData() }, [loadData])

  const handleCompute = async () => {
    setComputing(true)
    setComputeResult(null)
    try {
      const payload: ComputePayload = { qubits: computeQubits, targets: [computeTarget], min_consensus: minConsensus }
      if (selectedNodes.length > 0) payload.node_ids = selectedNodes
      const res = await apiClient.post('/federated/compute', payload)
      setComputeResult(res.data)
    } catch (e: any) {
      setComputeResult({ error: e?.response?.data?.detail ?? e?.message } as any)
    } finally {
      setComputing(false)
    }
  }

  const handleVerify = async () => {
    setVerifying(true)
    setVerifyResult(null)
    try {
      const res = await apiClient.post('/federated/verify', { amplitude: verifyAmplitude, qubits: verifyQubits })
      setVerifyResult(res.data)
    } catch (e: any) {
      setVerifyResult({ error: e?.response?.data?.detail ?? e?.message })
    } finally {
      setVerifying(false)
    }
  }

  const activeCount = nodes.filter(n => n.status === 'active').length
  const totalQubits = nodes.reduce((s, n) => s + n.max_qubits, 0)

  const tabs = [
    { id: 'nodes' as const, label: 'Nodes' },
    { id: 'compute' as const, label: 'Compute' },
    { id: 'topology' as const, label: 'Topology' },
    { id: 'verify' as const, label: 'Cross-Verify' },
  ]

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-void)', color: 'var(--text-primary)', padding: '1.5rem' }}>

      {/* Header */}
      <div style={{ marginBottom: '2rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
          <div style={{ padding: '0.5rem', background: 'var(--bg-panel)', border: '1px solid var(--border)' }}>
            <Network size={20} style={{ color: ACCENT }} />
          </div>
          <div>
            <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
              Federated AQPU Network
            </h1>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', margin: 0 }}>
              Phase 5 — Decentralized AQPU nodes · Merkle consensus · Cross-node verification
            </p>
          </div>
          <button
            onClick={loadData}
            disabled={loading}
            style={{ marginLeft: 'auto', padding: '0.4rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}
            title="Refresh"
          >
            <RefreshCw size={14} style={{ color: 'var(--text-dim)' }} />
          </button>
        </div>

        <div style={{ marginTop: '0.75rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.5rem 1rem' }}>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: ACCENT, letterSpacing: '0.06em' }}>COMPETITIVE EDGE: </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
            Sovereign federated computation across UA + EU + NATO nodes · Merkle-rooted consensus · Air-gap + PUF-bound ·{' '}
          </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: ACCENT }}>IBM/Google have no federated sovereign mode</span>
        </div>
      </div>

      {/* Stats row */}
      {stats && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
          <StatCard icon={Server}   label="Total Nodes"   value={stats.total_nodes} />
          <StatCard icon={Activity} label="Active"        value={stats.active_nodes} sub={`${activeCount}/${nodes.length}`} accent="var(--mint)" />
          <StatCard icon={Zap}      label="Jobs Done"     value={stats.total_jobs_completed?.toLocaleString() ?? '0'} accent="var(--violet)" />
          <StatCard icon={Shield}   label="Consensus"     value={`${((stats.network_consensus_rate ?? 0) * 100).toFixed(0)}%`} />
          <StatCard icon={Cpu}      label="Max Qubits"    value={formatQubits(totalQubits)} sub="combined" accent="var(--amber)" />
          <StatCard icon={Globe}    label="Genesis Nodes" value={stats.genesis_nodes ?? 3} sub="pre-configured" />
        </div>
      )}

      {error && (
        <div style={{ marginBottom: '1rem', background: 'var(--bg-panel)', border: '1px solid var(--red)', padding: '0.75rem 1rem', display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
          <AlertCircle size={14} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '0.1rem' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)' }}>{error}</span>
        </div>
      )}

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '0.25rem', marginBottom: '1.5rem', borderBottom: '1px solid var(--border)' }}>
        {tabs.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              padding: '0.5rem 1rem',
              background: 'transparent',
              border: 'none',
              borderBottom: activeTab === tab.id ? `2px solid ${ACCENT}` : '2px solid transparent',
              color: activeTab === tab.id ? ACCENT : 'var(--text-dim)',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.65rem',
              fontWeight: activeTab === tab.id ? 700 : 400,
              letterSpacing: '0.06em',
              cursor: 'pointer',
              marginBottom: '-1px',
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Nodes Tab ─────────────────────────────────────────────────────────── */}
      {activeTab === 'nodes' && (
        <div>
          {loading ? (
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Loading nodes…</p>
          ) : nodes.length === 0 ? (
            <div style={{ ...panelStyle, padding: '2rem', alignItems: 'center', justifyContent: 'center' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                No nodes registered. Start server and register your first node.
              </p>
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem' }}>
              {nodes.map(node => (
                <div key={node.node_id} style={{ ...panelStyle, gap: '0.75rem' }}>
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <span style={{ fontSize: '1.1rem' }}>{nodeTypeIcon(node.node_type)}</span>
                      <div>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>{node.node_id}</p>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', margin: 0 }}>{node.region}</p>
                      </div>
                    </div>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', padding: '0.15rem 0.45rem', border: '1px solid var(--border)', color: statusColor(node.status) }}>
                      ● {node.status}
                    </span>
                  </div>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                    {([
                      ['AQPU version', node.aqpu_version, ACCENT],
                      ['Max qubits', formatQubits(node.max_qubits), 'var(--text-primary)'],
                      ['Jobs completed', String(node.jobs_completed), 'var(--mint)'],
                    ] as [string, string, string][]).map(([k, v, color]) => (
                      <div key={k} style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{k}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color }}>{v}</span>
                      </div>
                    ))}
                  </div>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                    {(node.capabilities ?? []).slice(0, 4).map(cap => (
                      <span key={cap} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-dim)' }}>
                        {cap}
                      </span>
                    ))}
                    {(node.capabilities ?? []).length > 4 && (
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-dim)' }}>
                        +{node.capabilities.length - 4}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Compute Tab ───────────────────────────────────────────────────────── */}
      {activeTab === 'compute' && (
        <div style={{ maxWidth: '42rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Federated Amplitude Computation</p>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
              <div>
                <label style={labelStyle}>Qubits</label>
                <input type="number" value={computeQubits} onChange={e => setComputeQubits(Number(e.target.value))} min={1} max={1023} style={inputStyle} />
              </div>
              <div>
                <label style={labelStyle}>Target amplitude [0–1]</label>
                <input type="number" value={computeTarget} onChange={e => setComputeTarget(Number(e.target.value))} min={0} max={1} step={0.01} style={inputStyle} />
              </div>
              <div>
                <label style={labelStyle}>Min consensus [0.5–1.0]</label>
                <input type="number" value={minConsensus} onChange={e => setMinConsensus(Number(e.target.value))} min={0.5} max={1} step={0.05} style={inputStyle} />
              </div>
              <div>
                <label style={labelStyle}>Node filter (optional)</label>
                <select
                  multiple
                  value={selectedNodes}
                  onChange={e => setSelectedNodes(Array.from(e.target.selectedOptions, o => o.value))}
                  style={{ ...inputStyle, height: '5rem' }}
                >
                  {nodes.map(n => (
                    <option key={n.node_id} value={n.node_id}>{nodeTypeIcon(n.node_type)} {n.node_id}</option>
                  ))}
                </select>
              </div>
            </div>
            <button onClick={handleCompute} disabled={computing} style={computing ? btnDisabledStyle : btnStyle}>
              <Play size={14} />
              {computing ? 'Computing across nodes…' : 'Run Federated Compute'}
            </button>
          </div>

          {computeResult && (
            <div style={{ ...panelStyle, marginTop: '1rem' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', margin: 0 }}>RESULT</p>
              {'error' in (computeResult as any) ? (
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)' }}>{(computeResult as any).error}</p>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem' }}>
                  {([
                    ['Job ID', ((computeResult as any).job_id?.slice(0, 16) ?? '') + '…'],
                    ['Status', (computeResult as any).status],
                    ['Amplitude', ((computeResult as any).amplitude ?? 0).toFixed(8)],
                    ['Consensus P', ((computeResult as any).consensus_probability ?? 0).toFixed(4)],
                    ['Nodes used', String((computeResult as any).nodes_participated)],
                    ['Elapsed', `${((computeResult as any).elapsed_ms ?? 0).toFixed(2)} ms`],
                    ['Merkle root', (((computeResult as any).merkle_root ?? '').slice(0, 20)) + '…'],
                  ] as [string, string][]).map(([k, v]) => (
                    <div key={k} style={{ display: 'flex', justifyContent: 'space-between', background: 'var(--bg-elevated)', padding: '0.35rem 0.6rem' }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{k}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)' }}>{v}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ── Topology Tab ──────────────────────────────────────────────────────── */}
      {activeTab === 'topology' && (
        <div style={{ maxWidth: '48rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {topology ? (
            <>
              <div style={panelStyle}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Network Topology</p>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem' }}>
                  <div style={{ background: 'var(--bg-elevated)', padding: '0.75rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>Merkle Root</span>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, wordBreak: 'break-all', margin: '0.25rem 0 0' }}>
                      {topology.merkle_root}
                    </p>
                  </div>
                  <div style={{ background: 'var(--bg-elevated)', padding: '0.75rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>Topology Hash</span>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, wordBreak: 'break-all', margin: '0.25rem 0 0' }}>
                      {topology.topology_hash}
                    </p>
                  </div>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                  {(topology.edges ?? []).map((edge, i) => (
                    <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'var(--bg-elevated)', padding: '0.35rem 0.75rem' }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT }}>{edge.source}</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>─── {(edge.weight * 100).toFixed(0)}% ───▶</span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)' }}>{edge.target}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div style={panelStyle}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Node Summary</p>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr>
                        {['Node', 'Type', 'Max Q', 'Status', 'Jobs'].map((h, i) => (
                          <th key={h} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', textAlign: i < 2 ? 'left' : 'right', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)', fontWeight: 400 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {(topology.nodes ?? nodes).map(node => (
                        <tr key={node.node_id} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', padding: '0.4rem 0' }}>{node.node_id}</td>
                          <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', padding: '0.4rem 0' }}>{node.node_type}</td>
                          <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: ACCENT, padding: '0.4rem 0', textAlign: 'right' }}>{formatQubits(node.max_qubits)}</td>
                          <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: statusColor(node.status), padding: '0.4rem 0', textAlign: 'right' }}>● {node.status}</td>
                          <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', padding: '0.4rem 0', textAlign: 'right' }}>{node.jobs_completed}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Loading topology…</p>
          )}
        </div>
      )}

      {/* ── Verify Tab ────────────────────────────────────────────────────────── */}
      {activeTab === 'verify' && (
        <div style={{ maxWidth: '42rem', display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.25rem' }}>Cross-Node Amplitude Verification</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', margin: 0 }}>
                Verify an amplitude value across all active nodes via Merkle consensus.
              </p>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
              <div>
                <label style={labelStyle}>Amplitude to verify</label>
                <input type="number" value={verifyAmplitude} onChange={e => setVerifyAmplitude(Number(e.target.value))} min={0} max={1} step={0.0001} style={inputStyle} />
              </div>
              <div>
                <label style={labelStyle}>Qubits</label>
                <input type="number" value={verifyQubits} onChange={e => setVerifyQubits(Number(e.target.value))} min={1} max={1023} style={inputStyle} />
              </div>
            </div>
            <button
              onClick={handleVerify}
              disabled={verifying}
              style={verifying
                ? { ...btnDisabledStyle, border: '1px solid var(--violet)', color: 'var(--violet)' }
                : { ...btnStyle, border: '1px solid var(--violet)', color: 'var(--violet)' }
              }
            >
              <CheckCircle size={14} />
              {verifying ? 'Verifying across nodes…' : 'Run Cross-Node Verify'}
            </button>
          </div>

          {verifyResult && (
            <div style={panelStyle}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', margin: 0 }}>VERIFICATION RESULT</p>
              {'error' in verifyResult ? (
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)' }}>{verifyResult.error}</p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <div style={{
                    display: 'flex', alignItems: 'center', gap: '0.5rem',
                    background: 'var(--bg-elevated)',
                    border: `1px solid ${verifyResult.verified ? 'var(--mint)' : 'var(--red)'}`,
                    padding: '0.65rem 1rem',
                  }}>
                    {verifyResult.verified
                      ? <CheckCircle size={14} style={{ color: 'var(--mint)' }} />
                      : <AlertCircle size={14} style={{ color: 'var(--red)' }} />}
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: verifyResult.verified ? 'var(--mint)' : 'var(--red)' }}>
                      {verifyResult.verified ? 'VERIFIED' : 'NOT VERIFIED'}
                    </span>
                    {verifyResult.certainty != null && (
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', marginLeft: 'auto' }}>
                        certainty: {(verifyResult.certainty * 100).toFixed(2)}%
                      </span>
                    )}
                  </div>

                  {verifyResult.merkle_root && (
                    <div style={{ background: 'var(--bg-elevated)', padding: '0.6rem 0.75rem' }}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>Merkle Root: </span>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, wordBreak: 'break-all' }}>{verifyResult.merkle_root}</span>
                    </div>
                  )}

                  {verifyResult.nodes_agreed != null && (
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                      {([
                        ['Agreed', String(verifyResult.nodes_agreed), 'var(--mint)'],
                        ['Disagreed', String(verifyResult.nodes_disagreed ?? 0), 'var(--red)'],
                        ['Total', String(verifyResult.total_nodes ?? nodes.length), 'var(--text-primary)'],
                      ] as [string, string, string][]).map(([k, v, color]) => (
                        <div key={k} style={{ background: 'var(--bg-elevated)', padding: '0.6rem', textAlign: 'center' }}>
                          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', margin: '0 0 0.2rem' }}>{k}</p>
                          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color, margin: 0 }}>{v}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.35rem' }}>Mathematical Foundation</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', margin: '0 0 0.2rem' }}>P = cos²(2εθ) — same formula across all nodes guarantees consensus.</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', margin: 0 }}>Merkle root seals the verification: tamper → root mismatch → immediate detection.</p>
          </div>
        </div>
      )}
    </div>
  )
}
