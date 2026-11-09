'use client';

import { Key, X, ArrowRight } from 'lucide-react';
import Link from 'next/link';
import { useState, useEffect } from 'react';

export function LicenseBanner() {
  const [visible, setVisible] = useState(false);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    const key = localStorage.getItem('license_key');
    const wasDismissed = sessionStorage.getItem('license_banner_dismissed');
    if (!key && !wasDismissed) {
      setVisible(true);
    }
  }, []);

  function dismiss() {
    sessionStorage.setItem('license_banner_dismissed', '1');
    setDismissed(true);
    setVisible(false);
  }

  if (!visible || dismissed) return null;

  return (
    <div style={{
      width: '100%',
      background: 'rgba(245,158,11,0.06)',
      borderBottom: '1px solid rgba(245,158,11,0.3)',
      padding: '0.45rem 1.25rem',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      gap: '1rem',
      flexShrink: 0,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', minWidth: 0 }}>
        <Key size={12} style={{ color: 'var(--amber)', flexShrink: 0 }} />
        <span style={{
          fontFamily: 'var(--font-mono)',
          fontSize: '0.62rem',
          letterSpacing: '0.06em',
          color: 'var(--amber)',
        }}>
          НЕМАЄ ЛІЦЕНЗІЙНОГО КЛЮЧА —{' '}
          <span style={{ color: 'var(--text-dim)' }} className="hidden sm:inline">
            Індустріальні модулі заблоковано. Додайте ключ, щоб розблокувати повну обчислювальну квоту.
          </span>
        </span>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexShrink: 0 }}>
        <Link
          href="/license"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '0.3rem',
            fontFamily: 'var(--font-mono)',
            fontSize: '0.58rem',
            fontWeight: 700,
            letterSpacing: '0.1em',
            padding: '0.2rem 0.65rem',
            border: '1px solid var(--amber)',
            color: 'var(--amber)',
            textDecoration: 'none',
            background: 'rgba(245,158,11,0.08)',
            transition: 'background 0.12s',
          }}
          onMouseEnter={e => (e.currentTarget.style.background = 'rgba(245,158,11,0.18)')}
          onMouseLeave={e => (e.currentTarget.style.background = 'rgba(245,158,11,0.08)')}
        >
          ДОДАТИ КЛЮЧ <ArrowRight size={10} />
        </Link>
        <button
          onClick={dismiss}
          style={{
            background: 'none',
            border: 'none',
            color: 'var(--text-dim)',
            cursor: 'pointer',
            padding: '0.2rem',
            display: 'flex',
            alignItems: 'center',
            transition: 'color 0.12s',
          }}
          onMouseEnter={e => (e.currentTarget as HTMLButtonElement).style.color = 'var(--amber)'}
          onMouseLeave={e => (e.currentTarget as HTMLButtonElement).style.color = 'var(--text-dim)'}
          aria-label="Закрити"
        >
          <X size={13} />
        </button>
      </div>
    </div>
  );
}
