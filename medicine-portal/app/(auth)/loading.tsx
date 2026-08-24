import { Loader2 } from 'lucide-react';

// Next.js App Router loading UI for app/(auth)/ -- same rationale as
// (dashboard)/loading.tsx: instant feedback during navigation instead of
// a blank screen on a slow connection, right where a new user's first
// impression forms.
export default function AuthLoading() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '40vh' }}>
      <Loader2 size={22} style={{ color: 'var(--text-dim)' }} className="animate-spin" />
    </div>
  );
}
