'use client';
import React, { useState } from 'react';
import { History } from 'lucide-react';
import { HistoryPanel } from './HistoryPanel';
import { HelpLink } from '@/components/HelpLink';

// AccentColor kept for API compatibility — visually unified to Matrix Terminal palette
export type AccentColor = 'emerald' | 'amber' | 'blue' | 'indigo' | 'red' | 'violet' | 'cyan';

export interface StatItem {
  label: string;
  value: string;
  delta?: string;
}

export interface TabDef {
  id: string;
  label: string;
  icon?: React.ReactNode;
  content: React.ReactNode;
}

export interface ModuleLayoutProps {
  title: string;
  subtitle: string;
  accentColor: string;
  icon: React.ReactNode;
  badge?: string;
  stats?: StatItem[];
  tabs: TabDef[];
  historyModule?: string;
  children?: React.ReactNode;
}

function StatCard({ stat }: { stat: StatItem }) {
  return (
    <div style={{
      flex: '1 1 120px',
      background: 'var(--bg-void)',
      border: '1px solid var(--border)',
      padding: '0.65rem 0.875rem',
    }}>
      <div className="section-label" style={{ marginBottom: '0.3rem' }}>
        {stat.label}
      </div>
      <div style={{
        fontFamily: 'var(--font-mono)',
        fontSize: '1.1rem',
        fontWeight: 700,
        color: 'var(--cyan)',
        textShadow: 'var(--cyan-text-glow)',
        lineHeight: 1.2,
      }}>
        {stat.value}
      </div>
      {stat.delta && (
        <div style={{
          marginTop: '0.2rem',
          fontFamily: 'var(--font-mono)',
          fontSize: '0.6rem',
          fontWeight: 600,
          color: 'var(--mint)',
          letterSpacing: '0.06em',
        }}>
          {stat.delta}
        </div>
      )}
    </div>
  );
}

export function ModuleLayout({
  title,
  subtitle,
  icon,
  badge,
  stats,
  tabs,
  historyModule,
  children,
}: ModuleLayoutProps) {
  const allTabs: TabDef[] = historyModule
    ? [
        ...tabs,
        {
          id: '__history__',
          label: 'ІСТОРІЯ',
          icon: <History size={11} />,
          content: <HistoryPanel module={historyModule} accentColor="cyan" />,
        },
      ]
    : tabs;

  const [activeId, setActiveId] = useState<string>(allTabs[0]?.id ?? '');
  const activeTab = allTabs.find(t => t.id === activeId) ?? allTabs[0];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minHeight: 0 }}>

      {/* ── Module Header ── */}
      <div style={{
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        borderLeft: '3px solid var(--cyan)',
        padding: '0.875rem 1.125rem',
        display: 'flex',
        alignItems: 'flex-start',
        gap: '0.875rem',
      }}>
        {/* Icon */}
        <div style={{
          width: '2rem',
          height: '2rem',
          border: '1px solid var(--border)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          color: 'var(--cyan)',
          flexShrink: 0,
        }}>
          {icon}
        </div>

        {/* Title block */}
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
            <h1 style={{
              fontFamily: 'var(--font-mono)',
              fontSize: '0.9rem',
              fontWeight: 700,
              letterSpacing: '0.08em',
              color: 'var(--text-primary)',
              textTransform: 'uppercase',
              margin: 0,
            }}>
              {title}
            </h1>
            {badge && (
              <span style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.55rem',
                fontWeight: 700,
                letterSpacing: '0.12em',
                padding: '0.15rem 0.5rem',
                border: '1px solid var(--cyan)',
                color: 'var(--cyan)',
                background: 'var(--cyan-dim)',
              }}>
                {badge}
              </span>
            )}
          </div>
          <p style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.65rem',
            color: 'var(--text-dim)',
            letterSpacing: '0.05em',
            marginTop: '0.2rem',
          }}>
            {subtitle}
          </p>
        </div>

        {/* Live indicator */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexShrink: 0 }}>
          <HelpLink anchor="assistant" />
          <span className="dot-online" />
          <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.55rem',
            color: 'var(--mint)',
            letterSpacing: '0.1em',
          }}>ГОТОВО</span>
        </div>
      </div>

      {/* ── Stats Bar ── */}
      {stats && stats.length > 0 && (
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          {stats.map((stat, i) => <StatCard key={i} stat={stat} />)}
        </div>
      )}

      {/* ── Tabs ── */}
      <div style={{ display: 'flex', flexDirection: 'column' }}>
        {/* Tab bar */}
        <div style={{
          display: 'flex',
          alignItems: 'center',
          gap: 0,
          borderBottom: '1px solid var(--border)',
          overflowX: 'auto',
        }}>
          {allTabs.map(tab => {
            const isActive = tab.id === activeId;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveId(tab.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.35rem',
                  padding: '0.55rem 0.875rem',
                  background: isActive ? 'var(--bg-active)' : 'transparent',
                  border: 'none',
                  borderBottom: isActive ? '2px solid var(--cyan)' : '2px solid transparent',
                  color: isActive ? 'var(--cyan)' : 'var(--text-dim)',
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.65rem',
                  fontWeight: 600,
                  letterSpacing: '0.1em',
                  textTransform: 'uppercase',
                  cursor: 'pointer',
                  whiteSpace: 'nowrap',
                  transition: 'all 0.12s',
                  marginBottom: '-1px',
                }}
                onMouseEnter={e => {
                  if (!isActive) {
                    (e.currentTarget as HTMLButtonElement).style.color = 'var(--text-secondary)';
                    (e.currentTarget as HTMLButtonElement).style.background = 'var(--bg-elevated)';
                  }
                }}
                onMouseLeave={e => {
                  if (!isActive) {
                    (e.currentTarget as HTMLButtonElement).style.color = 'var(--text-dim)';
                    (e.currentTarget as HTMLButtonElement).style.background = 'transparent';
                  }
                }}
              >
                {tab.icon && <span style={{ opacity: 0.7 }}>{tab.icon}</span>}
                {tab.label.toUpperCase()}
              </button>
            );
          })}
        </div>

        {/* Tab content */}
        <div style={{ paddingTop: '1rem' }}>
          {activeTab?.content}
        </div>
      </div>

      {/* ── Extra children (CompetitiveEdge etc.) ── */}
      {children && <div>{children}</div>}
    </div>
  );
}
