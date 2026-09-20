'use client';

import { Terminal } from 'lucide-react';
import Link from 'next/link';
import { useAuth } from '@/lib/context/auth-context';

interface HelpNavProps {
    onLogin: () => void;
    onRegister: () => void;
}

// K-347 (21.09.2026, партнерське прохання): /help переїхав з (dashboard)
// на власний публічний маршрут (audit/findings/K.md K-347) -- гість
// заходить сюди без жодного дашборд-меню (той самий принцип, що K-346:
// медичні ІНСТРУМЕНТИ -- лише для зареєстрованих, але сама довідка/
// документація -- ні). Авторизований користувач, що прийшов з Sidebar,
// бачить "ДО КАБІНЕТУ" замість УВІЙТИ/РЕЄСТРАЦІЯ -- той самий компонент,
// дві гілки замість дубльованої сторінки.
export default function HelpNav({ onLogin, onRegister }: HelpNavProps) {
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
                <Link href="/" style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', textDecoration: 'none' }}>
                    <Terminal size={16} style={{ color: 'var(--cyan)' }} />
                    <span style={{
                        fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700,
                        letterSpacing: '0.1em', color: 'var(--cyan)',
                    }}>
                        A.B.S.O.L.U.T.E.
                    </span>
                    <span className="section-label" style={{ marginLeft: '0.4rem' }}>
                        ДОВІДКА
                    </span>
                </Link>

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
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
