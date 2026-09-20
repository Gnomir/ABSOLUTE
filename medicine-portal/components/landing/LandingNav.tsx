'use client';

import { Terminal } from 'lucide-react';

interface LandingNavProps {
    onLogin: () => void;
    onRegister: () => void;
}

export default function LandingNav({ onLogin, onRegister }: LandingNavProps) {
    return (
        <header
            style={{
                position: 'sticky', top: 0, zIndex: 40,
                background: 'var(--bg-panel)', borderBottom: '1px solid var(--border)',
            }}
        >
            <div style={{
                maxWidth: '1180px', margin: '0 auto', padding: '0.9rem 1.5rem',
                display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '1rem',
            }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Terminal size={16} style={{ color: 'var(--cyan)' }} />
                    <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700,
                        letterSpacing: '0.1em', color: 'var(--cyan)',
                    }}>
                        A.B.S.O.L.U.T.E.
                    </span>
                    <span className="section-label" style={{ marginLeft: '0.4rem' }}>
                        МЕДИЧНА ЕКОСИСТЕМА
                    </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <a href="/help" className="btn-ghost" style={{ textDecoration: 'none' }}>
                        ДОВІДКА
                    </a>
                    <button onClick={onLogin} className="btn-ghost">
                        УВІЙТИ
                    </button>
                    <button onClick={onRegister} className="btn-execute">
                        РЕЄСТРАЦІЯ
                    </button>
                </div>
            </div>
        </header>
    );
}
