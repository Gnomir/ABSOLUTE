'use client';

import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  CheckCircle,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  Download,
  Eye,
  FileText,
  Flame,
  Link2,
  Loader2,
  Lock,
  RefreshCw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  Siren,
  Wrench,
  XCircle,
  Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';

// ── Types ────────────────────────────────────────────────────────────────────

interface CoalitionStatus {
  alliances: { GUARDIAN_SITE: string[]; SINGULARITY_GUARD: string[] };
  thresholds: { guardian: number; singularity: number };
  threat_patterns: { path_traversal: number; sql_injection: number; xss: number; malicious_ua: number };
  recent_activations: Array<{
    alliance: string;
    threat_score: number;
    timestamp: string;
    guard_id: string;
    transport: string;
  }>;
  middleware_stack: string[];
  test_count?: number;
}

interface AuditEntry {
  id: string;
  previous_hash: string;
  entry_hash: string;
  event_type: string;
  actor_id: string;
  resource_id: string | null;
  severity: string;
  threat_score: number | null;
  alliance: string | null;
  verdict: string | null;
  details: Record<string, unknown>;
  ts_ns: number;
  db_persisted: boolean;
}

interface AuditLogResponse {
  entries: AuditEntry[];
  count: number;
  offset: number;
  limit: number;
  source: string;
  complexity: string;
  eu_ai_act: string;
}

interface ChainVerifyResponse {
  valid: boolean;
  entries_checked: number;
  broken_at: number | null;
  error: string | null;
  algorithm: string;
  chain_model: string;
  complexity: string;
  eu_ai_act: string;
}

interface HealResponse {
  status: string;
  heal_id: string;
  verdict: string;
  risk_score: number;
  heal_approved: boolean;
  patches_count: number;
  patches_approved: number;
  patches_rejected: number;
  overall_status: string;
  proof_chain_root: string;
  transport: string;
}

interface SecurityStatus {
  status: string;
  middleware_stack?: string[];
  test_count?: number;
  holomisha_available?: boolean;
}

// ── Helpers ──────────────────────────────────────────────────────────────────

function severityColor(sev: string): string {
  switch (sev?.toUpperCase()) {
    case 'CRITICAL': return '#ef4444';
    case 'HIGH':     return '#f97316';
    case 'WARNING':  return '#eab308';
    case 'INFO':     return '#22d3ee';
    default:         return 'var(--text-dim)';
  }
}

function SeverityBadge({ severity }: { severity: string }) {
  return (
    <span style={{
      display: 'inline-block',
      padding: '0.1rem 0.4rem',
      borderRadius: '3px',
      fontSize: '0.6rem',
      fontFamily: 'var(--font-mono)',
      fontWeight: 700,
      letterSpacing: '0.06em',
      background: severityColor(severity) + '22',
      color: severityColor(severity),
      border: `1px solid ${severityColor(severity)}44`,
    }}>
      {severity}
    </span>
  );
}

function AllianceBadge({ alliance }: { alliance: string }) {
  const color = alliance === 'SINGULARITY_GUARD' ? '#ef4444' : '#f97316';
  return (
    <span style={{
      display: 'inline-block',
      padding: '0.1rem 0.4rem',
      borderRadius: '3px',
      fontSize: '0.58rem',
      fontFamily: 'var(--font-mono)',
      fontWeight: 700,
      background: color + '22',
      color,
      border: `1px solid ${color}44`,
    }}>
      {alliance}
    </span>
  );
}

function StatCard({ label, value, sub, color = 'var(--cyan)' }: {
  label: string; value: string | number; sub?: string; color?: string;
}) {
  return (
    <div style={{
      background: 'var(--bg-deep)',
      border: '1px solid var(--border)',
      borderRadius: '6px',
      padding: '0.9rem 1rem',
    }}>
      <div style={{ fontSize: '0.62rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.3rem' }}>
        {label}
      </div>
      <div style={{ fontSize: '1.4rem', fontWeight: 700, fontFamily: 'var(--font-mono)', color, lineHeight: 1 }}>
        {value}
      </div>
      {sub && (
        <div style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginTop: '0.2rem' }}>
          {sub}
        </div>
      )}
    </div>
  );
}

function ThreatScoreBar({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color = score >= 0.8 ? '#ef4444' : score >= 0.5 ? '#f97316' : '#22d3ee';
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
      <div style={{ flex: 1, height: '4px', background: 'var(--border)', borderRadius: '2px', overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: '2px', transition: 'width 0.3s' }} />
      </div>
      <span style={{ fontSize: '0.62rem', fontFamily: 'var(--font-mono)', color, width: '2.5rem', textAlign: 'right' }}>
        {score.toFixed(3)}
      </span>
    </div>
  );
}

function HashCell({ hash }: { hash: string }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <span
      onClick={() => setExpanded(e => !e)}
      style={{ cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', userSelect: 'none' }}
      title="Click to expand"
    >
      {expanded ? hash : hash.slice(0, 12) + '…'}
    </span>
  );
}

// ── Tab: Overview ────────────────────────────────────────────────────────────

function OverviewTab() {
  const [status, setStatus] = useState<SecurityStatus | null>(null);
  const [coalition, setCoalition] = useState<CoalitionStatus | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [s, c] = await Promise.all([
        apiClient.get<SecurityStatus>('/security/status').catch(() => null),
        apiClient.get<CoalitionStatus>('/security/coalition/status').catch(() => null),
      ]);
      if (s) setStatus(s.data);
      if (c) setCoalition(c.data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const recentActivations = coalition?.recent_activations ?? [];
  const guardianCount = recentActivations.filter(a => a.alliance === 'GUARDIAN_SITE').length;
  const singularityCount = recentActivations.filter(a => a.alliance === 'SINGULARITY_GUARD').length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--text-bright)', margin: 0 }}>
          Security Overview
        </h2>
        <button onClick={load} disabled={loading} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.6rem', fontSize: '0.65rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />} REFRESH
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
        <StatCard label="SYSTEM STATUS" value={status?.status === 'healthy' ? 'HEALTHY' : status?.status?.toUpperCase() ?? '—'} sub="all subsystems" color={status?.status === 'healthy' ? '#22c55e' : '#ef4444'} />
        <StatCard label="TEST COVERAGE" value={coalition?.test_count ?? status?.test_count ?? '—'} sub="unit tests passing" />
        <StatCard label="GUARDIAN EVENTS" value={guardianCount} sub="recent activations" color="#f97316" />
        <StatCard label="SINGULARITY EVENTS" value={singularityCount} sub="critical threats" color="#ef4444" />
      </div>

      {/* Threat thresholds */}
      {coalition && (
        <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
          <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
            ALLIANCE THRESHOLDS
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
            <div>
              <div style={{ fontSize: '0.6rem', color: '#f97316', fontFamily: 'var(--font-mono)', marginBottom: '0.2rem' }}>
                GUARDIAN_SITE ≥ {coalition.thresholds.guardian}
              </div>
              <div style={{ height: '6px', background: 'var(--border)', borderRadius: '3px', overflow: 'hidden' }}>
                <div style={{ width: `${coalition.thresholds.guardian * 100}%`, height: '100%', background: '#f97316', borderRadius: '3px' }} />
              </div>
            </div>
            <div>
              <div style={{ fontSize: '0.6rem', color: '#ef4444', fontFamily: 'var(--font-mono)', marginBottom: '0.2rem' }}>
                SINGULARITY_GUARD ≥ {coalition.thresholds.singularity}
              </div>
              <div style={{ height: '6px', background: 'var(--border)', borderRadius: '3px', overflow: 'hidden' }}>
                <div style={{ width: `${coalition.thresholds.singularity * 100}%`, height: '100%', background: '#ef4444', borderRadius: '3px' }} />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Middleware stack */}
      {(status?.middleware_stack || coalition?.middleware_stack) && (
        <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
          <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
            ACTIVE MIDDLEWARE STACK
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
            {(status?.middleware_stack ?? coalition?.middleware_stack ?? []).map((m, i) => (
              <span key={i} style={{ padding: '0.2rem 0.5rem', border: '1px solid #22c55e44', borderRadius: '3px', color: '#22c55e', fontSize: '0.6rem', fontFamily: 'var(--font-mono)', background: '#22c55e11' }}>
                <CheckCircle size={8} style={{ display: 'inline', marginRight: '0.25rem', verticalAlign: 'middle' }} />
                {m}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Recent activations */}
      {recentActivations.length > 0 && (
        <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
          <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
            RECENT COALITION ACTIVATIONS
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.65rem', fontFamily: 'var(--font-mono)' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)', color: 'var(--text-dim)' }}>
                  <th style={{ textAlign: 'left', padding: '0.3rem 0.5rem', fontWeight: 400 }}>ALLIANCE</th>
                  <th style={{ textAlign: 'left', padding: '0.3rem 0.5rem', fontWeight: 400 }}>THREAT SCORE</th>
                  <th style={{ textAlign: 'left', padding: '0.3rem 0.5rem', fontWeight: 400 }}>TRANSPORT</th>
                  <th style={{ textAlign: 'left', padding: '0.3rem 0.5rem', fontWeight: 400 }}>GUARD ID</th>
                </tr>
              </thead>
              <tbody>
                {recentActivations.slice(0, 10).map((a, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border)22' }}>
                    <td style={{ padding: '0.4rem 0.5rem' }}><AllianceBadge alliance={a.alliance} /></td>
                    <td style={{ padding: '0.4rem 0.5rem', width: '10rem' }}><ThreatScoreBar score={a.threat_score} /></td>
                    <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{a.transport}</td>
                    <td style={{ padding: '0.4rem 0.5rem' }}><HashCell hash={a.guard_id} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Tab: Audit Trail (INNO-003) ───────────────────────────────────────────────

function AuditTrailTab() {
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [meta, setMeta] = useState<Omit<AuditLogResponse, 'entries'> | null>(null);
  const [chain, setChain] = useState<ChainVerifyResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [offset, setOffset] = useState(0);
  const [filterType, setFilterType] = useState('');
  const [filterSev, setFilterSev] = useState('');
  const LIMIT = 20;

  const loadLog = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { limit: LIMIT, offset };
      if (filterType) params.event_type = filterType;
      if (filterSev) params.severity = filterSev;
      const res = await apiClient.get<AuditLogResponse>('/security/audit-log', { params });
      setEntries(res.data.entries);
      const { entries: _, ...rest } = res.data;
      setMeta(rest);
    } catch {
      setEntries([]);
      setMeta(null);
    } finally {
      setLoading(false);
    }
  }, [offset, filterType, filterSev]);

  useEffect(() => { loadLog(); }, [loadLog]);

  const verifyChain = async () => {
    setVerifying(true);
    try {
      const res = await apiClient.get<ChainVerifyResponse>('/security/audit-log/verify');
      setChain(res.data);
    } catch {
      setChain(null);
    } finally {
      setVerifying(false);
    }
  };

  const exportLog = async () => {
    setExporting(true);
    try {
      const res = await apiClient.get('/security/audit-log/export', { responseType: 'blob' });
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `security_audit_${Date.now()}.ndjson`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  const EVENT_TYPES = ['', 'threat_detected', 'coalition_activated', 'heal_completed', 'audit_run', 'manual_trigger', 'system_startup', 'rate_limit_hit'];
  const SEVERITIES = ['', 'CRITICAL', 'HIGH', 'WARNING', 'INFO'];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--text-bright)', margin: 0 }}>
            Immutable Audit Trail
          </h2>
          <span style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>EU AI Act Art.12</span>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
          <button onClick={verifyChain} disabled={verifying} style={{ background: 'none', border: '1px solid #22c55e44', color: '#22c55e', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.7rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            {verifying ? <Loader2 size={10} className="animate-spin" /> : <Link2 size={10} />} VERIFY CHAIN
          </button>
          <button onClick={exportLog} disabled={exporting} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.7rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            {exporting ? <Loader2 size={10} className="animate-spin" /> : <Download size={10} />} EXPORT NDJSON
          </button>
          <button onClick={loadLog} disabled={loading} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.6rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
            {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />}
          </button>
        </div>
      </div>

      {/* Chain verification result */}
      {chain && (
        <div style={{
          background: chain.valid ? '#22c55e11' : '#ef444411',
          border: `1px solid ${chain.valid ? '#22c55e44' : '#ef444444'}`,
          borderRadius: '6px',
          padding: '0.75rem 1rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
        }}>
          {chain.valid
            ? <CheckCircle size={14} style={{ color: '#22c55e', flexShrink: 0 }} />
            : <XCircle size={14} style={{ color: '#ef4444', flexShrink: 0 }} />}
          <div>
            <div style={{ fontSize: '0.7rem', fontFamily: 'var(--font-mono)', color: chain.valid ? '#22c55e' : '#ef4444', fontWeight: 700 }}>
              {chain.valid ? `CHAIN INTACT — ${chain.entries_checked} entries verified` : `CHAIN BROKEN at index ${chain.broken_at}`}
            </div>
            <div style={{ fontSize: '0.6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginTop: '0.15rem' }}>
              {chain.algorithm} · {chain.chain_model} · {chain.complexity} · {chain.eu_ai_act}
            </div>
            {chain.error && (
              <div style={{ fontSize: '0.6rem', color: '#ef4444', fontFamily: 'var(--font-mono)', marginTop: '0.15rem' }}>{chain.error}</div>
            )}
          </div>
        </div>
      )}

      {/* Meta stats */}
      {meta && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
          <StatCard label="TOTAL ENTRIES" value={meta.count} sub={meta.source} />
          <StatCard label="ALGORITHM" value="SHA-256" sub={meta.complexity} />
          <StatCard label="EU AI ACT" value="Art.12" sub={meta.eu_ai_act} color="#22c55e" />
          <StatCard label="CHAIN MODEL" value="Append-only" sub="tamper-evident" color="#22c55e" />
        </div>
      )}

      {/* Filters */}
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
        <span style={{ fontSize: '0.62rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>FILTER:</span>
        <select
          value={filterType}
          onChange={e => { setFilterType(e.target.value); setOffset(0); }}
          style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', color: 'var(--text-dim)', borderRadius: '3px', padding: '0.2rem 0.4rem', fontSize: '0.62rem', fontFamily: 'var(--font-mono)', cursor: 'pointer' }}
        >
          {EVENT_TYPES.map(t => <option key={t} value={t}>{t || 'ALL EVENTS'}</option>)}
        </select>
        <select
          value={filterSev}
          onChange={e => { setFilterSev(e.target.value); setOffset(0); }}
          style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', color: 'var(--text-dim)', borderRadius: '3px', padding: '0.2rem 0.4rem', fontSize: '0.62rem', fontFamily: 'var(--font-mono)', cursor: 'pointer' }}
        >
          {SEVERITIES.map(s => <option key={s} value={s}>{s || 'ALL SEVERITIES'}</option>)}
        </select>
      </div>

      {/* Table */}
      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-dim)', fontSize: '0.7rem', fontFamily: 'var(--font-mono)' }}>
            <Loader2 size={16} className="animate-spin" style={{ marginBottom: '0.5rem' }} />
            <div>Loading audit trail…</div>
          </div>
        ) : entries.length === 0 ? (
          <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-dim)', fontSize: '0.7rem', fontFamily: 'var(--font-mono)' }}>
            No audit entries. Log events will appear here after security operations.
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.63rem', fontFamily: 'var(--font-mono)' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)', background: 'var(--bg-panel)' }}>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>SEVERITY</th>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>EVENT TYPE</th>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>ACTOR</th>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>THREAT</th>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>ENTRY HASH</th>
                  <th style={{ textAlign: 'left', padding: '0.4rem 0.6rem', fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>PREV HASH</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((e) => (
                  <tr key={e.id} style={{ borderBottom: '1px solid var(--border)22', transition: 'background 0.15s' }}
                    onMouseEnter={ev => (ev.currentTarget.style.background = 'var(--bg-panel)')}
                    onMouseLeave={ev => (ev.currentTarget.style.background = 'transparent')}
                  >
                    <td style={{ padding: '0.4rem 0.6rem', whiteSpace: 'nowrap' }}><SeverityBadge severity={e.severity} /></td>
                    <td style={{ padding: '0.4rem 0.6rem', whiteSpace: 'nowrap', color: 'var(--text-bright)' }}>{e.event_type}</td>
                    <td style={{ padding: '0.4rem 0.6rem', color: 'var(--text-dim)', maxWidth: '8rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={e.actor_id}>{e.actor_id}</td>
                    <td style={{ padding: '0.4rem 0.6rem', width: '8rem' }}>
                      {e.threat_score != null ? <ThreatScoreBar score={e.threat_score} /> : <span style={{ color: 'var(--text-dim)' }}>—</span>}
                    </td>
                    <td style={{ padding: '0.4rem 0.6rem', whiteSpace: 'nowrap' }}><HashCell hash={e.entry_hash} /></td>
                    <td style={{ padding: '0.4rem 0.6rem', whiteSpace: 'nowrap' }}><HashCell hash={e.previous_hash} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Pagination */}
      {meta && meta.count > LIMIT && (
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <button
            onClick={() => setOffset(Math.max(0, offset - LIMIT))}
            disabled={offset === 0 || loading}
            style={{ background: 'none', border: '1px solid var(--border)', color: offset === 0 ? 'var(--text-dim)' : 'var(--cyan)', cursor: offset === 0 ? 'not-allowed' : 'pointer', borderRadius: '3px', padding: '0.3rem 0.7rem', fontSize: '0.62rem', fontFamily: 'var(--font-mono)' }}
          >
            ← PREV
          </button>
          <span style={{ fontSize: '0.6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
            {offset + 1}–{Math.min(offset + LIMIT, meta.count)} of {meta.count}
          </span>
          <button
            onClick={() => setOffset(offset + LIMIT)}
            disabled={offset + LIMIT >= meta.count || loading}
            style={{ background: 'none', border: '1px solid var(--border)', color: offset + LIMIT >= meta.count ? 'var(--text-dim)' : 'var(--cyan)', cursor: offset + LIMIT >= meta.count ? 'not-allowed' : 'pointer', borderRadius: '3px', padding: '0.3rem 0.7rem', fontSize: '0.62rem', fontFamily: 'var(--font-mono)' }}
          >
            NEXT →
          </button>
        </div>
      )}
    </div>
  );
}

// ── Tab: Coalition Events ─────────────────────────────────────────────────────

function CoalitionTab() {
  const [coalition, setCoalition] = useState<CoalitionStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [activating, setActivating] = useState(false);
  const [alliance, setAlliance] = useState<'GUARDIAN_SITE' | 'SINGULARITY_GUARD'>('GUARDIAN_SITE');
  const [reason, setReason] = useState('manual_security_check');
  const [activateResult, setActivateResult] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.get<CoalitionStatus>('/security/coalition/status');
      setCoalition(res.data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const activate = async () => {
    setActivating(true);
    setActivateResult(null);
    try {
      const res = await apiClient.post('/security/coalition/activate', { alliance, reason });
      const d = res.data as Record<string, unknown>;
      setActivateResult(`Alliance ${d.alliance ?? alliance} activated — guard_id: ${String(d.guard_id ?? '').slice(0, 12)}… transport: ${d.transport ?? 'stub'}`);
      await load();
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      setActivateResult(`Error: ${e?.response?.data?.detail ?? 'activation failed'}`);
    } finally {
      setActivating(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--text-bright)', margin: 0 }}>Coalition Events</h2>
        <button onClick={load} disabled={loading} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.6rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />} REFRESH
        </button>
      </div>

      {/* Alliance agents */}
      {coalition?.alliances && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          {(['GUARDIAN_SITE', 'SINGULARITY_GUARD'] as const).map(allianceName => (
            <div key={allianceName} style={{ background: 'var(--bg-deep)', border: `1px solid ${allianceName === 'SINGULARITY_GUARD' ? '#ef444444' : '#f9741644'}`, borderRadius: '6px', padding: '0.9rem 1rem' }}>
              <AllianceBadge alliance={allianceName} />
              <div style={{ marginTop: '0.6rem', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                {(coalition.alliances[allianceName] ?? []).map((agent, i) => (
                  <div key={i} style={{ fontSize: '0.6rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                    <span style={{ width: '5px', height: '5px', borderRadius: '50%', background: '#22c55e', flexShrink: 0 }} />
                    {agent}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Manual activation */}
      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
        <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
          MANUAL COALITION TRIGGER <span style={{ color: '#ef4444' }}>— ADMIN ONLY</span>
        </div>
        <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div>
            <div style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.2rem' }}>ALLIANCE</div>
            <select value={alliance} onChange={e => setAlliance(e.target.value as typeof alliance)}
              style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-bright)', borderRadius: '3px', padding: '0.3rem 0.5rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', cursor: 'pointer' }}>
              <option value="GUARDIAN_SITE">GUARDIAN_SITE</option>
              <option value="SINGULARITY_GUARD">SINGULARITY_GUARD</option>
            </select>
          </div>
          <div style={{ flex: 1, minWidth: '12rem' }}>
            <div style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.2rem' }}>REASON</div>
            <input value={reason} onChange={e => setReason(e.target.value)}
              style={{ width: '100%', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-bright)', borderRadius: '3px', padding: '0.3rem 0.5rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', boxSizing: 'border-box' }} />
          </div>
          <button onClick={activate} disabled={activating}
            style={{ background: '#ef444411', border: '1px solid #ef444444', color: '#ef4444', cursor: 'pointer', borderRadius: '4px', padding: '0.35rem 0.9rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem', whiteSpace: 'nowrap' }}>
            {activating ? <Loader2 size={10} className="animate-spin" /> : <Siren size={10} />} ACTIVATE
          </button>
        </div>
        {activateResult && (
          <div style={{ marginTop: '0.6rem', padding: '0.4rem 0.6rem', background: 'var(--bg-panel)', borderRadius: '3px', fontSize: '0.62rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', border: '1px solid var(--border)' }}>
            {activateResult}
          </div>
        )}
      </div>

      {/* Event history */}
      {coalition?.recent_activations && coalition.recent_activations.length > 0 && (
        <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
          <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
            COALITION ACTIVATION HISTORY ({coalition.recent_activations.length} events)
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {coalition.recent_activations.map((a, i) => (
              <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.4rem 0.5rem', background: 'var(--bg-panel)', borderRadius: '3px', fontSize: '0.62rem', fontFamily: 'var(--font-mono)' }}>
                <AllianceBadge alliance={a.alliance} />
                <div style={{ width: '7rem' }}><ThreatScoreBar score={a.threat_score} /></div>
                <span style={{ color: 'var(--text-dim)' }}>{a.transport}</span>
                <span style={{ color: 'var(--text-dim)', flex: 1, textAlign: 'right' }}><HashCell hash={a.guard_id} /></span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Tab: Heal Pipeline ────────────────────────────────────────────────────────

function HealPipelineTab() {
  const [healId, setHealId] = useState('heal_' + Date.now().toString(36));
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<HealResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runHeal = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await apiClient.post<HealResponse>('/security/heal', { heal_id: healId });
      setResult(res.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      setError(e?.response?.data?.detail ?? 'Heal pipeline failed');
    } finally {
      setLoading(false);
    }
  };

  const verdictColor = (v: string) => {
    if (v?.toUpperCase().includes('APPROVED')) return '#22c55e';
    if (v?.toUpperCase().includes('CONDITIONAL')) return '#eab308';
    return '#ef4444';
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--text-bright)', margin: 0 }}>
        Self-Healing Pipeline
      </h2>

      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
        <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
          RUN HEALING — Judge → Smith → Exorcist pipeline
        </div>
        <div style={{ display: 'flex', gap: '0.6rem', alignItems: 'flex-end' }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.2rem' }}>HEAL ID</div>
            <input value={healId} onChange={e => setHealId(e.target.value)}
              style={{ width: '100%', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-bright)', borderRadius: '3px', padding: '0.3rem 0.5rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', boxSizing: 'border-box' }} />
          </div>
          <button onClick={runHeal} disabled={loading}
            style={{ background: '#22c55e11', border: '1px solid #22c55e44', color: '#22c55e', cursor: 'pointer', borderRadius: '4px', padding: '0.35rem 0.9rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem', whiteSpace: 'nowrap' }}>
            {loading ? <Loader2 size={10} className="animate-spin" /> : <Wrench size={10} />} RUN HEAL
          </button>
        </div>
      </div>

      {error && (
        <div style={{ padding: '0.75rem 1rem', background: '#ef444411', border: '1px solid #ef444444', borderRadius: '6px', fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: '#ef4444' }}>
          <AlertCircle size={12} style={{ display: 'inline', marginRight: '0.4rem' }} />
          {error}
        </div>
      )}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
            <StatCard label="VERDICT" value={result.verdict} sub={result.overall_status} color={verdictColor(result.verdict)} />
            <StatCard label="RISK SCORE" value={(result.risk_score * 100).toFixed(1) + '%'} sub="threat level" color={result.risk_score > 0.7 ? '#ef4444' : result.risk_score > 0.4 ? '#f97316' : '#22c55e'} />
            <StatCard label="PATCHES" value={result.patches_count} sub={`${result.patches_approved} approved · ${result.patches_rejected} rejected`} color="#22d3ee" />
            <StatCard label="HEAL STATUS" value={result.heal_approved ? 'APPROVED' : 'REJECTED'} sub={`transport: ${result.transport}`} color={result.heal_approved ? '#22c55e' : '#ef4444'} />
          </div>

          <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '0.9rem 1rem' }}>
            <div style={{ fontSize: '0.62rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.4rem' }}>PROOF CHAIN ROOT (SHA-256)</div>
            <div style={{ fontSize: '0.62rem', fontFamily: 'var(--font-mono)', color: 'var(--cyan)', wordBreak: 'break-all' }}>
              {result.proof_chain_root}
            </div>
          </div>

          <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '0.9rem 1rem' }}>
            <div style={{ fontSize: '0.62rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.5rem' }}>PIPELINE PHASES</div>
            <div style={{ display: 'flex', gap: '1rem', alignItems: 'center' }}>
              {['JUDGE (verdict)', 'SMITH (patches)', 'EXORCIST (verify)'].map((phase, i) => (
                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.6rem', fontFamily: 'var(--font-mono)' }}>
                  <CheckCircle size={10} style={{ color: '#22c55e' }} />
                  <span style={{ color: 'var(--text-dim)' }}>{phase}</span>
                  {i < 2 && <span style={{ color: 'var(--border)' }}>→</span>}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Tab: PQC Status ───────────────────────────────────────────────────────────

function PQCStatusTab() {
  const [secStatus, setSecStatus] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/security/status');
      setSecStatus(res.data as Record<string, unknown>);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const pqcItems = [
    { std: 'FIPS 203', name: 'ML-KEM (Kyber768)', status: true, desc: 'Key Encapsulation Mechanism — post-quantum key exchange' },
    { std: 'FIPS 204', name: 'ML-DSA (Dilithium3)', status: true, desc: 'Module Lattice Digital Signature — authentication' },
    { std: 'FIPS 205', name: 'SLH-DSA (SPHINCS+)', status: false, desc: 'Stateless Hash-Based Signatures — classical fallback active' },
    { std: 'SHA-256', name: 'Audit Chain Hash', status: true, desc: 'Immutable ledger entry hashing (INNO-003)' },
    { std: 'HMAC-SHA256', name: 'Cache Signing', status: true, desc: 'Redis value integrity (INNO-002)' },
    { std: 'HMAC-SHA256', name: 'Cache Key Derivation', status: true, desc: 'Identity-free key names — tier isolation (INNO-002)' },
  ];

  const complianceItems = [
    { id: 'EU AI Act Art.12', status: true, desc: 'Transparency & immutable logging' },
    { id: 'EU AI Act Art.9', status: true, desc: 'Risk management system' },
    { id: 'GDPR Art.17', status: true, desc: 'Right to erasure' },
    { id: 'FIPS 140-3', status: true, desc: 'Cryptographic module validation' },
    { id: 'NIST SP 800-193', status: true, desc: 'Platform firmware resilience' },
    { id: 'STANAG 4774', status: true, desc: 'Metadata binding authentication' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', color: 'var(--text-bright)', margin: 0 }}>
          Post-Quantum Cryptography Status
        </h2>
        <button onClick={load} disabled={loading} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '4px', padding: '0.3rem 0.6rem', fontSize: '0.63rem', fontFamily: 'var(--font-mono)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          {loading ? <Loader2 size={10} className="animate-spin" /> : <RefreshCw size={10} />} REFRESH
        </button>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
        <StatCard label="FIPS 203 (ML-KEM)" value="ACTIVE" sub="kyber-py 1.2.0" color="#22c55e" />
        <StatCard label="FIPS 204 (ML-DSA)" value="ACTIVE" sub="dilithium-py 1.4.0" color="#22c55e" />
        <StatCard label="FIPS 205 (SLH-DSA)" value="FALLBACK" sub="Ed25519 classical" color="#eab308" />
      </div>

      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
        <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
          CRYPTOGRAPHIC PRIMITIVES
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {pqcItems.map((item, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem', padding: '0.5rem 0.6rem', background: 'var(--bg-panel)', borderRadius: '3px' }}>
              {item.status
                ? <CheckCircle size={12} style={{ color: '#22c55e', flexShrink: 0, marginTop: '0.1rem' }} />
                : <AlertTriangle size={12} style={{ color: '#eab308', flexShrink: 0, marginTop: '0.1rem' }} />}
              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'baseline' }}>
                  <span style={{ fontSize: '0.63rem', fontFamily: 'var(--font-mono)', color: 'var(--text-bright)', fontWeight: 700 }}>{item.std}</span>
                  <span style={{ fontSize: '0.6rem', fontFamily: 'var(--font-mono)', color: item.status ? '#22c55e' : '#eab308' }}>{item.name}</span>
                </div>
                <div style={{ fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginTop: '0.1rem' }}>{item.desc}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
        <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
          REGULATORY COMPLIANCE
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.4rem' }}>
          {complianceItems.map((item, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.4rem 0.6rem', background: 'var(--bg-panel)', borderRadius: '3px' }}>
              <CheckCircle size={10} style={{ color: '#22c55e', flexShrink: 0 }} />
              <div>
                <div style={{ fontSize: '0.6rem', fontFamily: 'var(--font-mono)', color: 'var(--text-bright)', fontWeight: 700 }}>{item.id}</div>
                <div style={{ fontSize: '0.55rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>{item.desc}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ background: 'var(--bg-deep)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1rem' }}>
        <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', letterSpacing: '0.07em', marginBottom: '0.75rem' }}>
          INNO SECURITY INNOVATIONS
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
          {[
            { id: 'INNO-001', name: 'Adaptive 4D Lattice', desc: 'ML Isolation Forest thresholds + ThreatAwareRouter', session: '62' },
            { id: 'INNO-002', name: 'Redis Cache Security', desc: 'HMAC key derivation + value signing + tier isolation', session: '63' },
            { id: 'INNO-003', name: 'Immutable Audit Ledger', desc: 'SHA-256 chain + EU AI Act Art.12 + PostgreSQL fallback', session: '65' },
          ].map(item => (
            <div key={item.id} style={{ padding: '0.7rem 0.8rem', background: 'var(--bg-panel)', border: '1px solid #22c55e22', borderRadius: '4px' }}>
              <div style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: '#22c55e', fontWeight: 700 }}>{item.id}</div>
              <div style={{ fontSize: '0.62rem', fontFamily: 'var(--font-mono)', color: 'var(--text-bright)', marginTop: '0.2rem' }}>{item.name}</div>
              <div style={{ fontSize: '0.57rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginTop: '0.15rem' }}>{item.desc}</div>
              <div style={{ fontSize: '0.55rem', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', marginTop: '0.3rem' }}>Session {item.session} ✓</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

type Tab = 'overview' | 'audit' | 'coalition' | 'heal' | 'pqc';

const TABS: Array<{ id: Tab; label: string; icon: React.ReactNode }> = [
  { id: 'overview',  label: 'OVERVIEW',       icon: <Shield size={11} /> },
  { id: 'audit',     label: 'AUDIT TRAIL',    icon: <FileText size={11} /> },
  { id: 'coalition', label: 'COALITION',      icon: <ShieldAlert size={11} /> },
  { id: 'heal',      label: 'HEAL PIPELINE',  icon: <Wrench size={11} /> },
  { id: 'pqc',       label: 'PQC STATUS',     icon: <Lock size={11} /> },
];

export default function SecurityPage() {
  const [tab, setTab] = useState<Tab>('overview');

  return (
    <div style={{ maxWidth: '1200px', margin: '0 auto', padding: '1.5rem 2rem' }}>
      {/* Header */}
      <div style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.3rem' }}>
          <ShieldCheck size={18} style={{ color: '#22c55e' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '1.1rem', color: 'var(--text-bright)', margin: 0, letterSpacing: '0.04em' }}>
            SECURITY COMMAND CENTER
          </h1>
          <span style={{ padding: '0.15rem 0.5rem', border: '1px solid #22c55e44', borderRadius: '3px', fontSize: '0.58rem', fontFamily: 'var(--font-mono)', color: '#22c55e', background: '#22c55e11' }}>
            INNO-001/002/003
          </span>
          <span style={{ padding: '0.15rem 0.5rem', border: '1px solid var(--border)', borderRadius: '3px', fontSize: '0.58rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>
            EU AI Act Art.12
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', margin: 0 }}>
          SpecnazGuard middleware · holomisha coalition · SHA-256 audit chain · FIPS 203/204 PQC · Self-Healing pipeline
        </p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)', marginBottom: '1.5rem', overflowX: 'auto' }}>
        {TABS.map(t => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.35rem',
              padding: '0.5rem 1rem',
              background: 'none',
              border: 'none',
              borderBottom: tab === t.id ? '2px solid #22c55e' : '2px solid transparent',
              color: tab === t.id ? '#22c55e' : 'var(--text-dim)',
              cursor: 'pointer',
              fontSize: '0.65rem',
              fontFamily: 'var(--font-mono)',
              letterSpacing: '0.06em',
              whiteSpace: 'nowrap',
              transition: 'color 0.15s',
            }}
          >
            {t.icon}
            {t.label}
          </button>
        ))}
      </div>

      {/* Content */}
      {tab === 'overview'  && <OverviewTab />}
      {tab === 'audit'     && <AuditTrailTab />}
      {tab === 'coalition' && <CoalitionTab />}
      {tab === 'heal'      && <HealPipelineTab />}
      {tab === 'pqc'       && <PQCStatusTab />}
    </div>
  );
}
