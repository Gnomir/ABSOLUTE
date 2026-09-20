'use client';

import { useState } from 'react';
import AuthModal from '@/components/AuthModal';
import LandingNav from '@/components/landing/LandingNav';
import Hero from '@/components/landing/Hero';
import CapabilitiesGrid from '@/components/landing/CapabilitiesGrid';
import BenchmarkSection from '@/components/landing/BenchmarkSection';
import IntegrationsBlock from '@/components/landing/IntegrationsBlock';
import ComparisonTable from '@/components/landing/ComparisonTable';
import TrustSection from '@/components/landing/TrustSection';
import CTASection from '@/components/landing/CTASection';
import LandingFooter from '@/components/landing/LandingFooter';

// K-339 (21.09.2026): public landing page — `/` previously had no page.tsx
// at all and was silently occupied by the authenticated Cabinet dashboard
// (moved to /cabinet, see audit/findings/K.md K-339). Login/register open
// in AuthModal instead of navigating away; /login and /register remain
// reachable directly for deep links/bookmarks.
export default function LandingPage() {
    const [authOpen, setAuthOpen] = useState(false);
    const [authTab, setAuthTab] = useState<'login' | 'register'>('login');

    const openLogin = () => { setAuthTab('login'); setAuthOpen(true); };
    const openRegister = () => { setAuthTab('register'); setAuthOpen(true); };

    return (
        <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
            <LandingNav onLogin={openLogin} />
            <Hero onRegister={openRegister} />
            <CapabilitiesGrid />
            <BenchmarkSection />
            <IntegrationsBlock />
            <ComparisonTable />
            <TrustSection />
            <CTASection onRegister={openRegister} />
            <LandingFooter />

            <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} initialTab={authTab} />
        </div>
    );
}
