'use client';
import React from 'react';
import { Cpu, BrainCircuit, ShieldCheck, Loader2 } from 'lucide-react';
import type { PipelineStep, StepStatus } from '@/hooks/usePipeline';

const STEPS_META = [
  { Icon: Cpu,          label: 'O(1) COMPUTE',   sublabel: 'RUST NATIVE'     },
  { Icon: BrainCircuit, label: 'O(√N) VERIFY',   sublabel: 'holomisha Ψ'     },
  { Icon: ShieldCheck,  label: 'EU AI ACT CERT', sublabel: 'SHA-256 SEALED'  },
] as const;

function stepColors(status: StepStatus) {
  switch (status) {
    case 'active': return { border: 'var(--cyan)',  bg: 'var(--cyan-dim)',  color: 'var(--cyan)',  glow: '0 0 12px rgba(0,240,255,0.4)' };
    case 'done':   return { border: 'var(--mint)',  bg: 'var(--mint-dim)', color: 'var(--mint)',  glow: '0 0 10px rgba(0,255,133,0.35)' };
    case 'error':  return { border: 'var(--red)',   bg: 'rgba(239,68,68,0.10)', color: 'var(--red)', glow: 'none' };
    default:       return { border: 'var(--border)', bg: 'transparent',    color: 'var(--text-dim)', glow: 'none' };
  }
}

function StepIcon({ status, Icon }: { status: StepStatus; Icon: React.ElementType }) {
  const c = stepColors(status);
  return (
    <div style={{
      width: '2.5rem',
      height: '2.5rem',
      border: `1px solid ${c.border}`,
      background: c.bg,
      boxShadow: c.glow,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      flexShrink: 0,
      position: 'relative',
      transition: 'all 0.25s',
    }}>
      {status === 'active'
        ? <Loader2 size={14} style={{ color: c.color, animation: 'spin 1s linear infinite' }} />
        : <Icon size={14} style={{ color: c.color }} />
      }
      {status === 'active' && (
        <div style={{
          position: 'absolute',
          inset: '-3px',
          border: `1px solid ${c.border}`,
          opacity: 0.4,
          animation: 'pulse-cyan 1.5s ease-out infinite',
        }} />
      )}
    </div>
  );
}

function Connector({ fromStatus }: { fromStatus: StepStatus }) {
  const active = fromStatus === 'active' || fromStatus === 'done';
  const error  = fromStatus === 'error';
  return (
    <div style={{
      flex: 1,
      height: '1px',
      marginTop: '1.25rem',
      background: error ? 'var(--red)' : active ? 'var(--cyan)' : 'var(--border)',
      opacity: error ? 0.7 : active ? 1 : 0.5,
      transition: 'background 0.5s, opacity 0.5s',
    }} />
  );
}

interface Props {
  steps: { compute: PipelineStep; verify: PipelineStep; certify: PipelineStep };
  className?: string;
}

export function PipelineProgress({ steps }: Props) {
  const list = [
    { step: steps.compute, ...STEPS_META[0] },
    { step: steps.verify,  ...STEPS_META[1] },
    { step: steps.certify, ...STEPS_META[2] },
  ];

  return (
    <div style={{
      background: 'var(--bg-void)',
      border: '1px solid var(--border)',
      padding: '0.875rem 1rem',
    }}>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '0.55rem',
        fontWeight: 700,
        letterSpacing: '0.18em',
        color: 'var(--text-dim)',
        marginBottom: '0.875rem',
      }}>
        COMPUTATION PIPELINE
      </div>

      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 0 }}>
        {list.map(({ step, Icon, label, sublabel }, i) => {
          const c = stepColors(step.status);
          return (
            <React.Fragment key={i}>
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', width: '7rem', flexShrink: 0 }}>
                <StepIcon status={step.status} Icon={Icon} />

                <div style={{
                  marginTop: '0.5rem',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.58rem',
                  fontWeight: 700,
                  letterSpacing: '0.08em',
                  color: c.color,
                  textAlign: 'center',
                  lineHeight: 1.3,
                }}>
                  {label}
                </div>
                <div style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.52rem',
                  color: 'var(--text-dim)',
                  letterSpacing: '0.05em',
                  textAlign: 'center',
                  marginTop: '0.15rem',
                }}>
                  {sublabel}
                </div>

                {step.detail && (
                  <div style={{
                    marginTop: '0.3rem',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.5rem',
                    color: step.status === 'done' ? 'var(--mint)' : 'var(--text-dim)',
                    textAlign: 'center',
                    letterSpacing: '0.04em',
                  }}>
                    {step.detail}
                  </div>
                )}
                {step.error && (
                  <div style={{
                    marginTop: '0.3rem',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.5rem',
                    color: 'var(--red)',
                    textAlign: 'center',
                  }}>
                    {step.error}
                  </div>
                )}
                {step.timeMs !== undefined && (
                  <div style={{
                    marginTop: '0.2rem',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.5rem',
                    color: 'var(--text-dim)',
                    textAlign: 'center',
                  }}>
                    {step.timeMs}ms
                  </div>
                )}
              </div>

              {i < list.length - 1 && <Connector fromStatus={step.status} />}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
