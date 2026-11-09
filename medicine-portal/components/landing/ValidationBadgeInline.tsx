'use client';

/**
 * K-339 (21.09.2026): same live fetch + data shape as app/(auth)/login/
 * page.tsx's ValidationBadge block (GET /pharma-chem/validate/badge,
 * public, no-auth, cached 6h server-side) — reused here so the landing
 * page's VQE capability card shows a REAL, currently-live accuracy
 * number instead of a static "as of" citation that can drift stale.
 */
import apiClient from '@/lib/api-client';
import { useEffect, useState } from 'react';

interface ValidationBadge {
    verdict: 'VALIDATED' | 'PARTIAL' | 'NEEDS_REVIEW';
    overall_score: number;
    n_molecules: number;
    computed_at: string;
}

const VERDICT_COLOR: Record<ValidationBadge['verdict'], string> = {
    VALIDATED: 'var(--mint)',
    PARTIAL: 'var(--amber)',
    NEEDS_REVIEW: 'var(--red)',
};

const VERDICT_LABEL: Record<ValidationBadge['verdict'], string> = {
    VALIDATED: 'ПІДТВЕРДЖЕНО',
    PARTIAL: 'ЧАСТКОВО',
    NEEDS_REVIEW: 'ПОТРЕБУЄ ПЕРЕВІРКИ',
};

export default function ValidationBadgeInline() {
    const [badge, setBadge] = useState<ValidationBadge | null | 'error'>(null);

    useEffect(() => {
        apiClient.get('/pharma-chem/validate/badge')
            .then(r => setBadge(r.data))
            .catch(() => setBadge('error'));
    }, []);

    if (badge === null) {
        return <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)' }}>завантаження живого результату…</span>;
    }
    if (badge === 'error') {
        return <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)' }}>48-сполучна сліпа валідація (недоступна зараз)</span>;
    }

    return (
        <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span className="font-data" style={{ fontSize: '1.05rem', fontWeight: 700, color: VERDICT_COLOR[badge.verdict] }}>
                {(badge.overall_score * 100).toFixed(1)}%
            </span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                {VERDICT_LABEL[badge.verdict]} · N={badge.n_molecules} · живо зараз
            </span>
        </div>
    );
}
