'use client';
import { ShieldCheck, ShieldX } from 'lucide-react';
import type { VerifyResult } from '@/hooks/usePipeline';

interface Props {
  verify: VerifyResult | null;
  className?: string;
}

export function VerificationBadge({ verify }: Props) {
  if (!verify) return null;

  const ok = verify.verified;
  const certaintyPct = (verify.certainty * 100).toFixed(2);
  const transport = verify.transport.includes('(')
    ? verify.transport.split('(')[1].replace(')', '')
    : verify.transport;

  return (
    <div style={{
      background: ok ? 'var(--mint-dim)' : 'rgba(239,68,68,0.08)',
      border: `1px solid ${ok ? 'var(--mint)' : 'var(--red)'}`,
      padding: '0.75rem 1rem',
    }}>
      {/* Header row */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.6rem' }}>
        {ok
          ? <ShieldCheck size={14} style={{ color: 'var(--mint)', flexShrink: 0 }} />
          : <ShieldX     size={14} style={{ color: 'var(--red)',  flexShrink: 0 }} />
        }
        <span style={{
          fontFamily: 'var(--font-mono)',
          fontSize: '0.7rem',
          fontWeight: 700,
          letterSpacing: '0.08em',
          color: ok ? 'var(--mint)' : 'var(--red)',
          textTransform: 'uppercase',
        }}>
          holomisha Ψ — {verify.verdict}
        </span>
        <span style={{
          fontFamily: 'var(--font-mono)',
          fontSize: '0.55rem',
          letterSpacing: '0.08em',
          padding: '0.1rem 0.4rem',
          border: `1px solid ${ok ? 'rgba(0,255,133,0.3)' : 'rgba(239,68,68,0.3)'}`,
          color: ok ? 'var(--mint)' : 'var(--red)',
          marginLeft: 'auto',
        }}>
          {verify.complexity}
        </span>
      </div>

      {/* Metrics grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(3, 1fr)',
        gap: '0.4rem 1rem',
      }}>
        <MetricRow label="CERTAINTY"   value={`${certaintyPct}%`}    highlight={ok} />
        <MetricRow label="TRANSPORT"   value={transport.toUpperCase()} />
        <MetricRow label="COMPLEXITY"  value="O(√N)" highlight={ok} />
      </div>

      {/* Certificate line */}
      {verify.certificate_id && (
        <div style={{
          marginTop: '0.6rem',
          paddingTop: '0.6rem',
          borderTop: `1px solid ${ok ? 'rgba(0,255,133,0.2)' : 'rgba(239,68,68,0.2)'}`,
          display: 'flex',
          alignItems: 'center',
          gap: '0.5rem',
        }}>
          <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.52rem',
            letterSpacing: '0.1em',
            color: 'var(--text-dim)',
          }}>
            EU AI ACT 2026
          </span>
          <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.52rem',
            letterSpacing: '0.06em',
            color: ok ? 'var(--mint)' : 'var(--text-secondary)',
          }}>
            {verify.certificate_id.slice(0, 24)}…
          </span>
        </div>
      )}
    </div>
  );
}

function MetricRow({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '0.5rem',
        letterSpacing: '0.12em',
        color: 'var(--text-dim)',
        marginBottom: '0.1rem',
      }}>
        {label}
      </div>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '0.65rem',
        fontWeight: 600,
        letterSpacing: '0.06em',
        color: highlight ? 'var(--mint)' : 'var(--text-secondary)',
      }}>
        {value}
      </div>
    </div>
  );
}
