'use client';

import apiClient from '@/lib/api-client';
import {
  Activity,
  AlertCircle,
  CheckCircle,
  CreditCard,
  DollarSign,
  Heart,
  RefreshCw,
  Save,
  Server,
  Settings,
  Shield,
  TrendingUp,
  Users,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';

// ─── Types ────────────────────────────────────────────────────────────────────

interface SystemHealth {
  status: string;
  database: string;
  total_users: number;
  active_licenses: number;
  total_jobs: number;
  total_revenue_cents: number;
  uptime_hours: number;
  timestamp: string;
}

interface JobStats {
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  avg_execution_time_ms: number | null;
  avg_ops_per_sec: number | null;
}

interface RevenueStats {
  total_invoices: number;
  paid_invoices: number;
  total_revenue_cents: number | null;
  avg_invoice_cents: number | null;
}

interface ConfigEntry {
  key: string;
  value: number | string | boolean;
  category: string;
  description?: string;
  is_editable?: boolean;
  updated_at?: string | null;
}

interface ConfigListResponse {
  total: number;
  categories: string[];
  entries: ConfigEntry[];
}

type Tab = 'overview' | 'config';

// ─── Helpers ──────────────────────────────────────────────────────────────────

const formatCurrency = (cents: number) =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);

const formatUptime = (hours: number) =>
  hours < 24 ? `${hours.toFixed(1)}h` : `${(hours / 24).toFixed(1)}d`;

// ─── Styles ───────────────────────────────────────────────────────────────────

const S = {
  panel: {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    fontFamily: 'var(--font-mono)',
  } as React.CSSProperties,
  input: {
    background: 'var(--bg-void)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    padding: '6px 10px',
    fontSize: '12px',
    outline: 'none',
    width: '100%',
  } as React.CSSProperties,
  select: {
    background: 'var(--bg-void)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    padding: '6px 10px',
    fontSize: '12px',
    outline: 'none',
  } as React.CSSProperties,
  label: {
    color: 'var(--text-dim)',
    fontSize: '10px',
    textTransform: 'uppercase' as const,
    letterSpacing: '0.1em',
    fontFamily: 'var(--font-mono)',
  },
  th: {
    color: 'var(--text-dim)',
    fontSize: '10px',
    textTransform: 'uppercase' as const,
    letterSpacing: '0.1em',
    fontFamily: 'var(--font-mono)',
    padding: '8px 12px',
    textAlign: 'left' as const,
    borderBottom: '1px solid var(--border)',
    background: 'var(--bg-void)',
  } as React.CSSProperties,
  td: {
    color: 'var(--text-primary)',
    fontSize: '12px',
    fontFamily: 'var(--font-mono)',
    padding: '8px 12px',
    borderBottom: '1px solid var(--border)',
  } as React.CSSProperties,
};

// ─── Config Tab ───────────────────────────────────────────────────────────────

function ConfigTab() {
  const [data, setData] = useState<ConfigListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filterCat, setFilterCat] = useState<string>('all');
  const [search, setSearch] = useState('');
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState<Record<string, boolean>>({});
  const [saved, setSaved] = useState<Record<string, boolean>>({});
  const [reloading, setReloading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.get<ConfigListResponse>('/admin/config');
      setData(res.data);
      const initial: Record<string, string> = {};
      for (const e of res.data.entries) {
        initial[e.key] = String(e.value);
      }
      setEdits(initial);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load config';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const saveKey = async (key: string) => {
    const raw = edits[key];
    if (raw === undefined) return;
    let parsed: number | string | boolean = raw;
    if (raw === 'true') parsed = true;
    else if (raw === 'false') parsed = false;
    else if (raw !== '' && !isNaN(Number(raw))) parsed = Number(raw);

    setSaving(s => ({ ...s, [key]: true }));
    try {
      await apiClient.put(`/admin/config/${encodeURIComponent(key)}`, { value: parsed });
      setSaved(s => ({ ...s, [key]: true }));
      setTimeout(() => setSaved(s => ({ ...s, [key]: false })), 2000);
    } catch {
      const original = data?.entries.find(e => e.key === key);
      if (original) setEdits(s => ({ ...s, [key]: String(original.value) }));
    } finally {
      setSaving(s => ({ ...s, [key]: false }));
    }
  };

  const reloadConfig = async () => {
    setReloading(true);
    try {
      await apiClient.post('/admin/config/reload', {});
      await load();
    } catch { /* ignore */ } finally {
      setReloading(false);
    }
  };

  const filtered = data?.entries.filter(e => {
    const catOk = filterCat === 'all' || e.category === filterCat;
    const searchOk = !search || e.key.includes(search) || (e.description ?? '').toLowerCase().includes(search.toLowerCase());
    return catOk && searchOk;
  }) ?? [];

  if (loading) return (
    <div style={{ display: 'flex', justifyContent: 'center', padding: '48px', fontFamily: 'var(--font-mono)', color: 'var(--cyan)' }}>
      <RefreshCw size={20} style={{ animation: 'spin 1s linear infinite' }} />
      <span style={{ marginLeft: 10, fontSize: 12 }}>LOADING CONFIG...</span>
    </div>
  );

  if (error) return (
    <div style={{ ...S.panel, padding: 16, borderLeft: '3px solid var(--red)' }}>
      <AlertCircle size={16} style={{ color: 'var(--red)' }} />
      <span style={{ color: 'var(--red)', marginLeft: 8, fontSize: 12 }}>{error}</span>
      <button onClick={load} style={{ marginLeft: 16, background: 'var(--red)', color: '#000', border: 'none', padding: '4px 10px', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer' }}>RETRY</button>
    </div>
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Toolbar */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        <input
          type="text"
          placeholder="Search keys or descriptions…"
          value={search}
          onChange={e => setSearch(e.target.value)}
          style={{ ...S.input, flex: 1, minWidth: 200 }}
        />
        <select value={filterCat} onChange={e => setFilterCat(e.target.value)} style={S.select}>
          <option value="all">ALL CATEGORIES</option>
          {data?.categories.map(c => <option key={c} value={c}>{c.toUpperCase()}</option>)}
        </select>
        <button
          onClick={reloadConfig}
          disabled={reloading}
          style={{ display: 'flex', alignItems: 'center', gap: 6, background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: 11, padding: '6px 12px', cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em', opacity: reloading ? 0.5 : 1 }}
        >
          <RefreshCw size={12} style={{ animation: reloading ? 'spin 1s linear infinite' : 'none' }} />
          RELOAD FROM DB
        </button>
        <span style={{ color: 'var(--text-dim)', fontSize: 11, fontFamily: 'var(--font-mono)' }}>{filtered.length} ENTRIES</span>
      </div>

      {/* Table */}
      <div style={{ overflowX: 'auto', border: '1px solid var(--border)' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              <th style={{ ...S.th, width: 240 }}>KEY</th>
              <th style={S.th}>DESCRIPTION</th>
              <th style={{ ...S.th, width: 200 }}>VALUE</th>
              <th style={{ ...S.th, width: 80 }}></th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(entry => {
              const isDirty = edits[entry.key] !== String(entry.value);
              const isSaving = saving[entry.key];
              const wasSaved = saved[entry.key];
              const editable = entry.is_editable !== false;
              return (
                <tr key={entry.key} style={{ background: 'var(--bg-panel)' }}>
                  <td style={S.td}>
                    <div style={{ color: 'var(--cyan)', fontSize: 11 }}>{entry.key}</div>
                    <div style={{ color: 'var(--text-dim)', fontSize: 10, marginTop: 2 }}>{entry.category}</div>
                  </td>
                  <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11, maxWidth: 300 }}>
                    {entry.description || '—'}
                  </td>
                  <td style={S.td}>
                    {editable ? (
                      <input
                        type="text"
                        value={edits[entry.key] ?? String(entry.value)}
                        onChange={e => setEdits(s => ({ ...s, [entry.key]: e.target.value }))}
                        style={{ ...S.input, borderColor: isDirty ? 'var(--cyan)' : 'var(--border)' }}
                      />
                    ) : (
                      <span style={{ color: 'var(--text-dim)', fontSize: 11 }}>{String(entry.value)}</span>
                    )}
                  </td>
                  <td style={S.td}>
                    {editable && (
                      <button
                        onClick={() => saveKey(entry.key)}
                        disabled={!isDirty || isSaving}
                        style={{
                          display: 'flex', alignItems: 'center', gap: 4,
                          background: wasSaved ? 'var(--mint)' : isDirty ? 'var(--cyan)' : 'var(--bg-void)',
                          color: (wasSaved || isDirty) ? '#000' : 'var(--text-dim)',
                          border: 'none', padding: '4px 8px', fontFamily: 'var(--font-mono)',
                          fontSize: 10, cursor: isDirty ? 'pointer' : 'not-allowed',
                          textTransform: 'uppercase', letterSpacing: '0.08em',
                        }}
                      >
                        {isSaving ? <RefreshCw size={10} style={{ animation: 'spin 1s linear infinite' }} /> : wasSaved ? <CheckCircle size={10} /> : <Save size={10} />}
                        {wasSaved ? 'SAVED' : 'SAVE'}
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <div style={{ padding: '32px', textAlign: 'center', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: 12 }}>
            NO ENTRIES MATCH FILTER
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function AdminDashboard() {
  const [activeTab, setActiveTab] = useState<Tab>('overview');
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [jobStats, setJobStats] = useState<JobStats | null>(null);
  const [revenueStats, setRevenueStats] = useState<RevenueStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);
      const [healthRes, jobsRes, revenueRes] = await Promise.allSettled([
        apiClient.get('/admin/system/health'),
        apiClient.get('/admin/jobs/stats'),
        apiClient.get('/admin/billing/revenue'),
      ]);
      if (healthRes.status === 'fulfilled') setHealth(healthRes.value.data);
      else throw new Error('Failed to fetch system health');
      if (jobsRes.status === 'fulfilled') setJobStats(jobsRes.value.data);
      if (revenueRes.status === 'fulfilled') setRevenueStats(revenueRes.value.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh', fontFamily: 'var(--font-mono)', flexDirection: 'column', gap: 12 }}>
      <RefreshCw size={24} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
      <span style={{ color: 'var(--text-dim)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.1em' }}>LOADING ADMIN DASHBOARD…</span>
    </div>
  );

  if (error) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
      <div style={{ ...S.panel, padding: 32, maxWidth: 480, borderLeft: '3px solid var(--red)' }}>
        <AlertCircle size={32} style={{ color: 'var(--red)', marginBottom: 12 }} />
        <h2 style={{ color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: 14, textTransform: 'uppercase', marginBottom: 8 }}>ERROR LOADING DASHBOARD</h2>
        <p style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: 12, marginBottom: 16 }}>{error}</p>
        <button onClick={fetchDashboardData} style={{ background: 'var(--red)', color: '#000', border: 'none', padding: '6px 16px', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase' }}>RETRY</button>
      </div>
    </div>
  );

  const charityAmount = health ? health.total_revenue_cents * 0.6 : 0;

  const tabs: Array<{ id: Tab; label: string; icon: React.ElementType }> = [
    { id: 'overview', label: 'OVERVIEW', icon: Activity },
    { id: 'config', label: 'CONFIG MANAGEMENT', icon: Settings },
  ];

  const quickLinks = [
    { href: '/admin/licenses', Icon: Shield, label: 'LICENSE MANAGEMENT', desc: 'Create, suspend, and manage user licenses' },
    { href: '/admin/users', Icon: Users, label: 'USER MANAGEMENT', desc: 'View and manage user accounts' },
    { href: '/admin/jobs', Icon: Server, label: 'JOB MONITORING', desc: 'Monitor all compute jobs across users' },
    { href: '/admin/revenue', Icon: CreditCard, label: 'REVENUE ANALYTICS', desc: 'View detailed revenue and billing data' },
    { href: '#', Icon: Settings, label: 'SYSTEM CONFIG', desc: 'Edit runtime configuration parameters', onClick: () => setActiveTab('config') },
    { href: '/admin/charity', Icon: Heart, label: 'CHARITY REPORT', desc: 'Track 60% charity allocations to ZSU' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24, fontFamily: 'var(--font-mono)' }}>
      {/* Header */}
      <div>
        <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>ADMIN DASHBOARD</h1>
        <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>System monitoring, user management, and analytics</p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)' }}>
        {tabs.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            style={{
              display: 'flex', alignItems: 'center', gap: 8,
              padding: '10px 20px',
              background: activeTab === id ? 'var(--bg-panel)' : 'transparent',
              border: 'none',
              borderBottom: activeTab === id ? '2px solid var(--cyan)' : '2px solid transparent',
              color: activeTab === id ? 'var(--cyan)' : 'var(--text-dim)',
              fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer',
              textTransform: 'uppercase', letterSpacing: '0.1em',
            }}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {/* ── Overview Tab ── */}
      {activeTab === 'overview' && (
        <>
          {/* System Health Banner */}
          {health && (
            <div style={{
              ...S.panel,
              padding: 20,
              borderLeft: `3px solid ${health.status === 'healthy' ? 'var(--mint)' : 'var(--amber)'}`,
            }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                  {health.status === 'healthy'
                    ? <CheckCircle size={20} style={{ color: 'var(--mint)' }} />
                    : <AlertCircle size={20} style={{ color: 'var(--amber)' }} />}
                  <div>
                    <div style={{ color: health.status === 'healthy' ? 'var(--mint)' : 'var(--amber)', fontSize: 16, textTransform: 'uppercase', letterSpacing: '0.1em' }}>{health.status}</div>
                    <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>SYSTEM STATUS</div>
                  </div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>UPTIME</div>
                  <div style={{ color: 'var(--cyan)', fontSize: 18 }}>{formatUptime(health.uptime_hours)}</div>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
                {[
                  { label: 'DATABASE', val: health.database.toUpperCase() },
                  { label: 'TOTAL USERS', val: health.total_users },
                  { label: 'ACTIVE LICENSES', val: health.active_licenses },
                  { label: 'TOTAL JOBS', val: health.total_jobs },
                ].map(({ label, val }) => (
                  <div key={label}>
                    <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>{label}</div>
                    <div style={{ color: 'var(--text-primary)', fontSize: 14 }}>{val}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Stats Grid */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12 }}>
            {[
              { Icon: DollarSign, iconColor: 'var(--mint)', label: 'TOTAL REVENUE', val: revenueStats?.total_revenue_cents ? formatCurrency(revenueStats.total_revenue_cents) : '$0.00', sub: 'Last 30 days' },
              { Icon: Heart, iconColor: 'var(--cyan)', label: 'CHARITY ALLOCATION', val: formatCurrency(charityAmount), sub: '60% to ZSU' },
              { Icon: TrendingUp, iconColor: 'var(--cyan)', label: 'SUCCESS RATE', val: jobStats && jobStats.total_jobs > 0 ? `${((jobStats.completed_jobs / jobStats.total_jobs) * 100).toFixed(1)}%` : '0%', sub: `${jobStats?.completed_jobs ?? 0} / ${jobStats?.total_jobs ?? 0} jobs` },
              { Icon: Activity, iconColor: 'var(--amber)', label: 'OPS/SEC (AVG)', val: jobStats?.avg_ops_per_sec ? `${(jobStats.avg_ops_per_sec / 1_000_000).toFixed(1)}M` : '0', sub: 'Performance' },
            ].map(({ Icon, iconColor, label, val, sub }) => (
              <div key={label} style={{ ...S.panel, padding: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                  <Icon size={20} style={{ color: iconColor }} />
                  <span style={{ color: 'var(--text-dim)', fontSize: 10 }}>{sub}</span>
                </div>
                <div style={{ color: 'var(--text-primary)', fontSize: 20, marginBottom: 4 }}>{val}</div>
                <div style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.08em' }}>{label}</div>
              </div>
            ))}
          </div>

          {/* Quick Actions */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 12 }}>
            {quickLinks.map(({ href, Icon, label, desc, onClick }) => (
              <a
                key={label}
                href={href}
                onClick={onClick ? (e) => { e.preventDefault(); onClick(); } : undefined}
                style={{ ...S.panel, padding: 16, textDecoration: 'none', display: 'block', cursor: 'pointer', transition: 'border-color 0.15s' }}
                onMouseEnter={e => (e.currentTarget.style.borderColor = 'var(--cyan)')}
                onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}
              >
                <Icon size={24} style={{ color: 'var(--cyan)', marginBottom: 12 }} />
                <div style={{ color: 'var(--text-primary)', fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 6 }}>{label}</div>
                <div style={{ color: 'var(--text-dim)', fontSize: 11 }}>{desc}</div>
              </a>
            ))}
          </div>

          {health && (
            <div style={{ textAlign: 'center', color: 'var(--text-dim)', fontSize: 11 }}>
              LAST UPDATED: {new Date(health.timestamp).toLocaleString()}
            </div>
          )}
        </>
      )}

      {/* ── Config Tab ── */}
      {activeTab === 'config' && <ConfigTab />}
    </div>
  );
}
