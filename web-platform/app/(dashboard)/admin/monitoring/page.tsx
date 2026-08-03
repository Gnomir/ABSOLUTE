'use client';

import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle,
  Clock,
  Cpu,
  Database,
  RefreshCw,
  Server,
  ShieldCheck,
  Wifi,
  XCircle,
  Zap,
} from 'lucide-react';
import { SparkLine, GaugeArc } from '@/components/module/MiniChart';

// ─── Types ────────────────────────────────────────────────────────────────────

interface EndpointMetric {
  total_requests: number;
  total_errors: number;
  error_rate: number;
  avg_response_time_ms: number;
  p95_response_time_ms: number;
}

interface HealthData {
  status: string;
  engine: string;
  kernel: string;
  websocket_connections: number;
  redis?: {
    status: string;
    mode: string;
    fallback_enabled: boolean;
    connected_clients?: number;
    used_memory?: string;
    total_keys?: number;
  };
  kernel_stats?: { total_computations: number };
}

interface SynergyStatus {
  status: string;
  absolute_engine: string;
  holomisha_available: boolean;
  pipeline: string;
}

interface ParsedProm {
  engineDist: { rust: number; wasm: number; python: number };
  licenseValidRate: number;
  redisHitRate: number;
  cbOpen: boolean;
}

interface PerfSummary {
  totalRequests: number;
  totalErrors: number;
  errorRate: number;
  avgMs: number;
  topEndpoints: Array<{ path: string; count: number; errRate: number; avgMs: number }>;
}

// ─── Prometheus Text Parser ───────────────────────────────────────────────────

function parsePrometheus(text: string): ParsedProm {
  const result: ParsedProm = {
    engineDist: { rust: 0, wasm: 0, python: 0 },
    licenseValidRate: 100,
    redisHitRate: 0,
    cbOpen: false,
  };

  let licenseValid = 0;
  let licenseTotal = 0;

  for (const line of text.split('\n')) {
    if (line.startsWith('#') || !line.trim()) continue;
    const spaceIdx = line.lastIndexOf(' ');
    if (spaceIdx < 0) continue;
    const metricPart = line.slice(0, spaceIdx).trim();
    const value = parseFloat(line.slice(spaceIdx + 1));
    if (isNaN(value)) continue;

    const braceIdx = metricPart.indexOf('{');
    const baseName = braceIdx >= 0 ? metricPart.slice(0, braceIdx) : metricPart;
    const labelsStr = braceIdx >= 0 ? metricPart.slice(braceIdx + 1, -1) : '';

    const labels: Record<string, string> = {};
    for (const kv of labelsStr.matchAll(/(\w+)="([^"]*)"/g)) {
      labels[kv[1]] = kv[2];
    }

    if (baseName === 'engine_computations_total' && labels.status === 'success') {
      if (labels.engine_type?.includes('rust')) result.engineDist.rust += value;
      else if (labels.engine_type?.includes('wasm')) result.engineDist.wasm += value;
      else if (labels.engine_type?.includes('python')) result.engineDist.python += value;
    }

    if (baseName === 'license_validations_total') {
      licenseTotal += value;
      if (labels.result === 'valid') licenseValid += value;
    }

    if (baseName === 'cache_hit_rate' && labels.cache_type === 'redis') {
      result.redisHitRate = Math.round(value * 100);
    }

    if (baseName === 'holomisha_circuit_breaker_state' && value === 1) {
      result.cbOpen = true;
    }
  }

  if (licenseTotal > 0) {
    result.licenseValidRate = Math.round((licenseValid / licenseTotal) * 100);
  }

  return result;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const REFRESH_MS = 30_000;
const MAX_HIST = 20;

// ─── Sub-components ───────────────────────────────────────────────────────────

function StatCard({ icon, label, value, sub, accent }: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub: string;
  accent: string;
}) {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${accent}`, padding: '0.75rem 0.875rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.4rem' }}>
        {icon}
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase' as const }}>{label}</span>
      </div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: accent, textShadow: `0 0 12px ${accent}40`, lineHeight: 1.1 }}>
        {value}
      </div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.25rem', letterSpacing: '0.04em' }}>{sub}</div>
    </div>
  );
}

function SparkCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.75rem 0.875rem' }}>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.5rem', textTransform: 'uppercase' as const }}>
        {title}
      </div>
      {children}
    </div>
  );
}

function EngineBar({ label, pct, color }: { label: string; pct: number; color: string }) {
  return (
    <div role="listitem" style={{ marginBottom: '0.5rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>{label.toUpperCase()}</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color }}>{pct}%</span>
      </div>
      <div style={{ width: '100%', height: '3px', background: 'var(--border)' }}
        role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={`${label}: ${pct}%`}
      >
        <div style={{ height: '100%', width: `${pct}%`, background: color, transition: 'width 0.5s' }} />
      </div>
    </div>
  );
}

function StatusBadge({ ok, label }: { ok: boolean; label?: string }) {
  const accent = ok ? 'var(--mint)' : 'var(--red)';
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: '0.25rem',
      padding: '0.1rem 0.4rem',
      border: `1px solid ${accent}`,
      background: ok ? 'rgba(0,255,133,0.06)' : 'rgba(239,68,68,0.06)',
      fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700,
      letterSpacing: '0.08em', color: accent,
    }}>
      {ok ? <CheckCircle size={9} /> : <XCircle size={9} />}
      {(label ?? (ok ? 'OK' : 'ERROR')).toUpperCase()}
    </span>
  );
}

function NoDataPlaceholder() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '56px' }}>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
        COLLECTING DATA…
      </span>
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function MonitoringPage() {
  const [health, setHealth] = useState<HealthData | null>(null);
  const [prom, setProm] = useState<ParsedProm | null>(null);
  const [perf, setPerf] = useState<PerfSummary | null>(null);
  const [synergy, setSynergy] = useState<SynergyStatus | null>(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [fetchError, setFetchError] = useState(false);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  const [requestHist, setRequestHist] = useState<number[]>([]);
  const [errorHist, setErrorHist] = useState<number[]>([]);
  const [responseHist, setResponseHist] = useState<number[]>([]);

  const fetchAll = useCallback(async () => {
    setRefreshing(true);
    let hasError = false;

    // SEC: Include JWT token for admin-only endpoints
    const token = typeof window !== 'undefined' ? localStorage.getItem('auth_token') : null;
    const headers: HeadersInit = token ? { 'Authorization': `Bearer ${token}` } : {};

    try {
      const [healthR, metricsR, perfR, synergyR] = await Promise.allSettled([
        fetch('/health', { headers }),
        fetch('/metrics', { headers }),
        fetch('/metrics/performance', { headers }),
        fetch('/api/v1/synergy/status', { headers }),
      ]);

      if (healthR.status === 'fulfilled' && healthR.value.ok) {
        const data: HealthData = await healthR.value.json();
        setHealth(data);
      } else {
        hasError = true;
      }

      if (metricsR.status === 'fulfilled' && metricsR.value.ok) {
        const text = await metricsR.value.text();
        setProm(parsePrometheus(text));
      }

      if (perfR.status === 'fulfilled' && perfR.value.ok) {
        const data: { timestamp: number; metrics: Record<string, EndpointMetric> } = await perfR.value.json();
        const entries = Object.entries(data.metrics);
        const totalRequests = entries.reduce((s, [, m]) => s + m.total_requests, 0);
        const totalErrors = entries.reduce((s, [, m]) => s + m.total_errors, 0);
        const errorRate = totalRequests > 0 ? (totalErrors / totalRequests) * 100 : 0;
        const avgMs = entries.length > 0 ? entries.reduce((s, [, m]) => s + m.avg_response_time_ms, 0) / entries.length : 0;

        const topEndpoints = entries
          .sort(([, a], [, b]) => b.total_requests - a.total_requests)
          .slice(0, 5)
          .map(([path, m]) => ({ path: path.replace('/api/v1', ''), count: m.total_requests, errRate: m.error_rate, avgMs: m.avg_response_time_ms }));

        setPerf({ totalRequests, totalErrors, errorRate, avgMs, topEndpoints });
        setRequestHist(prev => [...prev.slice(-(MAX_HIST - 1)), totalRequests]);
        setErrorHist(prev => [...prev.slice(-(MAX_HIST - 1)), errorRate]);
        setResponseHist(prev => [...prev.slice(-(MAX_HIST - 1)), avgMs]);
      }

      if (synergyR.status === 'fulfilled' && synergyR.value.ok) {
        const data: SynergyStatus = await synergyR.value.json();
        setSynergy(data);
      }

      setLastUpdate(new Date());
      setFetchError(hasError);
    } catch {
      setFetchError(true);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void fetchAll();
    const id = setInterval(() => { void fetchAll(); }, REFRESH_MS);
    return () => clearInterval(id);
  }, [fetchAll]);

  const errorRate = perf?.errorRate ?? 0;
  const showAlert = errorRate > 5;

  const eng = prom?.engineDist;
  const engTotal = (eng?.rust ?? 0) + (eng?.wasm ?? 0) + (eng?.python ?? 0);
  const rustPct = engTotal > 0 ? Math.round(((eng?.rust ?? 0) / engTotal) * 100) : 0;
  const wasmPct = engTotal > 0 ? Math.round(((eng?.wasm ?? 0) / engTotal) * 100) : 0;
  const pyPct = engTotal > 0 ? Math.round(((eng?.python ?? 0) / engTotal) * 100) : 0;

  const redisOk = health?.redis?.status === 'healthy';
  const cbOpen = prom?.cbOpen ?? false;
  const engineOnline = health?.engine === 'initialized';

  const panel: React.CSSProperties = { background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.875rem 1rem' };

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '16rem' }} role="status" aria-label="Loading monitoring data">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <div style={{ width: '1.25rem', height: '1.25rem', border: '2px solid var(--cyan)', borderTopColor: 'transparent', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>LOADING MONITORING DATA…</span>
        </div>
      </div>
    );
  }

  return (
    <main style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }} role="main" aria-label="System Monitoring">
      {/* Header */}
      <div style={{ ...panel, borderLeft: '3px solid var(--cyan)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Activity size={14} style={{ color: 'var(--cyan)' }} aria-hidden="true" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
              SYSTEM MONITORING
            </span>
          </div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.1rem' }}>
            REAL-TIME AQOE ENGINE HEALTH · AUTO-REFRESH 30s
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          {lastUpdate && (
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
              <Clock size={10} />
              {lastUpdate.toLocaleTimeString()}
            </span>
          )}
          <button
            onClick={() => { void fetchAll(); }}
            disabled={refreshing}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.3rem',
              padding: '0.3rem 0.6rem', background: 'transparent',
              border: '1px solid var(--border)', color: 'var(--text-dim)',
              fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
              letterSpacing: '0.06em', cursor: 'pointer',
              opacity: refreshing ? 0.5 : 1,
            }}
            aria-label="Refresh metrics"
          >
            <RefreshCw size={10} style={{ animation: refreshing ? 'spin 0.8s linear infinite' : 'none' }} aria-hidden="true" />
            REFRESH
          </button>
          <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--cyan)' }}
            aria-live="polite" aria-atomic="true"
          >
            <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: refreshing ? 'var(--amber)' : 'var(--mint)', animation: refreshing ? 'pulse 1s infinite' : 'none' }} />
            {refreshing ? 'FETCHING…' : 'LIVE'}
          </span>
        </div>
      </div>

      {/* Alert Banner */}
      {showAlert && (
        <div role="alert" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.5rem 0.875rem', border: '1px solid var(--red)', borderLeft: '3px solid var(--red)', background: 'rgba(239,68,68,0.07)' }}>
          <AlertTriangle size={14} style={{ color: 'var(--red)', flexShrink: 0 }} aria-hidden="true" />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--red)', letterSpacing: '0.06em' }}>
            HIGH ERROR RATE DETECTED: {errorRate.toFixed(1)}%
          </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
            — investigate immediately
          </span>
        </div>
      )}

      {fetchError && (
        <div role="alert" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.4rem 0.75rem', border: '1px solid rgba(245,158,11,0.4)', background: 'rgba(245,158,11,0.05)' }}>
          <AlertTriangle size={12} style={{ color: 'var(--amber)', flexShrink: 0 }} aria-hidden="true" />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
            BACKEND UNREACHABLE — SHOWING LAST KNOWN VALUES
          </span>
        </div>
      )}

      {/* Stat Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.5rem' }} role="region" aria-label="Key metrics">
        <StatCard
          icon={<Activity size={11} style={{ color: 'var(--cyan)' }} aria-hidden="true" />}
          label="Total Requests"
          value={perf?.totalRequests.toLocaleString() ?? '—'}
          sub={`${perf?.totalErrors ?? 0} errors recorded`}
          accent="var(--cyan)"
        />
        <StatCard
          icon={<AlertTriangle size={11} style={{ color: showAlert ? 'var(--red)' : 'var(--mint)' }} aria-hidden="true" />}
          label="Error Rate"
          value={`${errorRate.toFixed(1)}%`}
          sub={showAlert ? '⚠ Threshold exceeded (>5%)' : 'Within normal range'}
          accent={showAlert ? 'var(--red)' : 'var(--mint)'}
        />
        <StatCard
          icon={<Clock size={11} style={{ color: 'var(--amber)' }} aria-hidden="true" />}
          label="Avg Response"
          value={perf ? `${perf.avgMs.toFixed(1)} ms` : '—'}
          sub="across all endpoints"
          accent="var(--amber)"
        />
        <StatCard
          icon={<Server size={11} style={{ color: engineOnline ? 'var(--mint)' : 'var(--red)' }} aria-hidden="true" />}
          label="Engine Status"
          value={engineOnline ? 'ONLINE' : 'OFFLINE'}
          sub={`${health?.kernel ?? '—'} kernel · ${health?.websocket_connections ?? 0} WS`}
          accent={engineOnline ? 'var(--mint)' : 'var(--red)'}
        />
      </div>

      {/* SparkLine Trends */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.5rem' }} role="region" aria-label="Trend charts">
        <SparkCard title="Request Rate Trend (total requests)">
          {requestHist.length > 1 ? <SparkLine values={requestHist} color="var(--cyan)" width={280} height={56} /> : <NoDataPlaceholder />}
        </SparkCard>
        <SparkCard title="Error Rate Trend (%)">
          {errorHist.length > 1 ? <SparkLine values={errorHist} color={showAlert ? 'var(--red)' : 'var(--mint)'} width={280} height={56} /> : <NoDataPlaceholder />}
        </SparkCard>
        <SparkCard title="Avg Response Time (ms)">
          {responseHist.length > 1 ? <SparkLine values={responseHist} color="var(--amber)" width={280} height={56} /> : <NoDataPlaceholder />}
        </SparkCard>
      </div>

      {/* Engine Distribution + Redis + License/CB */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.5rem' }}>
        {/* Engine Distribution */}
        <div style={panel}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
            <Cpu size={12} style={{ color: 'var(--cyan)' }} aria-hidden="true" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>ENGINE DISTRIBUTION</span>
          </div>
          {engTotal === 0 ? (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1rem 0' }}>
              NO COMPUTATIONS RECORDED YET
            </div>
          ) : (
            <div role="list">
              <EngineBar label="Rust Native" pct={rustPct} color="var(--cyan)" />
              <EngineBar label="WASM SIMD128" pct={wasmPct} color="var(--mint)" />
              <EngineBar label="Python Fallback" pct={pyPct} color="var(--amber)" />
            </div>
          )}
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.5rem' }}>
            TOTAL: {engTotal.toLocaleString()} COMPUTATIONS
          </div>
        </div>

        {/* Redis Cache */}
        <div style={panel}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Database size={12} style={{ color: 'var(--cyan)' }} aria-hidden="true" />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>REDIS CACHE</span>
            </div>
            <StatusBadge ok={redisOk} label={redisOk ? 'Healthy' : 'Degraded'} />
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem' }}>
            <GaugeArc value={prom?.redisHitRate ? prom.redisHitRate / 100 : 0} color="var(--cyan)" size={80} label="hit rate" />
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {[
                { l: 'MODE', v: health?.redis?.mode },
                { l: 'MEMORY', v: health?.redis?.used_memory },
                { l: 'KEYS', v: health?.redis?.total_keys?.toLocaleString() },
                { l: 'CLIENTS', v: String(health?.redis?.connected_clients ?? '—') },
              ].map(({ l, v }) => (
                <div key={l} style={{ display: 'flex', gap: '0.3rem' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{l}:</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-primary)' }}>{v ?? '—'}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* License + Circuit Breaker */}
        <div style={panel}>
          <div style={{ marginBottom: '0.875rem', paddingBottom: '0.75rem', borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
              <ShieldCheck size={12} style={{ color: 'var(--mint)' }} aria-hidden="true" />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>LICENSE VALID RATE</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem' }}>
              <GaugeArc value={(prom?.licenseValidRate ?? 100) / 100} color="var(--mint)" size={72} label="valid" />
              <div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--mint)', lineHeight: 1 }}>
                  {prom?.licenseValidRate ?? 100}%
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                  OF VALIDATIONS PASS
                </div>
              </div>
            </div>
          </div>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <Zap size={12} style={{ color: 'var(--amber)' }} aria-hidden="true" />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>CIRCUIT BREAKER</span>
              </div>
              <StatusBadge ok={!cbOpen} label={cbOpen ? 'OPEN' : 'CLOSED'} />
            </div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
              {cbOpen ? 'FALLBACK ENGINES ACTIVE' : 'ALL ENGINES NOMINAL'}
            </div>
          </div>
        </div>
      </div>

      {/* holomisha Bridge Status */}
      {synergy && (
        <div style={{ ...panel, borderLeft: '3px solid var(--mint)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.6rem' }}>
            <Wifi size={12} style={{ color: 'var(--mint)' }} aria-hidden="true" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
              A.B.S.O.L.U.T.E. × holomisha Ψ BRIDGE
            </span>
            <StatusBadge ok={synergy.status === 'operational'} label={synergy.status} />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginBottom: '0.4rem' }}>
            <div style={{ display: 'flex', gap: '0.3rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>AQOE ENGINE:</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-primary)' }}>{synergy.absolute_engine}</span>
            </div>
            <div style={{ display: 'flex', gap: '0.3rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>holomisha:</span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: synergy.holomisha_available ? 'var(--mint)' : 'var(--red)' }}>
                {synergy.holomisha_available ? 'AVAILABLE' : 'UNAVAILABLE'}
              </span>
            </div>
          </div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>{synergy.pipeline}</div>
        </div>
      )}

      {/* Top Endpoints */}
      {perf && perf.topEndpoints.length > 0 && (
        <div style={panel}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
            <Activity size={12} style={{ color: 'var(--cyan)' }} aria-hidden="true" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)' }}>
              TOP ENDPOINTS BY REQUEST VOLUME
            </span>
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }} role="table" aria-label="Top endpoints metrics">
              <thead>
                <tr>
                  {['ENDPOINT', 'REQUESTS', 'ERROR %', 'AVG MS'].map((h, i) => (
                    <th key={h} scope="col" style={{
                      fontFamily: 'var(--font-mono)', fontSize: '0.55rem', letterSpacing: '0.1em',
                      color: 'var(--text-dim)', fontWeight: 700,
                      padding: '0 0 0.4rem',
                      textAlign: i === 0 ? 'left' : 'right',
                      borderBottom: '1px solid var(--border)',
                    }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {perf.topEndpoints.map(ep => (
                  <tr key={ep.path}
                    onMouseEnter={e => (e.currentTarget as HTMLElement).style.background = 'var(--bg-elevated)'}
                    onMouseLeave={e => (e.currentTarget as HTMLElement).style.background = 'transparent'}
                  >
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', padding: '0.4rem 0', borderBottom: '1px solid var(--border)' }}>{ep.path}</td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', padding: '0.4rem 0', borderBottom: '1px solid var(--border)', textAlign: 'right' }}>{ep.count.toLocaleString()}</td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: ep.errRate > 5 ? 'var(--red)' : 'var(--text-dim)', fontWeight: ep.errRate > 5 ? 700 : 400, padding: '0.4rem 0', borderBottom: '1px solid var(--border)', textAlign: 'right' }}>{ep.errRate.toFixed(1)}%</td>
                    <td style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', padding: '0.4rem 0', borderBottom: '1px solid var(--border)', textAlign: 'right' }}>{ep.avgMs.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Footer */}
      <div style={{ textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--border)', letterSpacing: '0.06em', paddingBottom: '0.5rem' }}>
        A.B.S.O.L.U.T.E. AQOE · REALITYFORGE Ω-7 MAXIMA · O(1) ANALYTICAL QUANTUM ORACLE EMULATOR
      </div>
    </main>
  );
}
