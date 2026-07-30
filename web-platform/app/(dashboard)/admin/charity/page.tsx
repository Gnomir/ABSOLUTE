'use client';

import apiClient from '@/lib/api-client';
import {
  DollarSign,
  Heart,
  Shield,
  TrendingUp,
} from 'lucide-react';
import { useEffect, useState } from 'react';

interface CharityStats {
  total_revenue_cents: number;
  charity_allocated_cents: number;
  charity_percentage: number;
  charity_fund: string;
  summary: {
    total_revenue: number | null;
    total_donated: number | null;
    allocation_count: number | null;
  };
  recent_allocations: Array<{
    id: number;
    total_revenue: number;
    charity_amount: number;
    charity_percent: number;
    charity_fund: string;
    allocation_date: string;
  }>;
  timestamp: string;
}

const S = {
  panel: {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    fontFamily: 'var(--font-mono)',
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

export default function AdminCharity() {
  const [stats, setStats] = useState<CharityStats | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchCharityStats = async () => {
    try {
      setLoading(true);
      const { data } = await apiClient.get('/admin/charity/stats');
      setStats(data);
    } catch (error) {
      console.error('Failed to fetch charity stats:', error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCharityStats();
  }, []);

  const formatCurrency = (cents: number) =>
    new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);

  const formatDate = (iso: string) =>
    new Date(iso).toLocaleDateString('en-US', {
      year: 'numeric', month: 'long', day: 'numeric',
      hour: '2-digit', minute: '2-digit'
    });

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh', fontFamily: 'var(--font-mono)', flexDirection: 'column', gap: 12 }}>
        <Heart size={24} style={{ color: 'var(--cyan)', animation: 'pulse 1.5s ease-in-out infinite' }} />
        <span style={{ color: 'var(--text-dim)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.1em' }}>LOADING CHARITY REPORT...</span>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20, fontFamily: 'var(--font-mono)' }}>
      {/* Header */}
      <div>
        <h1 style={{ color: 'var(--cyan)', fontSize: 20, textTransform: 'uppercase', letterSpacing: '0.15em', margin: 0 }}>CHARITY REPORT</h1>
        <p style={{ color: 'var(--text-dim)', fontSize: 12, marginTop: 4 }}>Track 60% charity allocations to ZSU</p>
      </div>

      {/* Mission Statement */}
      <div style={{ ...S.panel, padding: 24, borderLeft: '3px solid var(--cyan)' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 16 }}>
          <Heart size={28} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
          <div>
            <h2 style={{ color: 'var(--cyan)', fontSize: 14, textTransform: 'uppercase', letterSpacing: '0.1em', margin: '0 0 10px' }}>
              MISSION: SUPPORTING UKRAINE&apos;S ARMED FORCES
            </h2>
            <p style={{ color: 'var(--text-primary)', fontSize: 12, lineHeight: 1.6, margin: 0 }}>
              A.B.S.O.L.U.T.E. is committed to donating <strong style={{ color: 'var(--mint)' }}>60% of all revenue</strong> to the
              Come Back Alive Foundation (ZSU) — Ukraine&apos;s largest and most trusted charity
              supporting the Armed Forces. Every computation, every license, every subscription
              directly contributes to protecting lives and securing freedom.
            </p>
          </div>
        </div>
      </div>

      {/* Stats Grid */}
      {stats && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
            {[
              { icon: <DollarSign size={20} style={{ color: 'var(--mint)' }} />, val: formatCurrency(stats.total_revenue_cents), label: 'TOTAL REVENUE GENERATED', sub: 'All time' },
              { icon: <Heart size={20} style={{ color: 'var(--cyan)' }} />, val: formatCurrency(stats.charity_allocated_cents), label: 'DONATED TO ZSU', sub: '60% allocation', valColor: 'var(--cyan)' },
              { icon: <TrendingUp size={20} style={{ color: 'var(--mint)' }} />, val: String(stats.summary.allocation_count || 0), label: 'CHARITY ALLOCATIONS MADE', sub: 'Transparency' },
            ].map(({ icon, val, label, sub, valColor }) => (
              <div key={label} style={{ ...S.panel, padding: 16 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
                  {icon}
                  <span style={{ color: 'var(--text-dim)', fontSize: 10 }}>{sub}</span>
                </div>
                <div style={{ color: valColor ?? 'var(--text-primary)', fontSize: 22, marginBottom: 4 }}>{val}</div>
                <div style={{ color: 'var(--text-dim)', fontSize: 10, textTransform: 'uppercase', letterSpacing: '0.08em' }}>{label}</div>
              </div>
            ))}
          </div>

          {/* Fund Details */}
          <div style={{ ...S.panel, padding: 20 }}>
            <h3 style={{ color: 'var(--cyan)', fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.1em', display: 'flex', alignItems: 'center', gap: 8, margin: '0 0 16px' }}>
              <Shield size={16} /> CHARITY FUND DETAILS
            </h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
              {[
                { label: 'FUND NAME', val: stats.charity_fund, valColor: 'var(--text-primary)' },
                { label: 'ALLOCATION PERCENTAGE', val: `${stats.charity_percentage}%`, valColor: 'var(--mint)' },
                { label: 'TOTAL REVENUE (FROM ALLOCATIONS)', val: formatCurrency((stats.summary.total_revenue || 0) * 100), valColor: 'var(--text-primary)' },
                { label: 'TOTAL DONATED (FROM ALLOCATIONS)', val: formatCurrency((stats.summary.total_donated || 0) * 100), valColor: 'var(--cyan)' },
              ].map(({ label, val, valColor }) => (
                <div key={label}>
                  <div style={{ color: 'var(--text-dim)', fontSize: 10 }}>{label}</div>
                  <div style={{ color: valColor, fontSize: 14, marginTop: 4 }}>{val}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Allocations */}
          <div style={{ ...S.panel, overflow: 'hidden' }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid var(--border)' }}>
              <h3 style={{ color: 'var(--cyan)', fontSize: 13, textTransform: 'uppercase', letterSpacing: '0.1em', margin: 0 }}>RECENT CHARITY ALLOCATIONS</h3>
            </div>

            {stats.recent_allocations.length === 0 ? (
              <div style={{ padding: 32, textAlign: 'center', color: 'var(--text-dim)', fontSize: 12 }}>
                NO CHARITY ALLOCATIONS RECORDED YET. ALLOCATIONS ARE CREATED AUTOMATICALLY WHEN REVENUE IS RECEIVED.
              </div>
            ) : (
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                  <thead>
                    <tr>
                      {['DATE', 'REVENUE', 'CHARITY AMOUNT', 'PERCENTAGE', 'FUND'].map(h => (
                        <th key={h} style={S.th}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {stats.recent_allocations.map((allocation) => (
                      <tr key={allocation.id}
                        onMouseEnter={e => (e.currentTarget.style.background = 'rgba(0,240,255,0.03)')}
                        onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                      >
                        <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11 }}>{formatDate(allocation.allocation_date)}</td>
                        <td style={{ ...S.td, color: 'var(--text-primary)' }}>{formatCurrency(allocation.total_revenue * 100)}</td>
                        <td style={{ ...S.td, color: 'var(--cyan)', fontWeight: 600 }}>{formatCurrency(allocation.charity_amount * 100)}</td>
                        <td style={{ ...S.td, color: 'var(--mint)' }}>{allocation.charity_percent}%</td>
                        <td style={{ ...S.td, color: 'var(--text-dim)', fontSize: 11 }}>{allocation.charity_fund}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Transparency Note */}
          <div style={{ ...S.panel, padding: 20, borderLeft: '3px solid var(--mint)' }}>
            <h3 style={{ color: 'var(--mint)', fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.1em', margin: '0 0 10px' }}>
              TRANSPARENCY &amp; ACCOUNTABILITY
            </h3>
            <p style={{ color: 'var(--text-dim)', fontSize: 12, lineHeight: 1.6, margin: 0 }}>
              All charity allocations are tracked in our database with complete transparency.
              Every donation is recorded with timestamp, amount, and recipient fund information.
              We are committed to maintaining the highest standards of accountability in our
              mission to support Ukraine&apos;s defense forces.
            </p>
          </div>

          {/* Last Updated */}
          <div style={{ textAlign: 'center', color: 'var(--text-dim)', fontSize: 11 }}>
            LAST UPDATED: {new Date(stats.timestamp).toLocaleString()}
          </div>
        </>
      )}
    </div>
  );
}
