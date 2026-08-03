'use client';

import Sidebar from '@/components/Sidebar';
import { LicenseBanner } from '@/components/LicenseBanner';
import { useAuth } from '@/lib/context/auth-context';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { Menu, Maximize2, Minimize2 } from 'lucide-react';

// ─── Page registry ────────────────────────────────────────────────────────────
const PAGE_META: Record<string, { title: string; module: string }> = {
    '/dashboard':  { title: 'DASHBOARD',         module: 'SYSTEM OVERVIEW'              },
    '/compute':    { title: 'COMPUTE ENGINE',     module: 'DETERMINISTIC ORACLE — O(1)'  },
    '/ai-studio':  { title: 'AI STUDIO',          module: 'NAS · HYPEROPT · ENERGY'      },
    '/analytics':  { title: 'ANALYTICS',          module: 'USAGE STATISTICS & TELEMETRY' },
    '/compliance': { title: 'COMPLIANCE',         module: 'EU AI ACT · SECURITY AUDIT'   },
    '/billing':    { title: 'BILLING',            module: 'SUBSCRIPTION & INVOICES'      },
    '/license':    { title: 'LICENSE',            module: 'MANAGE LICENSE KEY'           },
    '/settings':   { title: 'SETTINGS',           module: 'ACCOUNT & PREFERENCES'        },
    '/pharma':     { title: 'PHARMA MODULE',      module: 'DRUG DISCOVERY · VQE PIPELINE'},
    '/logistics':  { title: 'LOGISTICS MODULE',   module: 'VRP / TSP · FLEET OPTIMIZATION'},
    '/finance':    { title: 'FINANCE MODULE',     module: 'FRAUD DETECTION · PORTFOLIO'  },
    '/climate':    { title: 'CLIMATE MODULE',     module: 'DISASTER PREDICTION · OCEAN'  },
    '/government': { title: 'GOVERNMENT MODULE',  module: 'BUDGET · AUDIT · URBAN'       },
    '/defense':    { title: 'DEFENSE MODULE',     module: 'THREAT ANALYSIS · INTEL'      },
    '/energy':     { title: 'ENERGY GRID',        module: 'LOAD BALANCE · RENEWABLE'     },
    '/military':   { title: 'MILITARY MODULE',    module: 'IFF · SWARM · BDA'            },
    '/sovereign':  { title: 'SOVEREIGN KIT',      module: 'PUF · AQPU · SPI RING'        },
    '/coalition':  { title: 'COALITION',          module: '15 DIGITAL SPECNAZ AGENTS'    },
    '/chemistry':  { title: 'CHEMISTRY MODULE',   module: 'VQE · BONDS · KINETICS'       },
    '/uit':        { title: 'UIT SYNTHESIS',      module: 'INVERSE TRANSDUCER — O(1) GRAD'},
    '/lab':        { title: 'LAB ASSISTANT',      module: 'AI AGENT · PUBCHEM · ALPHAFOLD'},
    '/benchmark':  { title: 'BENCHMARK',          module: '363.6M OPS/SEC RUST NATIVE'   },
    '/tools':      { title: 'MATH TOOLS',         module: 'POINCARÉ · RICCI · RIEMANN'   },
    '/docs':       { title: 'DOCUMENTATION',      module: 'GUIDES & REFERENCES'          },
    '/onboarding': { title: 'ONBOARDING',         module: 'SYSTEM INITIALIZATION'        },
    '/admin':      { title: '▲ ADMIN PANEL',      module: 'SYSTEM MANAGEMENT'            },
};

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
    const { user, isAuthenticated, isLoading, isLoggingOut, isRateLimited } = useAuth();
    const router = useRouter();
    const pathname = usePathname();
    const [sidebarOpen, setSidebarOpen] = useState(false);
    const [workbench, setWorkbench] = useState(() => {
        if (typeof window !== 'undefined') return localStorage.getItem('workbench_mode') === 'true';
        return false;
    });

    function toggleWorkbench() {
        setWorkbench(prev => {
            const next = !prev;
            localStorage.setItem('workbench_mode', String(next));
            return next;
        });
    }

    const pageKey = Object.keys(PAGE_META)
        .sort((a, b) => b.length - a.length)
        .find(k => pathname.startsWith(k)) ?? '/dashboard';
    const { title: pageTitle, module: pageModule } = PAGE_META[pageKey];

    useEffect(() => {
        if (!isLoading && !isAuthenticated && !isLoggingOut) {
            window.location.replace('/login');
        }
    }, [isAuthenticated, isLoading, isLoggingOut]);

    useEffect(() => { setSidebarOpen(false); }, [pathname]);

    useEffect(() => {
        function onKey(e: KeyboardEvent) {
            if (e.altKey && e.key === 'w') { e.preventDefault(); toggleWorkbench(); }
        }
        window.addEventListener('keydown', onKey);
        return () => window.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    if (isLoading) {
        return (
            <div className="loading-screen">
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', letterSpacing: '0.15em' }}>
                    {isRateLimited
                        ? 'RATE LIMITED — RETRYING SHORTLY...'
                        : 'AUTHENTICATING...'}
                </span>
            </div>
        );
    }

    if (!isAuthenticated) return null;

    const userName   = user?.user_id || 'USER';
    const userInitial = userName.charAt(0).toUpperCase();
    const isAdmin    = user?.role === 'admin';

    return (
        <div style={{ display: 'flex', height: '100vh', background: 'var(--bg-void)', overflow: 'hidden' }}>

            {/* Mobile overlay */}
            {sidebarOpen && (
                <div
                    style={{
                        position: 'fixed',
                        inset: 0,
                        zIndex: 20,
                        background: 'rgba(7,10,19,0.85)',
                    }}
                    onClick={() => setSidebarOpen(false)}
                />
            )}

            {/* Sidebar — hidden in workbench mode */}
            {!workbench && (
                <div className={`sidebar-container ${sidebarOpen ? 'is-open' : 'is-closed'}`}>
                    <Sidebar onClose={() => setSidebarOpen(false)} />
                </div>
            )}

            {/* Main content */}
            <main style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', minWidth: 0 }}>

                {/* License banner */}
                <LicenseBanner />

                {/* ── System Header Bar ── */}
                <header style={{
                    background: 'var(--bg-panel)',
                    borderBottom: '1px solid var(--border)',
                    padding: '0 1.25rem',
                    height: '52px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    flexShrink: 0,
                    gap: '1rem',
                }}>
                    {/* Left — hamburger + page identity */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', minWidth: 0 }}>
                        {/* Hamburger — mobile only */}
                        <button
                            onClick={() => setSidebarOpen(true)}
                            className="hide-lg"
                            style={{
                                background: 'none',
                                border: '1px solid var(--border)',
                                color: 'var(--text-dim)',
                                padding: '0.35rem',
                                cursor: 'pointer',
                                flexShrink: 0,
                            }}
                            aria-label="Open menu"
                        >
                            <Menu size={14} />
                        </button>

                        {/* Page title */}
                        <div style={{ minWidth: 0 }}>
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.78rem',
                                fontWeight: 700,
                                letterSpacing: '0.1em',
                                color: 'var(--text-primary)',
                                whiteSpace: 'nowrap',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                            }}>
                                {pageTitle}
                            </div>
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.58rem',
                                letterSpacing: '0.08em',
                                color: 'var(--text-dim)',
                                whiteSpace: 'nowrap',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                            }}>
                                {pageModule}
                            </div>
                        </div>
                    </div>

                    {/* Center — system status */}
                    <div style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '1.25rem',
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.62rem',
                        letterSpacing: '0.08em',
                        flexShrink: 0,
                    }}
                        className="show-md"
                    >
                        {/* Node online */}
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                            <span className="dot-online" />
                            <span style={{ color: 'var(--mint)', textShadow: 'var(--mint-glow)' }}>ONLINE</span>
                        </div>

                        <span style={{ color: 'var(--border)' }}>│</span>

                        {/* TPM */}
                        <span style={{ color: 'var(--text-dim)' }}>
                            TPM 2.0: <span style={{ color: 'var(--mint)' }}>SECURED</span>
                        </span>

                        <span style={{ color: 'var(--border)' }}>│</span>

                        {/* Engine */}
                        <span style={{ color: 'var(--text-dim)' }}>
                            ENGINE: <span style={{ color: 'var(--cyan)', textShadow: '0 0 6px var(--cyan)' }}>RUST NATIVE</span>
                        </span>

                        <span style={{ color: 'var(--border)' }}>│</span>

                        {/* Core version */}
                        <span style={{ color: 'var(--text-dim)' }}>CORE v2.1.0</span>
                    </div>

                    {/* Workbench mode toggle */}
                    <button
                        onClick={toggleWorkbench}
                        title={workbench ? 'Exit Workbench Mode (show sidebar)' : 'Workbench Mode (hide sidebar — focus on tools)'}
                        style={{
                            background: workbench ? 'rgba(0,212,255,0.08)' : 'none',
                            border: `1px solid ${workbench ? 'var(--cyan)' : 'var(--border)'}`,
                            color: workbench ? 'var(--cyan)' : 'var(--text-dim)',
                            padding: '0.35rem 0.6rem',
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.4rem',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.58rem',
                            letterSpacing: '0.06em',
                            flexShrink: 0,
                            transition: 'border-color 0.15s, color 0.15s',
                        }}
                    >
                        {workbench ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
                        <span className="show-md">{workbench ? 'EXIT FOCUS' : 'FOCUS MODE'}</span>
                    </button>

                    {/* Right — user identity */}
                    <div style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.65rem',
                        flexShrink: 0,
                        borderLeft: '1px solid var(--border)',
                        paddingLeft: '1rem',
                    }}>
                        <div style={{ textAlign: 'right' }} className="show-sm">
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.65rem',
                                fontWeight: 600,
                                letterSpacing: '0.06em',
                                color: 'var(--text-primary)',
                                maxWidth: '130px',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                            }}>
                                {userName.toUpperCase()}
                            </div>
                            <div style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.55rem',
                                letterSpacing: '0.08em',
                                color: isAdmin ? 'var(--amber)' : 'var(--text-dim)',
                                marginTop: '0.05rem',
                            }}>
                                {isAdmin ? '▲ ADMIN' : 'MEMBER'}
                            </div>
                        </div>

                        {/* Avatar */}
                        <div style={{
                            width: '1.9rem',
                            height: '1.9rem',
                            border: '1px solid var(--cyan)',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.72rem',
                            fontWeight: 700,
                            color: 'var(--cyan)',
                            flexShrink: 0,
                        }}>
                            {userInitial}
                        </div>
                    </div>
                </header>

                {/* ── Page content ── */}
                <div style={{
                    flex: 1,
                    overflowY: 'auto',
                    padding: '1.25rem',
                }}>
                    {children}
                </div>
            </main>
        </div>
    );
}
