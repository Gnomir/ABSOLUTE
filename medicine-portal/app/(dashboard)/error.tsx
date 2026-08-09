'use client';

import { useEffect } from 'react';
import { AlertTriangle, RotateCw } from 'lucide-react';

// Next.js App Router error boundary — catches any uncaught render error
// thrown by a page/component under app/(dashboard)/ and shows this instead
// of a blank white screen. Doesn't fix the underlying bug (see console/
// server logs for that — `error` below carries the real message and stack),
// but stops one crashing widget from taking down the whole client portal.
export default function DashboardError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error('Dashboard render error:', error);
  }, [error]);

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh', padding: '2rem' }}>
      <div style={{
        background: 'var(--bg-panel)', border: '1px solid var(--red)', borderLeft: '3px solid var(--red)',
        padding: '1.5rem 1.75rem', maxWidth: '480px', width: '100%',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.6rem' }}>
          <AlertTriangle size={18} style={{ color: 'var(--red)', flexShrink: 0 }} />
          <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            Сталася помилка
          </h2>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 1rem' }}>
          Цей розділ не вдалося відобразити. Це не пов&apos;язано з рештою кабінету — спробуйте ще раз або поверніться пізніше.
        </p>
        <button onClick={reset} style={{
          display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1.2rem',
          background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff',
          fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer',
        }}>
          <RotateCw size={13} /> СПРОБУВАТИ ЩЕ РАЗ
        </button>
      </div>
    </div>
  );
}
