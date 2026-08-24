'use client';

import { useEffect } from 'react';

// Next.js App Router's last line of defense: catches an error thrown by
// the ROOT layout itself (app/layout.tsx / providers.tsx) -- something
// app/(dashboard)/error.tsx and app/(auth)/error.tsx structurally cannot
// do, since a segment's own error boundary never catches errors in its
// own layout, only in its children. Must render its own <html>/<body> --
// the root layout that would normally provide them is exactly what's
// failing. Kept deliberately dependency-free (no CSS vars, no icon lib)
// so it still renders even if the failure is in shared providers/imports.
export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error('Root layout render error:', error);
  }, [error]);

  return (
    <html lang="uk">
      <body style={{ margin: 0, minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#0a0a0a', fontFamily: 'monospace', color: '#e5e5e5' }}>
        <div style={{ border: '1px solid #dc2626', borderLeft: '3px solid #dc2626', background: '#141414', padding: '1.75rem 2rem', maxWidth: '440px', width: '100%', margin: '0 1rem' }}>
          <h1 style={{ fontSize: '0.95rem', fontWeight: 700, margin: '0 0 0.6rem' }}>Критична помилка</h1>
          <p style={{ fontSize: '0.7rem', color: '#a3a3a3', lineHeight: 1.6, margin: '0 0 1.25rem' }}>
            Не вдалося завантажити застосунок. Спробуйте оновити сторінку.
          </p>
          <button onClick={reset} style={{ padding: '0.55rem 1.2rem', background: '#16a34a', border: '1px solid #16a34a', color: '#fff', fontFamily: 'monospace', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer' }}>
            СПРОБУВАТИ ЩЕ РАЗ
          </button>
        </div>
      </body>
    </html>
  );
}
