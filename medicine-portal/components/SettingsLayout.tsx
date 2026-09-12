import { ReactNode } from 'react';
import { Settings } from 'lucide-react';
import { HelpLink } from '@/components/HelpLink';

interface SettingsLayoutProps {
    title: string;
    description: string;
    children: ReactNode;
}

export default function SettingsLayout({ title, description, children }: SettingsLayoutProps) {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Settings size={14} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>{title}</h1>
                    <span style={{ marginLeft: 'auto' }}>
                        <HelpLink anchor="settings" />
                    </span>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>{description.toUpperCase()}</p>
            </div>
            {children}
        </div>
    );
}
