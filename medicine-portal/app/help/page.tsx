'use client';

import { useState } from 'react';
import AuthModal from '@/components/AuthModal';
import HelpNav from '@/components/help/HelpNav';
import HelpContent from '@/components/help/HelpContent';

// K-347 (21.09.2026, audit/findings/K.md): /help used to live under
// app/(dashboard)/ -- that layout redirects every unauthenticated visitor
// straight to /login (app/(dashboard)/layout.tsx), so the landing page's
// own "ДОВІДКА" link silently bounced guests away instead of showing them
// the reference content. Moved to a standalone public route -- reference
// documentation carries no medical-action risk (unlike the guest
// self-service K-346 removed), so it stays open while every real tool
// stays behind registration. HelpContent is the same component/data that
// used to be this route's page.tsx, unchanged (git history preserved via
// `git mv`, not a rewrite).
export default function HelpPage() {
    const [authOpen, setAuthOpen] = useState(false);
    const [authTab, setAuthTab] = useState<'login' | 'register'>('login');

    const openLogin = () => { setAuthTab('login'); setAuthOpen(true); };
    const openRegister = () => { setAuthTab('register'); setAuthOpen(true); };

    return (
        <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: 'var(--bg-void)' }}>
            <HelpNav onLogin={openLogin} onRegister={openRegister} />

            <div style={{ flex: 1, maxWidth: '1180px', width: '100%', margin: '0 auto', padding: '1.25rem 1.5rem' }}>
                <HelpContent />
            </div>

            <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} initialTab={authTab} />
        </div>
    );
}
