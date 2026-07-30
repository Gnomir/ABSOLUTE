'use client';

import apiClient from '@/lib/api-client';
import { CheckCircle, ChevronLeft, ChevronRight, Eye, Search, X, XCircle } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';

interface User {
  user_id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

const PAGE_SIZE = 50;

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

export default function AdminUsers() {
  const [users, setUsers] = useState<User[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [offset, setOffset] = useState(0);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [selectedUser, setSelectedUser] = useState<any>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchUsers = useCallback(async (search: string, off: number) => {
    try {
      setLoading(true);
      const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(off) });
      if (search) params.append('search', search);
      const { data } = await apiClient.get(`/admin/users?${params}`);
      setUsers(data.items ?? data);
      setTotal(data.total ?? data.length);
    } catch (error) {
      console.error('Failed to fetch users:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      setOffset(0);
      fetchUsers(searchQuery, 0);
    }, 400);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [searchQuery, fetchUsers]);

  useEffect(() => {
    fetchUsers(searchQuery, offset);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [offset]);

  const handleViewUser = async (userId: string) => {
    try {
      const { data } = await apiClient.get(`/admin/users/${userId}`);
      setSelectedUser(data);
    } catch (error) {
      console.error('Failed to fetch user details:', error);
    }
  };

  const handleSuspendUser = async (userId: string) => {
    if (!confirm(`Suspend user ${userId}?`)) return;
    try {
      await apiClient.post(`/admin/users/${userId}/suspend?reason=Suspended by admin`);
      fetchUsers(searchQuery, offset);
    } catch (error) {
      console.error('Failed to suspend user:', error);
    }
  };

  const handleActivateUser = async (userId: string) => {
    if (!confirm(`Reactivate user ${userId}?`)) return;
    try {
      await apiClient.post(`/admin/users/${userId}/activate`);
      fetchUsers(searchQuery, offset);
    } catch (error) {
      console.error('Failed to activate user:', error);
    }
  };

  const totalPages = Math.ceil(total / PAGE_SIZE);
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20, fontFamily: 'var(--font-mono)' }}>
      {/* Header */}
      <div>
        <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>USER MANAGEMENT</h1>
        <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>
          View and manage user accounts ({total.toLocaleString()} total)
        </p>
      </div>

      {/* Search */}
      <div style={{ ...S.panel, padding: 12 }}>
        <div style={{ position: 'relative' }}>
          <Search size={14} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
          <input
            type="text"
            placeholder="Search by email…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{ ...S.input, paddingLeft: 32 }}
          />
        </div>
      </div>

      {/* Users Table */}
      <div style={{ ...S.panel, overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 32, textAlign: 'center', color: 'var(--cyan)', fontSize: 12 }}>LOADING...</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  {['USER ID', 'EMAIL', 'ROLE', 'STATUS', 'CREATED', 'ACTIONS'].map(h => (
                    <th key={h} style={S.th}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={user.user_id}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(0,240,255,0.03)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                  >
                    <td style={{ ...S.td, color: 'var(--cyan)' }}>{user.user_id}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{user.email}</td>
                    <td style={S.td}>
                      <span style={{
                        padding: '2px 8px',
                        fontSize: 10,
                        border: `1px solid ${user.role === 'admin' ? 'var(--cyan)' : 'var(--border)'}`,
                        color: user.role === 'admin' ? 'var(--cyan)' : 'var(--text-dim)',
                        textTransform: 'uppercase',
                        letterSpacing: '0.08em',
                      }}>
                        {user.role}
                      </span>
                    </td>
                    <td style={S.td}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        {user.is_active
                          ? <CheckCircle size={13} style={{ color: 'var(--mint)' }} />
                          : <XCircle size={13} style={{ color: 'var(--red)' }} />}
                        <span style={{ color: user.is_active ? 'var(--mint)' : 'var(--red)', fontSize: 11 }}>
                          {user.is_active ? 'ACTIVE' : 'SUSPENDED'}
                        </span>
                      </div>
                    </td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>
                      {new Date(user.created_at).toLocaleDateString()}
                    </td>
                    <td style={S.td}>
                      <div style={{ display: 'flex', gap: 12 }}>
                        <button onClick={() => handleViewUser(user.user_id)}
                          style={{ display: 'flex', alignItems: 'center', gap: 4, background: 'none', border: 'none', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                          <Eye size={12} /> VIEW
                        </button>
                        {user.is_active ? (
                          <button onClick={() => handleSuspendUser(user.user_id)}
                            style={{ background: 'none', border: 'none', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                            SUSPEND
                          </button>
                        ) : (
                          <button onClick={() => handleActivateUser(user.user_id)}
                            style={{ background: 'none', border: 'none', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: 11, cursor: 'pointer', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                            ACTIVATE
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {users.length === 0 && (
                  <tr>
                    <td colSpan={6} style={{ ...S.td, textAlign: 'center', color: 'var(--text-dim)', padding: 32 }}>NO USERS FOUND</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 16px', borderTop: '1px solid var(--border)' }}>
            <span style={{ color: 'var(--text-dim)', fontSize: 11 }}>
              PAGE {currentPage} OF {totalPages} ({total.toLocaleString()} USERS)
            </span>
            <div style={{ display: 'flex', gap: 8 }}>
              <button onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} disabled={offset === 0}
                style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-primary)', padding: '4px 8px', cursor: offset === 0 ? 'not-allowed' : 'pointer', opacity: offset === 0 ? 0.4 : 1 }}>
                <ChevronLeft size={14} />
              </button>
              <button onClick={() => setOffset(offset + PAGE_SIZE)} disabled={offset + PAGE_SIZE >= total}
                style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-primary)', padding: '4px 8px', cursor: offset + PAGE_SIZE >= total ? 'not-allowed' : 'pointer', opacity: offset + PAGE_SIZE >= total ? 0.4 : 1 }}>
                <ChevronRight size={14} />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* User Details Modal */}
      {selectedUser && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50 }}>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', width: '100%', maxWidth: 640, margin: 16, maxHeight: '80vh', overflowY: 'auto', fontFamily: 'var(--font-mono)' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
              <h2 style={{ color: 'var(--cyan)', fontSize: 14, textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>USER DETAILS</h2>
              <button onClick={() => setSelectedUser(null)} style={{ background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
                <X size={18} />
              </button>
            </div>
            <div style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
              {/* User Info */}
              <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 12 }}>USER INFORMATION</h3>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  {[
                    { label: 'USER ID', val: selectedUser.user?.user_id },
                    { label: 'EMAIL', val: selectedUser.user?.email },
                    { label: 'ROLE', val: selectedUser.user?.role?.toUpperCase() },
                    { label: 'STATUS', val: selectedUser.user?.is_active ? 'ACTIVE' : 'SUSPENDED' },
                  ].map(({ label, val }) => (
                    <div key={label}>
                      <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>{label}</div>
                      <div style={{ color: 'var(--text-primary)', fontSize: 12, marginTop: 2 }}>{val}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Licenses */}
              <div>
                <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 8 }}>
                  LICENSES ({selectedUser.licenses?.length ?? 0})
                </h3>
                {selectedUser.licenses?.map((lic: { license_key: string; status: string; tier: string; max_qubits: number }) => (
                  <div key={lic.license_key} style={{ background: 'var(--bg-void)', padding: 12, border: '1px solid var(--border)', marginBottom: 6 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ color: 'var(--cyan)', fontSize: 11 }}>{lic.license_key}</span>
                      <span style={{ color: lic.status === 'active' ? 'var(--mint)' : 'var(--red)', fontSize: 10, textTransform: 'uppercase' }}>{lic.status}</span>
                    </div>
                    <p style={{ color: 'var(--text-dim)', fontSize: 11, marginTop: 4 }}>TIER: {lic.tier?.toUpperCase()} | MAX QUBITS: {lic.max_qubits?.toLocaleString()}</p>
                  </div>
                ))}
              </div>

              {/* Stats */}
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                  <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>TOTAL JOBS</div>
                  <div style={{ color: 'var(--cyan)', fontSize: 24, marginTop: 4 }}>{selectedUser.job_count ?? 0}</div>
                </div>
                <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                  <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>SUBSCRIPTION</div>
                  <div style={{ color: 'var(--text-primary)', fontSize: 16, marginTop: 4, textTransform: 'uppercase' }}>{selectedUser.subscription?.plan ?? 'NONE'}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
