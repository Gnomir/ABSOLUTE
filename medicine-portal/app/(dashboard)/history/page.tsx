'use client';

// K-307 (19.09.2026, audit/findings/K.md): partner request -- history
// detail moved into the КАБІНЕТ home page (compact, collapsible) so it's
// no longer a separate top-level menu item. This route stays alive (a
// bookmarked/shared link must not 404) and now just renders the same
// panel component the dashboard embeds -- see components/HistoryPanel.tsx.
import { HistoryPanel } from '@/components/HistoryPanel';

export default function HistoryPage() {
    return <HistoryPanel />;
}
