'use client';

import { useEffect } from 'react';
import { AlertTriangle, RotateCw } from 'lucide-react';

// Next.js App Router error boundary for app/(auth)/ (login, register, 2FA,
// verify-email, access-denied) -- found missing while auditing the app for
// commercial-readiness: app/(dashboard)/error.tsx already exists for this
// exact reason (session 242, "craш на очах клієнта" class of bug), but the
// pre-login flow -- the very first thing every user sees -- had no
// equivalent. Without this, an uncaught render error here shows Next.js's
// bare default error screen instead of a branded, recoverable one.
export default function AuthError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error('Auth render error:', error);
  }, [error]);

  return (
    <div style={{
      background: 'var(--bg-panel)', border: '1px solid var(--red)', borderLeft: '3px solid var(--red)',
      padding: '1.5rem 1.75rem', maxWidth: '480px', width: '100%', margin: '0 1rem',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.6rem' }}>
        <AlertTriangle size={18} style={{ color: 'var(--red)', flexShrink: 0 }} />
        <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
          Сталася помилка
        </h2>
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 1rem' }}>
        Не вдалося відобразити цю сторінку входу. Спробуйте ще раз — якщо проблема повториться, оновіть сторінку вручну.
      </p>
      <button onClick={reset} style={{
        display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1.2rem',
        background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff',
        fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer',
      }}>
        <RotateCw size={13} /> СПРОБУВАТИ ЩЕ РАЗ
      </button>
    </div>
  );
}
