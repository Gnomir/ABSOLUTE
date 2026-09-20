'use client';

export default function LandingFooter() {
    return (
        <footer style={{ background: 'var(--bg-void)' }}>
            <div style={{
                maxWidth: '1180px', margin: '0 auto', padding: '2rem 1.5rem',
                display: 'flex', flexWrap: 'wrap', gap: '1rem', alignItems: 'center', justifyContent: 'space-between',
            }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                    A.B.S.O.L.U.T.E. · REALITYFORGE Ω-7 MAXIMA
                </span>

                <nav style={{ display: 'flex', flexWrap: 'wrap', gap: '1.25rem' }}>
                    <a href="/services" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', textDecoration: 'none', letterSpacing: '0.04em' }}>
                        ПОСЛУГИ БЕЗ РЕЄСТРАЦІЇ
                    </a>
                    <a href="/help" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', textDecoration: 'none', letterSpacing: '0.04em' }}>
                        ДОВІДКА
                    </a>
                    <a href="mailto:contracts@realityforge.ai" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', textDecoration: 'none', letterSpacing: '0.04em' }}>
                        КОНТАКТ
                    </a>
                </nav>

                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--border)', letterSpacing: '0.06em' }}>
                    60% REVENUE → COME BACK ALIVE FOUNDATION · ЗСУ
                </span>
            </div>
        </footer>
    );
}
