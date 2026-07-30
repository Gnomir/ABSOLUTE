'use client';

import apiClient from '@/lib/api-client';
import {
  AlertCircle,
  CheckCircle,
  Clock,
  Loader2,
  Search,
  Server,
  XCircle,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

interface ComputeJob {
  job_id: string;
  user_id: string;
  problem_type: string;
  qubit_count: number;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  engine_used?: string;
  progress: number;
  execution_time_ms?: number;
  ops_per_sec?: number;
  created_at: string;
  started_at?: string;
  completed_at?: string;
  error_message?: string;
}

interface JobStats {
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  avg_execution_time_ms: number | null;
  avg_ops_per_sec: number | null;
  total_execution_time_ms: number | null;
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
    fontSize: '11px',
    fontFamily: 'var(--font-mono)',
    padding: '8px 12px',
    borderBottom: '1px solid var(--border)',
  } as React.CSSProperties,
};

function statusBadge(status: string) {
  const map: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
    running: { color: 'var(--cyan)', icon: <Loader2 size={10} style={{ animation: 'spin 1s linear infinite' }} />, label: 'RUNNING' },
    queued: { color: 'var(--amber)', icon: <Clock size={10} />, label: 'QUEUED' },
    completed: { color: 'var(--mint)', icon: <CheckCircle size={10} />, label: 'COMPLETED' },
    failed: { color: 'var(--red)', icon: <AlertCircle size={10} />, label: 'FAILED' },
    cancelled: { color: 'var(--text-dim)', icon: <XCircle size={10} />, label: 'CANCELLED' },
  };
  const s = map[status];
  if (!s) return <span style={{ color: 'var(--text-dim)', fontSize: 10 }}>{status.toUpperCase()}</span>;
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: s.color, fontSize: 10, border: `1px solid ${s.color}`, padding: '2px 6px' }}>
      {s.icon} {s.label}
    </span>
  );
}

function engineLabel(name?: string) {
  if (!name) return 'ROUTING...';
  if (name.toLowerCase().includes('rust') || name.toLowerCase().includes('native')) return 'E1: RUST NATIVE';
  if (name.toLowerCase().includes('sovereign') || name.toLowerCase().includes('unlimited')) return 'E3: UNLIMITED';
  return 'E2: WASM LOG-TENSOR';
}

function formatTime(iso?: string) {
  if (!iso) return '—';
  const d = new Date(iso);
  const diff = Math.round((Date.now() - d.getTime()) / 1000);
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
  return `${Math.round(diff / 86400)}d ago`;
}

const PAGE_SIZE = 50;

export default function AdminJobs() {
  const [jobs, setJobs] = useState<ComputeJob[]>([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState<JobStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [userIdFilter, setUserIdFilter] = useState('');
  const [offset, setOffset] = useState(0);
  const [selectedJob, setSelectedJob] = useState<ComputeJob | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchJobs = useCallback(async (search: string, off: number) => {
    try {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(off) });
      if (statusFilter) params.append('status_filter', statusFilter);
      if (userIdFilter) params.append('user_id', userIdFilter);
      if (search) params.append('search', search);
      const { data } = await apiClient.get(`/admin/jobs?${params}`);
      setJobs(data.items ?? data);
      setTotal(data.total ?? data.length);
    } catch (error) {
      console.error('Failed to fetch jobs:', error);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, userIdFilter]);

  const fetchStats = async () => {
    try {
      const { data } = await apiClient.get('/admin/jobs/stats');
      setStats(data);
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    }
  };

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => {
      setOffset(0);
      fetchJobs(searchQuery, 0);
    }, 400);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [searchQuery, fetchJobs]);

  useEffect(() => {
    setOffset(0);
    fetchJobs(searchQuery, 0);
    fetchStats();
    const interval = setInterval(() => { fetchJobs(searchQuery, offset); fetchStats(); }, 10000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, userIdFilter]);

  useEffect(() => { fetchJobs(searchQuery, offset); }, [offset, fetchJobs, searchQuery]);

  const totalPages = Math.ceil(total / PAGE_SIZE);
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const successRate = stats && stats.total_jobs > 0 ? ((stats.completed_jobs / stats.total_jobs) * 100).toFixed(1) : '0';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20, fontFamily: 'var(--font-mono)' }}>
      {/* Header */}
      <div>
        <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>JOB MONITORING</h1>
        <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>Monitor all compute jobs across users</p>
      </div>

      {/* Stats */}
      {stats && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
          {[
            { icon: <Server size={16} style={{ color: 'var(--cyan)' }} />, val: stats.total_jobs, label: 'TOTAL JOBS' },
            { icon: <CheckCircle size={16} style={{ color: 'var(--mint)' }} />, val: `${successRate}%`, label: 'SUCCESS RATE' },
            { icon: <Clock size={16} style={{ color: 'var(--cyan)' }} />, val: stats.avg_execution_time_ms ? `${(stats.avg_execution_time_ms / 1000).toFixed(2)}s` : '—', label: 'AVG DURATION' },
            { icon: <Loader2 size={16} style={{ color: 'var(--amber)' }} />, val: stats.avg_ops_per_sec ? `${(stats.avg_ops_per_sec / 1_000_000).toFixed(1)}M` : '0', label: 'OPS/SEC AVG' },
          ].map(({ icon, val, label }) => (
            <div key={label} style={{ ...S.panel, padding: 16 }}>
              <div style={{ marginBottom: 10 }}>{icon}</div>
              <div style={{ color: 'var(--text-primary)', fontSize: 20, marginBottom: 4 }}>{val}</div>
              <div style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.08em' }}>{label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Filters */}
      <div style={{ ...S.panel, padding: 12 }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
          <div style={{ position: 'relative' }}>
            <Search size={13} style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input type="text" placeholder="Search jobs..." value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} style={{ ...S.input, paddingLeft: 30 }} />
          </div>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} style={S.select}>
            <option value="">ALL STATUSES</option>
            <option value="queued">QUEUED</option>
            <option value="running">RUNNING</option>
            <option value="completed">COMPLETED</option>
            <option value="failed">FAILED</option>
            <option value="cancelled">CANCELLED</option>
          </select>
          <input type="text" placeholder="Filter by User ID" value={userIdFilter} onChange={(e) => setUserIdFilter(e.target.value)} style={S.input} />
        </div>
      </div>

      {/* Jobs Table */}
      <div style={{ ...S.panel, overflow: 'hidden' }}>
        {loading ? (
          <div style={{ padding: 32, textAlign: 'center', color: 'var(--cyan)', fontSize: 12 }}>
            <Loader2 size={20} style={{ animation: 'spin 1s linear infinite', color: 'var(--cyan)' }} />
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr>
                  {['JOB ID', 'USER', 'TYPE', 'QUBITS', 'ENGINE', 'STATUS', 'DURATION', 'CREATED', 'ACTIONS'].map(h => (
                    <th key={h} style={S.th}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.job_id}
                    style={{ cursor: 'pointer' }}
                    onClick={() => setSelectedJob(job)}
                    onMouseEnter={e => (e.currentTarget.style.background = 'rgba(0,240,255,0.03)')}
                    onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                  >
                    <td style={{ ...S.td, color: 'var(--cyan)' }}>...{job.job_id.slice(-8).toUpperCase()}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{job.user_id}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{job.problem_type}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{job.qubit_count.toLocaleString()}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 10 }}>{engineLabel(job.engine_used)}</td>
                    <td style={S.td}>{statusBadge(job.status)}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{job.execution_time_ms ? `${(job.execution_time_ms / 1000).toFixed(2)}s` : '—'}</td>
                    <td style={{ ...S.td, color: 'var(--text-dim)' }}>{formatTime(job.created_at)}</td>
                    <td style={S.td}>
                      <button onClick={(e) => { e.stopPropagation(); setSelectedJob(job); }}
                        style={{ background: 'none', border: 'none', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: 10, cursor: 'pointer', textTransform: 'uppercase' }}>
                        VIEW
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 16px', borderTop: '1px solid var(--border)' }}>
            <span style={{ color: 'var(--text-dim)', fontSize: 11 }}>PAGE {currentPage} OF {totalPages} ({total.toLocaleString()} JOBS)</span>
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
        {!loading && jobs.length === 0 && (
          <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-dim)', fontSize: 12 }}>NO JOBS FOUND MATCHING YOUR FILTERS</div>
        )}
      </div>

      {/* Job Details Modal */}
      {selectedJob && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, padding: 16 }}>
          <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', maxWidth: 720, width: '100%', maxHeight: '90vh', overflowY: 'auto', fontFamily: 'var(--font-mono)' }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <h2 style={{ color: 'var(--cyan)', fontSize: 14, textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>JOB DETAILS</h2>
              <button onClick={() => setSelectedJob(null)} style={{ background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
                <XCircle size={18} />
              </button>
            </div>

            <div style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
              {/* Job Info */}
              <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 12 }}>JOB INFORMATION</h3>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                  {[
                    { label: 'JOB ID', val: selectedJob.job_id },
                    { label: 'USER ID', val: selectedJob.user_id },
                    { label: 'PROBLEM TYPE', val: selectedJob.problem_type },
                    { label: 'QUBIT COUNT', val: selectedJob.qubit_count.toLocaleString() },
                    { label: 'ENGINE', val: engineLabel(selectedJob.engine_used) },
                  ].map(({ label, val }) => (
                    <div key={label}>
                      <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>{label}</div>
                      <div style={{ color: 'var(--text-primary)', fontSize: 12, marginTop: 2 }}>{val}</div>
                    </div>
                  ))}
                  <div>
                    <div style={{ color: 'var(--text-dim)', fontSize: 10, marginBottom: 4 }}>STATUS</div>
                    {statusBadge(selectedJob.status)}
                  </div>
                </div>
              </div>

              {/* Performance */}
              <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 12 }}>PERFORMANCE METRICS</h3>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
                  {[
                    { label: 'DURATION', val: selectedJob.execution_time_ms ? `${(selectedJob.execution_time_ms / 1000).toFixed(2)}s` : 'NOT STARTED' },
                    { label: 'OPS/SEC', val: selectedJob.ops_per_sec ? `${(selectedJob.ops_per_sec / 1_000_000).toFixed(1)}M` : '—' },
                    { label: 'PROGRESS', val: selectedJob.progress > 0 ? `${selectedJob.progress.toFixed(0)}%` : '—' },
                  ].map(({ label, val }) => (
                    <div key={label}>
                      <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>{label}</div>
                      <div style={{ color: 'var(--cyan)', fontSize: 16, marginTop: 2 }}>{val}</div>
                    </div>
                  ))}
                </div>
                {selectedJob.progress > 0 && (
                  <div style={{ marginTop: 12, background: 'var(--bg-panel)', height: 4 }}>
                    <div style={{ width: `${selectedJob.progress}%`, height: '100%', background: 'var(--cyan)' }} />
                  </div>
                )}
              </div>

              {/* Timeline */}
              <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--border)' }}>
                <h3 style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 12 }}>TIMELINE</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {[
                    { label: 'CREATED', val: new Date(selectedJob.created_at).toLocaleString() },
                    ...(selectedJob.started_at ? [{ label: 'STARTED', val: new Date(selectedJob.started_at).toLocaleString() }] : []),
                    ...(selectedJob.completed_at ? [{ label: 'COMPLETED', val: new Date(selectedJob.completed_at).toLocaleString() }] : []),
                  ].map(({ label, val }) => (
                    <div key={label} style={{ display: 'flex', justifyContent: 'space-between' }}>
                      <span style={{ color: 'var(--text-dim)', fontSize: 11 }}>{label}:</span>
                      <span style={{ color: 'var(--text-primary)', fontSize: 11 }}>{val}</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Error */}
              {selectedJob.error_message && (
                <div style={{ background: 'var(--bg-void)', padding: 16, border: '1px solid var(--red)', borderLeft: '3px solid var(--red)' }}>
                  <h3 style={{ color: 'var(--red)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.1em', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <AlertCircle size={12} /> ERROR
                  </h3>
                  <p style={{ color: 'var(--red)', fontSize: 11 }}>{selectedJob.error_message}</p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
