'use client';

import React from 'react';
import SettingsLayout from '@/components/SettingsLayout';
import TabNavigation from '@/components/TabNavigation';
import apiClient from '@/lib/api-client';
import { Activity, AlertCircle, AlertTriangle, BarChart3, CheckCircle, Cpu, Database, Globe, RefreshCw, Server, Shield, Zap } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { useEffect, useState } from 'react';

interface SystemSettings {
  environment: string;
  api_rate_limit: string;
  max_batch_size: number;
  default_qubits: number;
  license_validation_enabled: boolean;
  redis_enabled: boolean;
  maintenance_mode: boolean;
  debug_mode: boolean;
  allowed_origins: string;
  session_timeout_minutes: number;
  max_file_upload_mb: number;
  database_stats?: DatabaseStats;
}

interface DatabaseStats {
  total_users: number;
  total_licenses: number;
  total_jobs: number;
  total_subscriptions: number;
  database_size_mb: number;
  last_backup: string;
}

interface EngineConfig {
  name: string;
  type: string;
  status: string;
  max_qubits: number;
  performance_score: number;
}

// ─── Shared styles ────────────────────────────────────────────────────────────

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  borderRadius: '0.75rem',
  padding: '1.25rem',
};

const elevatedStyle: React.CSSProperties = {
  background: 'var(--bg-elevated)',
  borderRadius: '0.5rem',
  padding: '1rem',
};

const labelStyle: React.CSSProperties = {
  fontFamily: 'var(--font-mono)',
  fontSize: '0.65rem',
  color: 'var(--text-dim)',
  display: 'block',
  marginBottom: '0.5rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  padding: '0.5rem 1rem',
  border: '1px solid var(--border)',
  borderRadius: '0.5rem',
  background: 'var(--bg-void)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.75rem',
  outline: 'none',
  boxSizing: 'border-box' as const,
};

const tabs = [
  { id: 'system', label: 'System', description: 'Core configuration' },
  { id: 'engines', label: 'Engines', description: 'Compute engines' },
  { id: 'security', label: 'Security', description: 'Access & validation' },
  { id: 'performance', label: 'Performance', description: 'Monitoring & cache' },
];

export default function AdminSettingsPage() {
  const searchParams = useSearchParams();
  const activeTab = searchParams.get('tab') || 'system';

  return (
    <SettingsLayout
      title="Global System Settings"
      description="Configure system-wide parameters, compute engines, and platform security"
    >
      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem', overflow: 'hidden' }}>
        <TabNavigation tabs={tabs} basePath="/admin/settings" />
        <div style={{ padding: '1.5rem' }}>
          {activeTab === 'system' && <SystemTab />}
          {activeTab === 'engines' && <EnginesTab />}
          {activeTab === 'security' && <SecurityTab />}
          {activeTab === 'performance' && <PerformanceTab />}
        </div>
      </div>
    </SettingsLayout>
  );
}

// ─── System Tab ───────────────────────────────────────────────────────────────

function SystemTab() {
  const [settings, setSettings] = useState<SystemSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [editRateLimit, setEditRateLimit] = useState('');
  const [editBatchSize, setEditBatchSize] = useState(0);
  const [editDefaultQubits, setEditDefaultQubits] = useState(0);
  const [editSessionTimeout, setEditSessionTimeout] = useState(0);
  const [editMaxUpload, setEditMaxUpload] = useState(0);
  const [editOrigins, setEditOrigins] = useState('');

  useEffect(() => {
    async function load() {
      try {
        const { data } = await apiClient.get('/admin/settings');
        const merged = { ...data.settings, database_stats: data.database_stats };
        setSettings(merged);
        setEditRateLimit(data.settings.api_rate_limit);
        setEditBatchSize(data.settings.max_batch_size);
        setEditDefaultQubits(data.settings.default_qubits);
        setEditSessionTimeout(data.settings.session_timeout_minutes);
        setEditMaxUpload(data.settings.max_file_upload_mb);
        setEditOrigins(data.settings.allowed_origins);
      } catch (error) {
        setError('Failed to load settings');
        console.error('Failed to fetch settings:', error);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  const handleSave = async () => {
    setSaving(true); setMsg(''); setError('');
    try {
      await apiClient.put('/admin/settings', {
        api_rate_limit: editRateLimit, max_batch_size: editBatchSize,
        default_qubits: editDefaultQubits, session_timeout_minutes: editSessionTimeout,
        max_file_upload_mb: editMaxUpload, allowed_origins: editOrigins,
      });
      setMsg('✓ Settings updated successfully');
      setTimeout(() => setMsg(''), 3000);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { error?: string } } };
      setError(e.response?.data?.error || 'Failed to update settings');
      setTimeout(() => setError(''), 5000);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: '3rem 0' }}>
        <div style={{ width: '4rem', height: '4rem', borderRadius: '50%', border: '2px solid transparent', borderBottom: '2px solid var(--cyan)', animation: 'spin 0.8s linear infinite', margin: '0 auto 1rem' }} />
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-dim)' }}>Loading system settings...</p>
      </div>
    );
  }

  if (!settings) {
    return <div style={{ textAlign: 'center', padding: '3rem 0', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--red)' }}>Failed to load settings</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Environment Info */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
        <div style={elevatedStyle}>
          <span style={{ ...labelStyle, marginBottom: '0.5rem' }}>Environment</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.5rem' }}>
            <Globe size={20} style={{ color: 'var(--text-dim)' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700, color: 'var(--text-primary)', textTransform: 'capitalize' }}>
              {settings.environment}
            </span>
            {settings.environment === 'production'
              ? <CheckCircle size={20} style={{ color: 'var(--mint)' }} />
              : <AlertCircle size={20} style={{ color: 'var(--amber)' }} />}
          </div>
        </div>
        <div style={elevatedStyle}>
          <span style={{ ...labelStyle, marginBottom: '0.5rem' }}>Debug Mode</span>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.5rem' }}>
            <Activity size={20} style={{ color: 'var(--text-dim)' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 700, color: settings.debug_mode ? 'var(--red)' : 'var(--mint)' }}>
              {settings.debug_mode ? 'Enabled' : 'Disabled'}
            </span>
          </div>
        </div>
      </div>

      {/* API Configuration */}
      <div style={{ ...panelStyle, paddingTop: '1.5rem', background: 'none', borderRadius: 0, borderTop: '1px solid var(--border)', borderLeft: 'none', borderRight: 'none', borderBottom: 'none' }}>
        <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Zap size={20} style={{ color: 'var(--amber)' }} /> API Configuration
        </h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
          {[
            { label: 'Rate Limit', value: editRateLimit, setter: setEditRateLimit, type: 'text', placeholder: '100 req/min' },
            { label: 'Max Batch Size', value: editBatchSize, setter: (v: string) => setEditBatchSize(Number(v)), type: 'number' },
            { label: 'Default Qubits', value: editDefaultQubits, setter: (v: string) => setEditDefaultQubits(Number(v)), type: 'number' },
            { label: 'Session Timeout (minutes)', value: editSessionTimeout, setter: (v: string) => setEditSessionTimeout(Number(v)), type: 'number' },
            { label: 'Max File Upload (MB)', value: editMaxUpload, setter: (v: string) => setEditMaxUpload(Number(v)), type: 'number' },
            { label: 'Allowed Origins', value: editOrigins, setter: setEditOrigins, type: 'text', placeholder: 'http://localhost:3000' },
          ].map(f => (
            <div key={f.label}>
              <label style={labelStyle}>{f.label}</label>
              <input
                type={f.type}
                value={f.value}
                onChange={e => f.setter(e.target.value)}
                placeholder={f.placeholder}
                style={inputStyle}
              />
            </div>
          ))}
        </div>
        <div style={{ marginTop: '1rem', display: 'flex', gap: '0.75rem' }}>
          <button
            onClick={handleSave}
            disabled={saving}
            style={{
              padding: '0.5rem 1.5rem', background: 'var(--cyan)', color: '#000',
              border: 'none', borderRadius: '0.5rem',
              fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700,
              cursor: saving ? 'not-allowed' : 'pointer', opacity: saving ? 0.6 : 1,
              display: 'flex', alignItems: 'center', gap: '0.5rem',
            }}
          >
            {saving ? <><div style={{ width: '1rem', height: '1rem', borderRadius: '50%', border: '2px solid transparent', borderBottom: '2px solid #000', animation: 'spin 0.8s linear infinite' }} />Saving...</> : 'Save Changes'}
          </button>
          <button
            onClick={() => {
              setEditRateLimit(settings.api_rate_limit);
              setEditBatchSize(settings.max_batch_size);
              setEditDefaultQubits(settings.default_qubits);
              setEditSessionTimeout(settings.session_timeout_minutes);
              setEditMaxUpload(settings.max_file_upload_mb);
              setEditOrigins(settings.allowed_origins);
            }}
            style={{
              padding: '0.5rem 1.5rem', background: 'var(--bg-elevated)', color: 'var(--text-primary)',
              border: '1px solid var(--border)', borderRadius: '0.5rem',
              fontFamily: 'var(--font-mono)', fontSize: '0.75rem', cursor: 'pointer',
            }}
          >
            Reset
          </button>
        </div>
      </div>

      {/* Database Stats */}
      {settings.database_stats && (
        <div style={{ borderTop: '1px solid var(--border)', paddingTop: '1.5rem' }}>
          <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Database size={20} style={{ color: 'var(--violet)' }} /> Database Statistics
          </h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem' }}>
            {[
              { label: 'Total Users', value: settings.database_stats.total_users.toLocaleString(), color: 'var(--cyan)' },
              { label: 'Licenses', value: settings.database_stats.total_licenses.toLocaleString(), color: 'var(--mint)' },
              { label: 'Jobs', value: settings.database_stats.total_jobs.toLocaleString(), color: 'var(--violet)' },
              { label: 'DB Size', value: `${settings.database_stats.database_size_mb.toLocaleString()} MB`, color: 'var(--amber)' },
            ].map(s => (
              <div key={s.label} style={{ padding: '1rem', background: 'var(--bg-elevated)', borderRadius: '0.5rem', border: `1px solid ${s.color}30` }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: s.color }}>{s.label}</span>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.75rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.5rem' }}>{s.value}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {msg && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--mint)', fontWeight: 600 }}>{msg}</p>}
      {error && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--red)', fontWeight: 600 }}>{error}</p>}
    </div>
  );
}

// ─── Engines Tab ──────────────────────────────────────────────────────────────

function EnginesTab() {
  const [engines] = useState<EngineConfig[]>([
    { name: 'Rust Native', type: 'native', status: 'active', max_qubits: 256, performance_score: 98 },
    { name: 'WASM Log-Scalar', type: 'wasm', status: 'active', max_qubits: 50000, performance_score: 92 },
    { name: 'WASM Unlimited', type: 'wasm', status: 'active', max_qubits: 1000000, performance_score: 85 },
  ]);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState('');

  const handleRestart = async (engineName: string) => {
    setLoading(true);
    try {
      await apiClient.post('/admin/restart-engine', { engine: engineName });
      setMsg(`✓ ${engineName} restarted successfully`);
      setTimeout(() => setMsg(''), 3000);
    } catch (error) {
      console.error('Failed to restart engine:', error);
      setMsg(`✗ Failed to restart ${engineName}`);
      setTimeout(() => setMsg(''), 3000);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ background: 'rgba(59,130,246,0.1)', border: '1px solid rgba(59,130,246,0.3)', borderRadius: '0.5rem', padding: '1rem' }}>
        <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--cyan)', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Cpu size={16} /> Three-Engine Routing System
        </h4>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
          A.B.S.O.L.U.T.E. uses intelligent engine selection based on qubit count and computational requirements.
        </p>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {engines.map(engine => (
          <div key={engine.name} style={{ border: '1px solid var(--border)', borderRadius: '0.5rem', padding: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
              <div style={{ flex: 1 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
                  <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>{engine.name}</h4>
                  <span style={{
                    padding: '0.2rem 0.75rem', fontSize: '0.65rem', fontWeight: 600, borderRadius: '999px',
                    fontFamily: 'var(--font-mono)',
                    background: engine.status === 'active' ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)',
                    color: engine.status === 'active' ? 'var(--mint)' : 'var(--red)',
                  }}>
                    {engine.status}
                  </span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', marginTop: '1rem' }}>
                  {[
                    { label: 'Type', value: engine.type, color: 'var(--text-primary)' },
                    { label: 'Max Qubits', value: engine.max_qubits.toLocaleString(), color: 'var(--text-primary)' },
                    { label: 'Performance', value: `${engine.performance_score}%`, color: 'var(--mint)' },
                    { label: 'Status', value: 'Running', color: 'var(--mint)' },
                  ].map(s => (
                    <div key={s.label}>
                      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{s.label}</span>
                      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: s.color, textTransform: 'capitalize', marginTop: '0.2rem' }}>{s.value}</p>
                    </div>
                  ))}
                </div>
                <div style={{ marginTop: '1rem' }}>
                  <div style={{ width: '100%', background: 'var(--bg-elevated)', borderRadius: '999px', height: '0.5rem', overflow: 'hidden' }}>
                    <div style={{ background: 'var(--cyan)', height: '100%', borderRadius: '999px', width: `${engine.performance_score}%` }} />
                  </div>
                </div>
              </div>
              <button
                onClick={() => handleRestart(engine.name)}
                disabled={loading}
                style={{
                  marginLeft: '1rem', padding: '0.5rem 1rem', background: 'var(--cyan)', color: '#000',
                  border: 'none', borderRadius: '0.5rem',
                  fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700,
                  cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1,
                  display: 'flex', alignItems: 'center', gap: '0.5rem',
                }}
              >
                <RefreshCw size={16} style={loading ? { animation: 'spin 0.8s linear infinite' } : {}} />
                Restart
              </button>
            </div>
          </div>
        ))}
      </div>

      {msg && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--mint)', fontWeight: 600 }}>{msg}</p>}
    </div>
  );
}

// ─── Security Tab ─────────────────────────────────────────────────────────────

function Toggle({ checked, onChange, disabled, accentColor = 'var(--mint)' }: {
  checked: boolean; onChange: () => void; disabled?: boolean; accentColor?: string;
}) {
  return (
    <button
      onClick={onChange}
      disabled={disabled}
      style={{
        width: '2.75rem', height: '1.5rem', borderRadius: '999px',
        background: checked ? accentColor : 'var(--bg-elevated)',
        border: `1px solid ${checked ? accentColor : 'var(--border)'}`,
        position: 'relative', cursor: disabled ? 'not-allowed' : 'pointer',
        transition: 'background 0.2s', flexShrink: 0,
      }}
      aria-checked={checked}
      role="switch"
    >
      <span style={{
        position: 'absolute', top: '0.2rem',
        left: checked ? '1.25rem' : '0.2rem',
        width: '1rem', height: '1rem', borderRadius: '50%',
        background: '#fff', transition: 'left 0.2s',
      }} />
    </button>
  );
}

function SecurityTab() {
  const [licenseValidation, setLicenseValidation] = useState(true);
  const [redisEnabled, setRedisEnabled] = useState(true);
  const [maintenanceMode, setMaintenanceMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const handleToggle = async (setting: string, value: boolean) => {
    setLoading(true); setMsg(''); setError('');
    try {
      await apiClient.put('/admin/settings', { [setting]: value });
      setMsg(`✓ ${setting} updated`);
      setTimeout(() => setMsg(''), 3000);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { error?: string } } };
      setError(e.response?.data?.error || `Failed to update ${setting}`);
      setTimeout(() => setError(''), 5000);
    } finally {
      setLoading(false);
    }
  };

  const securityItems = [
    {
      title: 'License Validation',
      icon: <Shield size={20} style={{ color: 'var(--mint)' }} />,
      desc: 'Require valid license key for all API requests. Disabling allows unrestricted access (not recommended for production).',
      checked: licenseValidation,
      onChange: async () => {
        const v = !licenseValidation;
        setLicenseValidation(v);
        await handleToggle('license_validation_enabled', v);
      },
      accent: 'var(--mint)',
      warning: false,
    },
    {
      title: 'Redis Cache',
      icon: <Server size={20} style={{ color: 'var(--cyan)' }} />,
      desc: 'Enable Redis for session management, rate limiting, and engine caching. Improves performance by 10-50x.',
      checked: redisEnabled,
      onChange: async () => {
        const v = !redisEnabled;
        setRedisEnabled(v);
        await handleToggle('redis_enabled', v);
      },
      accent: 'var(--cyan)',
      warning: false,
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {securityItems.map(item => (
        <div key={item.title} style={{ padding: '1.5rem', border: '1px solid var(--border)', borderRadius: '0.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
            <div style={{ flex: 1 }}>
              <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
                {item.icon} {item.title}
              </h4>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>{item.desc}</p>
            </div>
            <Toggle checked={item.checked} onChange={item.onChange} disabled={loading} accentColor={item.accent} />
          </div>
        </div>
      ))}

      {/* Maintenance Mode */}
      <div style={{ padding: '1.5rem', border: '1px solid rgba(245,158,11,0.4)', borderRadius: '0.5rem', background: 'rgba(245,158,11,0.05)' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
          <div style={{ flex: 1 }}>
            <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--amber)', display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
              <AlertTriangle size={20} /> Maintenance Mode
            </h4>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
              Enable maintenance mode to temporarily disable user access for system updates. All non-admin requests will return 503.
            </p>
          </div>
          <Toggle
            checked={maintenanceMode}
            accentColor="var(--amber)"
            disabled={loading}
            onChange={async () => {
              const v = !maintenanceMode;
              if (v && !confirm('⚠️ Enable maintenance mode? Users will not be able to access the platform.')) return;
              setMaintenanceMode(v);
              await handleToggle('maintenance_mode', v);
            }}
          />
        </div>
        {maintenanceMode && (
          <div style={{ marginTop: '1rem', padding: '0.75rem', background: 'rgba(245,158,11,0.15)', borderRadius: '0.5rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--amber)' }}>
              ⚠️ Warning: Maintenance mode is ACTIVE. Users cannot access the platform.
            </p>
          </div>
        )}
      </div>

      {msg && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--mint)', fontWeight: 600 }}>{msg}</p>}
      {error && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--red)', fontWeight: 600 }}>{error}</p>}
    </div>
  );
}

// ─── Performance Tab ──────────────────────────────────────────────────────────

function PerformanceTab() {
  const [clearing, setClearing] = useState(false);
  const [msg, setMsg] = useState('');

  const handleClearCache = async () => {
    setClearing(true); setMsg('');
    try {
      await apiClient.post('/admin/cache/clear');
      setMsg('✓ Cache cleared successfully');
    } catch (error) {
      setMsg('✗ Failed to clear cache');
      console.error('Failed to clear cache:', error);
    } finally {
      setClearing(false);
      setTimeout(() => setMsg(''), 4000);
    }
  };

  const metrics = [
    { label: 'API Response Time', value: '45ms', pct: 15, color: 'var(--mint)' },
    { label: 'CPU Usage', value: '32%', pct: 32, color: 'var(--cyan)' },
    { label: 'Memory Usage', value: '68%', pct: 68, color: 'var(--violet)' },
    { label: 'Disk I/O', value: '24%', pct: 24, color: 'var(--amber)' },
  ];

  const services = [
    { service: 'API Gateway', uptime: '99.98%' },
    { service: 'Database', uptime: '99.99%' },
    { service: 'Redis Cache', uptime: '99.95%' },
    { service: 'Compute Engines', uptime: '99.97%' },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      {/* Cache Management */}
      <div style={{ ...panelStyle, background: 'none', border: '1px solid var(--border)' }}>
        <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <RefreshCw size={20} style={{ color: 'var(--cyan)' }} /> Cache Management
        </h4>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
          {[
            { label: 'Engine Cache', value: '256 MB' },
            { label: 'Session Cache', value: '128 MB' },
            { label: 'Rate Limit Data', value: '64 MB' },
          ].map(c => (
            <div key={c.label} style={elevatedStyle}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{c.label}</span>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginTop: '0.5rem' }}>{c.value}</p>
            </div>
          ))}
        </div>
        <button
          onClick={handleClearCache}
          disabled={clearing}
          style={{
            padding: '0.75rem 1.5rem', background: 'var(--red)', color: '#fff',
            border: 'none', borderRadius: '0.5rem',
            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700,
            cursor: clearing ? 'not-allowed' : 'pointer', opacity: clearing ? 0.6 : 1,
            display: 'flex', alignItems: 'center', gap: '0.5rem',
          }}
        >
          <RefreshCw size={16} style={clearing ? { animation: 'spin 0.8s linear infinite' } : {}} />
          {clearing ? 'Clearing...' : 'Clear All Cache'}
        </button>
      </div>

      {/* Performance Metrics */}
      <div style={{ ...panelStyle, background: 'none', border: '1px solid var(--border)' }}>
        <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <BarChart3 size={20} style={{ color: 'var(--violet)' }} /> System Performance
        </h4>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
          {metrics.map(m => (
            <div key={m.label}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{m.label}</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: m.color }}>{m.value}</span>
              </div>
              <div style={{ width: '100%', background: 'var(--bg-elevated)', borderRadius: '999px', height: '0.5rem', overflow: 'hidden' }}>
                <div style={{ background: m.color, height: '100%', borderRadius: '999px', width: `${m.pct}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* System Health */}
      <div style={{ ...panelStyle, background: 'none', border: '1px solid var(--border)' }}>
        <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Activity size={20} style={{ color: 'var(--mint)' }} /> System Health
        </h4>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          {services.map(({ service, uptime }) => (
            <div key={service} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.75rem', background: 'var(--bg-elevated)', borderRadius: '0.5rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{service}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Uptime: {uptime}</span>
                <span style={{
                  padding: '0.2rem 0.75rem', background: 'rgba(16,185,129,0.15)', color: 'var(--mint)',
                  fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 600, borderRadius: '999px',
                }}>
                  healthy
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {msg && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: msg.startsWith('✓') ? 'var(--mint)' : 'var(--red)' }}>{msg}</p>}
    </div>
  );
}
