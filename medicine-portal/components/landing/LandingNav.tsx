'use client';

import { Terminal } from 'lucide-react';
import Link from 'next/link';
import { useAuth } from '@/lib/context/auth-context';

interface LandingNavProps {
    onLogin: () => void;
    onRegister: () => void;
}

// K-350 (21.09.2026, партнерське прохання): "на головній скрий від
// зареєстрованих користувачів, вхід та реєстрація" -- той самий
// auth-aware патерн, що вже застосований у HelpNav.tsx (K-347):
// авторизований відвідувач бачить "ДО КАБІНЕТУ" замість УВІЙТИ/
// РЕЄСТРАЦІЯ, а не порожнє місце.
export default function LandingNav({ onLogin, onRegister }: LandingNavProps) {
    const { user, isAuthenticated, isLoading } = useAuth();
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
                    {isLoading ? null : isAuthenticated ? (
                        <Link href="/cabinet" className="btn-execute" style={{ textDecoration: 'none' }}>
                            ДО КАБІНЕТУ, {(user?.user_id || 'USER').toUpperCase()}
                        </Link>
                    ) : (
                        <>
                            <button onClick={onLogin} className="btn-ghost">
                                УВІЙТИ
                            </button>
                            <button onClick={onRegister} className="btn-execute">
                                РЕЄСТРАЦІЯ
                            </button>
                        </>
                    )}
                </div>
            </div>
        </header>
    );
}
