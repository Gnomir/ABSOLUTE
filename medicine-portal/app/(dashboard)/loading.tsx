import { Loader2 } from 'lucide-react';

// Next.js App Router loading UI -- shown instantly during navigation to
// any app/(dashboard)/ route while the page's own data/JS loads. Found
// missing while planning the next round of commercial-readiness work
// (this session already added error.tsx/not-found.tsx/global-error.tsx --
// this completes the same App Router boundary set). Without it, a slow
// connection sees a blank screen between clicking a nav link and the page
// actually painting.
export default function DashboardLoading() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
      <Loader2 size={22} style={{ color: 'var(--text-dim)' }} className="animate-spin" />
    </div>
  );
}
