'use client';

import apiClient from '@/lib/api-client';
import { CheckCircle, Plus, Search, X, XCircle } from 'lucide-react';
import { useEffect, useState } from 'react';

const TIER_QUBIT_LABEL: Record<string, string> = {
  starter: '1,023',
  professional: '5,000,000,000',
  enterprise: '5,000,000,000',
  unlimited: '∞',
};

const TIER_COLOR: Record<string, string> = {
  starter: 'var(--text-dim)',
  professional: 'var(--cyan)',
  enterprise: 'var(--mint)',
  unlimited: 'var(--amber)',
};

interface License {
  license_key: string;
  user_id?: string;
  customer_email?: string;
  tier: string;
  status: string;
  created_at: string;
  expires_at: string | null;
}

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
    padding: '7px 12px',
    fontSize: '12px',
    outline: 'none',
    width: '100%',
  } as React.CSSProperties,
  select: {
    background: 'var(--bg-void)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    padding: '7px 12px',
    fontSize: '12px',
    outline: 'none',
    width: '100%',
  } as React.CSSProperties,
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

export default function AdminLicenses() {
  const [licenses, setLicenses] = useState<License[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [tierFilter, setTierFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');

  const [newLicense, setNewLicense] = useState({
    user_id: '',
    tier: 'starter',
    expires_in_days: 365,
    notes: ''
  });

  const fetchLicenses = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams();
      if (statusFilter) params.append('status_filter', statusFilter);
      if (tierFilter) params.append('tier_filter', tierFilter);
      const { data } = await apiClient.get(`/admin/licenses?${params}`);
      setLicenses(data.items ?? data);
    } catch (error) {
      console.error('Failed to fetch licenses:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLicenses();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, tierFilter]);

  const handleCreateLicense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const { data } = await apiClient.post('/admin/licenses/create', newLicense);
      alert(`License created: ${data.license_key}`);
      setShowCreateModal(false);
      fetchLicenses();
    } catch (error: unknown) {
      console.error('Failed to create license:', error);
      const detail = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Unknown error';
      alert(`Failed to create license: ${detail}`);
    }
  };

  const handleSuspendLicense = async (licenseKey: string) => {
    if (!confirm(`Suspend license ${licenseKey}?`)) return;
    try {
      await apiClient.post(`/admin/licenses/${licenseKey}/suspend?reason=Suspended by admin`);
      fetchLicenses();
    } catch (error) {
      console.error('Failed to suspend license:', error);
    }
  };

  const handleReactivateLicense = async (licenseKey: string) => {
    try {
      await apiClient.post(`/admin/licenses/${licenseKey}/reactivate`);
      fetchLicenses();
    } catch (error) {
      console.error('Failed to reactivate license:', error);
    }
  };

  const filteredLicenses = licenses.filter(lic => {
    const owner = lic.user_id || lic.customer_email || '';
    return (
      lic.license_key.toLowerCase().includes(searchQuery.toLowerCase()) ||
      owner.toLowerCase().includes(searchQuery.toLowerCase())
    );
  });

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'active': return <CheckCircle size={13} style={{ color: 'var(--mint)' }} />;
      case 'suspended': return <XCircle size={13} style={{ color: 'var(--red)' }} />;
      default: return null;
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20, fontFamily: 'var(--font-mono)' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div>
          <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>LICENSE MANAGEMENT</h1>
          <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>Create, manage, and monitor user licenses</p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          style={{ display: 'flex', alignItems: 'center', gap: 8, background: 'var(--cyan)', color: '#000', border: 'none', padding: '8px 16px', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}
        >
          <Plus size={14} /> CREATE LICENSE
        </button>
      </div>

      {/* Filters */}
      <div style={{ ...S.panel, padding: 12 }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
          <div style={{ position: 'relative' }}>
            <Search size={13} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              type="text"
              placeholder="Search licenses..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ ...S.input, paddingLeft: 30 }}
            />
          </div>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={S.select}>
            <option value="">ALL STATUSES</option>
            <option value="active">ACTIVE</option>
            <option value="suspended">SUSPENDED</option>
            <option value="expired">EXPIRED</option>
          </select>
          <select value={tierFilter} onChange={(e) => setTierFilter(e.target.value)} style={S.select}>
            <option value="">ALL TIERS</option>
            <option value="starter">STARTER</option>
            <option value="professional">PROFESSIONAL</option>
            <option value="enterprise">ENTERPRISE</option>
            <option value="unlimited">UNLIMITED</option>
          </select>
        </div>
      </div>

      {/* Licenses Table */}
      <div style={{ ...S.panel, overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 32, textAlign: 'center', color: 'var(--cyan)', fontSize: 12 }}>LOADING...</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  {['LICENSE KEY', 'USER', 'TIER', 'STATUS', 'MAX QUBITS', 'EXPIRES', 'ACTIONS'].map(h => (
                    <th key={h} style={S.th}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filteredLicenses.map((license) => (
                  <tr key={license.license_key}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(0,240,255,0.03)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                  >
                    <td style={{ ...S.td, color: 'var(--cyan)', fontSize: 11 }}>{license.license_key}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{license.user_id || license.customer_email || '—'}</td>
                    <td style={S.td}>
                      <span style={{
                        padding: '2px 8px',
                        fontSize: 10,
                        border: `1px solid ${TIER_COLOR[license.tier] ?? 'var(--border)'}`,
                        color: TIER_COLOR[license.tier] ?? 'var(--text-dim)',
                        textTransform: 'uppercase',
                        letterSpacing: '0.08em',
                      }}>
                        {license.tier}
                      </span>
                    </td>
                    <td style={S.td}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        {getStatusIcon(license.status)}
                        <span style={{
                          color: license.status === 'active' ? 'var(--mint)' : license.status === 'suspended' ? 'var(--red)' : 'var(--text-dim)',
                          fontSize: 11, textTransform: 'uppercase',
                        }}>{license.status}</span>
                      </div>
                    </td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{TIER_QUBIT_LABEL[license.tier] ?? '—'}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>
                      {license.expires_at ? new Date(license.expires_at).toLocaleDateString() : 'NEVER'}
                    </td>
                    <td style={S.td}>
                      {license.status === 'active' ? (
                        <button
                          onClick={() => handleSuspendLicense(license.license_key)}
                          style={{ background: 'none', border: 'none', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}
                        >
                          SUSPEND
                        </button>
                      ) : (
                        <button
                          onClick={() => handleReactivateLicense(license.license_key)}
                          style={{ background: 'none', border: 'none', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}
                        >
                          REACTIVATE
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create License Modal */}
      {showCreateModal && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50 }}>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', width: '100%', maxWidth: 480, margin: 16, fontFamily: 'var(--font-mono)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
              <h2 style={{ color: 'var(--cyan)', fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>CREATE NEW LICENSE</h2>
              <button onClick={() => setShowCreateModal(false)} style={{ background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateLicense} style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div>
                <label style={{ display: 'block', color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 6 }}>USER ID</label>
                <input
                  type="text" required
                  value={newLicense.user_id}
                  onChange={(e) => setNewLicense({ ...newLicense, user_id: e.target.value })}
                  style={S.input}
                />
              </div>

              <div>
                <label style={{ display: 'block', color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 6 }}>TIER</label>
                <select
                  value={newLicense.tier}
                  onChange={(e) => setNewLicense({ ...newLicense, tier: e.target.value })}
                  style={S.select}
                >
                  <option value="starter">STARTER ($1K/month)</option>
                  <option value="professional">PROFESSIONAL ($5K/month)</option>
                  <option value="enterprise">ENTERPRISE ($25K/month)</option>
                  <option value="unlimited">UNLIMITED ($100K/month)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 6 }}>VALID FOR (DAYS)</label>
                <input
                  type="number" required
                  value={newLicense.expires_in_days}
                  onChange={(e) => setNewLicense({ ...newLicense, expires_in_days: parseInt(e.target.value) })}
                  style={S.input}
                />
              </div>

              <div style={{ display: 'flex', gap: 10, paddingTop: 4 }}>
                <button type="button" onClick={() => setShowCreateModal(false)}
                  style={{ flex: 1, padding: '8px 16px', background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase' }}>
                  CANCEL
                </button>
                <button type="submit"
                  style={{ flex: 1, padding: '8px 16px', background: 'var(--cyan)', border: 'none', color: '#000', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                  CREATE LICENSE
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
