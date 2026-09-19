'use client';

// K-307 (19.09.2026, audit/findings/K.md): partner request -- history
// detail moved into the КАБІНЕТ home page (compact, collapsible) so it's
// no longer a separate top-level menu item. This route stays alive (a
// bookmarked/shared link must not 404) and now just renders the same
// panel component the dashboard embeds -- see components/HistoryPanel.tsx.
//
// K-332 (20.09.2026, audit/findings/K.md): partner reversed course again
// -- the K-313 inline evidence view inside the cabinet is gone entirely;
// clicking a usage stat there now navigates HERE with the filter carried
// as query params instead of expanding in place.
import { useSearchParams } from 'next/navigation';
import { HistoryPanel } from '@/components/HistoryPanel';

type ModuleId = 'pharma' | 'chemistry' | 'pharma_chem' | 'genomics';
const VALID_MODULES: ModuleId[] = ['pharma', 'chemistry', 'pharma_chem', 'genomics'];

export default function HistoryPage() {
    const params = useSearchParams();
    const moduleParam = params.get('module');
    const module = (VALID_MODULES as string[]).includes(moduleParam ?? '') ? (moduleParam as ModuleId) : undefined;
    const operationsParam = params.get('operations');
    const label = params.get('label') ?? undefined;
    const totalParam = params.get('total');

    return (
        // K-331: the (dashboard) layout already renders its own
        // "ІСТОРІЯ ДІЙ" page header for this route (pageTitles map) --
        // HistoryPanel's own internal header duplicated it verbatim
        // ("two pages stacked"). Hidden only here; the КАБІНЕТ embedding
        // used to keep it, before K-332 removed that embedding entirely.
        <HistoryPanel
            hideOwnHeader
            initialModule={module}
            initialOperations={operationsParam ? operationsParam.split(',') : undefined}
            initialFilterLabel={label}
            initialFilterTotal={totalParam ? Number(totalParam) : undefined}
        />
    );
}
