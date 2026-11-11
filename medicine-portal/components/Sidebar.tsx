'use client';

import apiClient from '@/lib/api-client';
import { useAuth } from '@/lib/context/auth-context';
import {
    Award,
    Beaker,
    BookMarked,
    Code2,
    CreditCard,
    Cpu,
    Dna,
    FileText,
    Filter,
    FlaskConical,
    Gauge,
    HelpCircle,
    History,
    LayoutDashboard,
    Layers,
    LogOut,
    MessageSquare,
    Puzzle,
    Ruler,
    Search,
    Settings,
    ShieldCheck,
    Target,
    X,
    Zap,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';

interface NavItem {
    href: string;
    label: string;
    icon: typeof LayoutDashboard;
    tag: string;
    adminOnly?: boolean;
}

// Ordered by frequency-of-use in a real research workflow, not by API structure.
const navItems: NavItem[] = [
    { href: '/cabinet',         label: 'КАБІНЕТ',      icon: LayoutDashboard, tag: 'HOME' },
    { href: '/ask',             label: 'ЗАПИТАТИ',     icon: Search,          tag: 'ASK'  },
    { href: '/screen',          label: 'ДОСЛІДИТИ',    icon: Target,          tag: 'RUN'  },
    { href: '/discover',        label: 'DISCOVERY',    icon: Gauge,           tag: 'O(1)' },
    { href: '/library',         label: 'БІБЛІОТЕКА',   icon: BookMarked,      tag: 'LIB'  },
    { href: '/prefilter',       label: 'ПРЕФІЛЬТР',    icon: Filter,          tag: 'CSV'  },
    { href: '/unified',         label: 'КОНВЕЄР',      icon: Layers,          tag: '9X'   },
    { href: '/chem',            label: 'ХІМІЯ',         icon: Beaker,          tag: 'VQE'  },
    { href: '/genomics',        label: 'ГЕНОМІКА',      icon: Dna,             tag: 'DNA'  },
    // ISS-089 (10.11.2026): вимірювання достатності класичного пошуку.
    // Поруч із ХІМІЄЮ/ГЕНОМІКОЮ, бо це теж інструмент над задачею
    // користувача, а не звіт. Мітка 1OPT, не 'QUANTUM' -- сторінка
    // свідомо не видає вердикту про потребу квантового обладнання
    // (ISS-087/088 виміряли, що такий вердикт не підтверджується).
    { href: '/sufficiency',     label: 'ДОСТАТНІСТЬ',  icon: Ruler,           tag: '1OPT' },
    { href: '/reports',         label: 'СЕРТИФІКАТИ',  icon: Award,           tag: 'CERT' },
    { href: '/compliance',      label: 'DRY RUN',       icon: ShieldCheck,     tag: 'EU'   },
    // K-330 (20.09.2026, audit/findings/K.md): свідомий відкат K-307
    // (19.09.2026) -- партнер підтвердив: клікабельні докази рахунку в
    // кабінеті (K-313) лишаються як є, але користувачу окремо потрібна
    // повноцінна сторінка історії, не лише вбудований у кабінет виріз.
    // /history жив і повнофункціональний ще з K-307 -- бракувало лише
    // цього пункту меню. ЛІЦЕНЗІЯ (/license) лишається поза меню --
    // цього повернення не просили.
    { href: '/history',         label: 'ІСТОРІЯ',       icon: History,         tag: 'LOG'  },
    { href: '/assistant',       label: 'AI-ПОМІЧНИК',  icon: MessageSquare,   tag: 'AI'   },
    { href: '/integrations',    label: 'ІНТЕГРАЦІЇ',   icon: Puzzle,          tag: 'LAB'  },
    { href: '/developer',       label: 'РОЗРОБНИКАМ',  icon: Code2,           tag: 'API'  },
    { href: '/billing',         label: 'ПІДПИСКА',      icon: CreditCard,      tag: 'SUB'  },
    { href: '/billing/credits', label: 'ПАКЕТИ',        icon: Zap,             tag: 'PAY'  },
    { href: '/settings',        label: 'НАЛАШТУВАННЯ', icon: Settings,        tag: 'CFG'  },
    // K-208 (02.09.2026): довідка — окремий пункт, не прив'язаний до
    // конкретного інструменту, тому в кінці списку. Кожна сторінка також
    // має власне контекстне посилання <HelpLink> прямо на потрібний якір.
    { href: '/help',            label: 'ДОВІДКА',      icon: HelpCircle,      tag: 'HELP' },
    // Admin-only (28.08.2026, partner request: "статистику ядра... тільки
    // для адмінів, в мій кабінет") — filtered by role in the component below,
    // not shown to regular users at all.
    { href: '/admin/monitoring', label: 'ЯДРО',        icon: Cpu,             tag: 'SYS', adminOnly: true },
    // K-343 (21.09.2026, партнерське прохання): та сама adminOnly-логіка
    // для /admin/contracts — раніше сторінка була досяжна лише прямим
    // посиланням, без пункту меню.
    { href: '/admin/contracts',  label: 'КОНТРАКТИ',   icon: FileText,        tag: 'ADM', adminOnly: true },
];

function CreditsGlance() {
    const [balance, setBalance] = useState<number | null>(null);

    useEffect(() => {
        apiClient.get('/billing/credits/balance')
            .then(res => setBalance(res.data?.balance ?? 0))
            .catch(() => setBalance(null));
    }, []);

    if (balance === null) return null;

    return (
        <Link href="/billing/credits" style={{ display: 'block', borderTop: '1px solid var(--border)', padding: '0.75rem 1rem', textDecoration: 'none' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <span className="section-label">ЗАЛИШОК</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--mint)' }}>
                    {balance.toLocaleString()}
                </span>
            </div>
            <div style={{ marginTop: '0.3rem', fontSize: '0.58rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                ОПЕРАЦІЙ ДОСТУПНО
            </div>
        </Link>
    );
}

export default function Sidebar({ onClose }: { onClose?: () => void }) {
    const pathname = usePathname();
    const { user, logout: authLogout } = useAuth();

    const handleLogout = async () => {
        await authLogout();
        window.location.href = '/login';
    };

    const userName = user?.user_id || user?.email || 'USER';
    const userInitial = userName.charAt(0).toUpperCase();

    return (
        <aside style={{
            width: '210px',
            background: 'var(--bg-panel)',
            borderRight: '1px solid var(--border)',
            display: 'flex',
            flexDirection: 'column',
            height: '100vh',
            flexShrink: 0,
        }}>
            <div style={{ padding: '1rem', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem' }}>
                {/* K-352 (21.09.2026, партнерське прохання): "у кабінеті
                    ссилку на головну" -- лого в Sidebar (видиме на кожній
                    сторінці дашборду, не лише /cabinet) веде на публічний
                    лендінг "/". */}
                <Link href="/" style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', textDecoration: 'none' }}>
                    <FlaskConical size={16} style={{ color: 'var(--mint)' }} />
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.78rem', letterSpacing: '0.06em', color: 'var(--mint)', textShadow: 'var(--mint-glow)' }}>
                            МЕДИЦИНА
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', letterSpacing: '0.05em' }}>
                            A.B.S.O.L.U.T.E.
                        </div>
                    </div>
                </Link>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', flexShrink: 0 }}>
                    <span className="dot-online" />
                    {onClose && (
                        <button onClick={onClose} className="lg:hidden" style={{ background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', padding: '0.2rem', marginLeft: '0.25rem' }} aria-label="Закрити меню">
                            <X size={14} />
                        </button>
                    )}
                </div>
            </div>

            <nav style={{ flex: 1, overflowY: 'auto', padding: '0.5rem 0' }}>
                {navItems.filter(item => !item.adminOnly || user?.role === 'admin').map((item) => {
                    const Icon = item.icon;
                    // Longest-match wins so sibling routes (e.g. /billing vs
                    // /billing/credits) don't both light up at once — a real
                    // conflict introduced by adding /billing as its own nav
                    // entry alongside the pre-existing /billing/credits one.
                    const matchingHrefs = navItems
                        .map(n => n.href)
                        .filter(href => pathname === href || (href !== '/' && pathname.startsWith(href + '/')));
                    const bestMatch = matchingHrefs.sort((a, b) => b.length - a.length)[0];
                    const isActive = item.href === bestMatch;
                    return (
                        <Link key={item.href} href={item.href} className={`nav-item${isActive ? ' active' : ''}`} title={item.label}>
                            <Icon size={13} style={{ flexShrink: 0 }} />
                            <span style={{ flex: 1, fontSize: '0.72rem', fontFamily: 'var(--font-mono)', letterSpacing: '0.05em' }}>{item.label}</span>
                            <span style={{ fontSize: '0.55rem', fontFamily: 'var(--font-mono)', color: isActive ? 'var(--cyan)' : 'var(--border)', letterSpacing: '0.06em' }}>{item.tag}</span>
                        </Link>
                    );
                })}
            </nav>

            <CreditsGlance />

            <div style={{ borderTop: '1px solid var(--border)' }}>
                {user && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', padding: '0.65rem 1rem' }}>
                        <div style={{ width: '1.75rem', height: '1.75rem', border: '1px solid var(--mint)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--mint)', flexShrink: 0 }}>
                            {userInitial}
                        </div>
                        <div style={{ flex: 1, minWidth: 0, fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {userName.toUpperCase()}
                        </div>
                    </div>
                )}
                <button
                    onClick={handleLogout}
                    style={{ width: '100%', display: 'flex', alignItems: 'center', gap: '0.65rem', padding: '0.55rem 1rem', background: 'none', border: 'none', borderTop: '1px solid var(--border-dim)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, letterSpacing: '0.1em', color: 'var(--text-dim)', textAlign: 'left' }}
                    onMouseEnter={e => { (e.currentTarget as HTMLButtonElement).style.color = 'var(--red)'; }}
                    onMouseLeave={e => { (e.currentTarget as HTMLButtonElement).style.color = 'var(--text-dim)'; }}
                >
                    <LogOut size={13} />
                    ВИЙТИ
                </button>
            </div>
        </aside>
    );
}
