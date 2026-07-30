'use client';

import { useRouter, useSearchParams } from 'next/navigation';

interface Tab { id: string; label: string; description?: string; }
interface TabNavigationProps { tabs: Tab[]; basePath: string; }

export default function TabNavigation({ tabs, basePath }: TabNavigationProps) {
    const router = useRouter();
    const searchParams = useSearchParams();
    const activeTab = searchParams.get('tab') || tabs[0]?.id;

    return (
        <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', overflowX: 'auto' }}>
            {tabs.map(tab => {
                const isActive = tab.id === activeTab;
                return (
                    <button
                        key={tab.id}
                        onClick={() => router.push(`${basePath}?tab=${tab.id}`)}
                        style={{
                            padding: '0.6rem 1rem',
                            background: 'transparent',
                            border: 'none',
                            borderBottom: isActive ? '2px solid var(--cyan)' : '2px solid transparent',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.6rem',
                            fontWeight: 700,
                            letterSpacing: '0.06em',
                            color: isActive ? 'var(--cyan)' : 'var(--text-dim)',
                            cursor: 'pointer',
                            whiteSpace: 'nowrap',
                            textTransform: 'uppercase',
                            transition: 'color 0.15s, border-color 0.15s',
                            marginBottom: '-1px',
                        }}
                    >
                        {tab.label}
                    </button>
                );
            })}
        </div>
    );
}
