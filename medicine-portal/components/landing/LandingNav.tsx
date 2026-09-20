'use client';

import { Terminal } from 'lucide-react';
import Link from 'next/link';
import { useAuth } from '@/lib/context/auth-context';

interface LandingNavProps {
    onLogin: () => void;
}

// K-350 (21.09.2026): auth-aware, той самий патерн, що HelpNav.tsx
// (K-347) -- авторизований відвідувач бачив "ДО КАБІНЕТУ" замість
// УВІЙТИ/РЕЄСТРАЦІЯ.
//
// K-351 (21.09.2026, уточнення партнера): "прибери... реєстрація для
// гостей та кнопку з логіном для авторизованих" -- шапка спрощена ще
// раз: гість бачить лише УВІЙТИ (РЕЄСТРАЦІЯ й так є як велика CTA-
// кнопка нижче в Hero.tsx/CTASection.tsx -- дублювати в шапці не
// треба), авторизований користувач не бачить у шапці взагалі нічого
// (ні "ДО КАБІНЕТУ", ні логіну) -- лише ДОВІДКА.
export default function LandingNav({ onLogin }: LandingNavProps) {
    const { isAuthenticated, isLoading } = useAuth();
    // K-352 (21.09.2026, партнерське прохання): "для авторизованих
    // користувачів на головній, ссилку на кабінет в логотипі" --
    // авторизований відвідувач клікає лого й потрапляє в /cabinet
    // (той самий сенс, що "ДО КАБІНЕТУ" з K-350, тепер через лого,
    // а не окрему кнопку). Гість лишається на плоскому div -- лого й
    // так на головній, вести нікуди не потрібно.
    const logo = (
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
    );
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
                {isAuthenticated ? (
                    <Link href="/cabinet" style={{ textDecoration: 'none' }}>{logo}</Link>
                ) : logo}

                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <a href="/help" className="btn-ghost" style={{ textDecoration: 'none' }}>
                        ДОВІДКА
                    </a>
                    {!isLoading && !isAuthenticated && (
                        <button onClick={onLogin} className="btn-ghost">
                            УВІЙТИ
                        </button>
                    )}
                </div>
            </div>
        </header>
    );
}
