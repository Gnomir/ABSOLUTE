import Link from 'next/link';
import { FileQuestion } from 'lucide-react';

// Next.js App Router 404 -- found missing while auditing the app for
// commercial-readiness: every route under app/(dashboard)/ and
// app/(auth)/ now has an error.tsx for uncaught render errors, but an
// unmatched URL (typo, stale bookmark, an old link from a previous
// session's docs) fell through to Next.js's bare, unbranded default 404
// instead of anything matching the rest of the portal.
export default function NotFound() {
  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg-void)', padding: '2rem' }}>
      <div style={{
        background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--amber)',
        padding: '1.75rem 2rem', maxWidth: '440px', width: '100%', textAlign: 'center',
      }}>
        <FileQuestion size={28} style={{ color: 'var(--amber)', margin: '0 auto 0.9rem' }} />
        <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-primary)', margin: '0 0 0.5rem' }}>
          404 — сторінку не знайдено
        </h1>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 1.25rem' }}>
          Ця адреса не існує або більше не активна. Перевірте посилання, або поверніться в кабінет.
        </p>
        <Link href="/" style={{
          display: 'inline-flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1.2rem',
          background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff',
          fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, textDecoration: 'none',
        }}>
          ДО КАБІНЕТУ
        </Link>
      </div>
    </div>
  );
}
