'use client';

import apiClient from '@/lib/api-client';
import {
    CheckCircle,
    Copy,
    Download,
    ExternalLink,
    Key,
    Loader2,
    Server,
    Terminal,
    Zap,
} from 'lucide-react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';

interface LicenseResult {
    license_key: string | null;
    tier?: string;
    status?: string;
    expires_at?: string;
}

const PLAN_LABELS: Record<string, string> = {
    starter: 'STARTER',
    professional: 'PROFESSIONAL',
    enterprise: 'ENTERPRISE',
    unlimited: 'UNLIMITED',
};

const SDK_INSTALL_STEPS = [
    { step: 1, title: 'Download the SDK', description: 'Download the A.B.S.O.L.U.T.E. SDK package for your platform.', code: null },
    { step: 2, title: 'Install dependencies', description: 'Install the SDK on your server.', code: 'pip install absolute-sdk' },
    { step: 3, title: 'Configure your license', description: 'Set the license key as an environment variable on your server.', code: 'export ABSOLUTE_LICENSE_KEY="YOUR_LICENSE_KEY"' },
    {
        step: 4,
        title: 'Initialize the engine',
        description: 'Import and start using the three-engine computation system.',
        code: `from absolute import QuantumEngine

engine = QuantumEngine(license_key="YOUR_LICENSE_KEY")
result = engine.optimize(qubits=1000, targets=[0.5, 0.7, 0.9])
print(result)`,
    },
    { step: 5, title: 'Verify connectivity', description: 'The SDK will automatically report back to our license server.', code: 'python -c "from absolute import QuantumEngine; QuantumEngine().health_check()"' },
];

function CodeBlock({ code, licenseKey }: { code: string; licenseKey: string }) {
    const [copied, setCopied] = useState(false);
    const display = licenseKey ? code.replace('YOUR_LICENSE_KEY', licenseKey) : code;

    const handleCopy = () => {
        navigator.clipboard.writeText(display);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    return (
        <div style={{ position: 'relative', marginTop: '0.5rem', background: '#050811', border: '1px solid var(--border)' }}>
            <pre style={{ overflow: 'auto', padding: '0.75rem 1rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--mint)', lineHeight: 1.6, margin: 0 }}>
                {display}
            </pre>
            <button
                onClick={handleCopy}
                style={{
                    position: 'absolute',
                    right: '0.4rem',
                    top: '0.4rem',
                    padding: '0.3rem',
                    background: 'transparent',
                    border: '1px solid var(--border)',
                    color: copied ? 'var(--mint)' : 'var(--text-dim)',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                }}
                title="Copy"
            >
                {copied ? <CheckCircle size={13} /> : <Copy size={13} />}
            </button>
        </div>
    );
}

export default function OnboardingPage() {
    const router = useRouter();
    const searchParams = useSearchParams();
    const plan = searchParams.get('plan') || 'starter';

    const [license, setLicense] = useState<LicenseResult | null>(null);
    const [loading, setLoading] = useState(true);
    const [copied, setCopied] = useState(false);
    const [pollCount, setPollCount] = useState(0);

    const fetchLicense = useCallback(async () => {
        try {
            const response = await apiClient.get('/billing/my-license');
            const data: LicenseResult = response.data;
            if (data.license_key) {
                setLicense(data);
                setLoading(false);
                localStorage.setItem('license_key', data.license_key);
                return true;
            }
        } catch {
            // ignore, retry
        }
        return false;
    }, []);

    useEffect(() => {
        let attempts = 0;
        const maxAttempts = 12;
        const poll = async () => {
            const found = await fetchLicense();
            if (found) return;
            attempts++;
            setPollCount(attempts);
            if (attempts < maxAttempts) {
                setTimeout(poll, 2500);
            } else {
                setLoading(false);
            }
        };
        poll();
    }, [fetchLicense]);

    const handleCopyKey = () => {
        if (!license?.license_key) return;
        navigator.clipboard.writeText(license.license_key);
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
    };

    const panelStyle: React.CSSProperties = {
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        padding: '1.125rem 1.25rem',
        marginBottom: '1rem',
    };

    return (
        <div style={{ maxWidth: '680px', margin: '0 auto', padding: '2rem 1rem' }}>
            {/* Header */}
            <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
                <div style={{
                    width: '3.5rem', height: '3.5rem',
                    border: '2px solid var(--mint)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    margin: '0 auto 1rem',
                    boxShadow: '0 0 20px rgba(0,255,133,0.3)',
                }}>
                    <CheckCircle size={28} style={{ color: 'var(--mint)' }} />
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, letterSpacing: '0.1em', color: 'var(--text-primary)', marginBottom: '0.4rem' }}>
                    WELCOME TO A.B.S.O.L.U.T.E.
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                    {PLAN_LABELS[plan] || plan.toUpperCase()} PLAN ACTIVATED — ANALYTICAL ENGINE READY
                </div>
            </div>

            {/* License Key Card */}
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.875rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                    <Key size={13} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        YOUR LICENSE KEY
                    </span>
                </div>

                {loading ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.75rem 0' }}>
                        <Loader2 size={16} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                            ACTIVATING LICENSE{pollCount > 0 ? ` (${pollCount}/12)` : ''}…
                        </span>
                    </div>
                ) : license?.license_key ? (
                    <>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.875rem', marginBottom: '0.6rem' }}>
                            <code style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.12em', color: 'var(--cyan)', userSelect: 'all' as const }}>
                                {license.license_key}
                            </code>
                            <button
                                onClick={handleCopyKey}
                                style={{
                                    display: 'flex', alignItems: 'center', gap: '0.3rem',
                                    padding: '0.35rem 0.75rem',
                                    background: copied ? 'var(--mint)' : 'var(--cyan)',
                                    color: '#000', border: 'none',
                                    fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
                                    letterSpacing: '0.08em', cursor: 'pointer',
                                }}
                            >
                                {copied ? <><CheckCircle size={11} /> COPIED</> : <><Copy size={11} /> COPY</>}
                            </button>
                        </div>
                        <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap', marginBottom: '0.6rem' }}>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                TIER: <span style={{ color: 'var(--mint)' }}>{(license.tier || '—').toUpperCase()}</span>
                            </div>
                            {license.expires_at && (
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                                    EXPIRES: <span style={{ color: 'var(--text-primary)' }}>{new Date(license.expires_at).toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' })}</span>
                                </div>
                            )}
                        </div>
                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.4rem', padding: '0.5rem 0.6rem', border: '1px solid rgba(245,158,11,0.3)', background: 'rgba(245,158,11,0.05)' }}>
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                                ▲ SAVE THIS KEY — LINKED TO YOUR SERVER. FIND ANYTIME IN{' '}
                                <a href="/license" style={{ color: 'var(--amber)', textDecoration: 'underline' }}>LICENSE</a> SECTION.
                            </span>
                        </div>
                    </>
                ) : (
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.04em', padding: '0.5rem 0' }}>
                        LICENSE PROCESSING — CHECK{' '}
                        <a href="/license" style={{ color: 'var(--cyan)' }}>LICENSE SECTION</a>{' '}
                        IN A FEW MINUTES.
                    </div>
                )}
            </div>

            {/* Installation Steps */}
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem', paddingBottom: '0.5rem', borderBottom: '1px solid var(--border)' }}>
                    <Terminal size={13} style={{ color: 'var(--mint)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                        INSTALL ON YOUR SERVER
                    </span>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                    {SDK_INSTALL_STEPS.map(item => (
                        <div key={item.step} style={{ display: 'flex', gap: '0.875rem' }}>
                            <div style={{
                                flexShrink: 0,
                                width: '1.5rem', height: '1.5rem',
                                border: '1px solid var(--cyan)',
                                display: 'flex', alignItems: 'center', justifyContent: 'center',
                                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                                color: 'var(--cyan)',
                            }}>
                                {item.step}
                            </div>
                            <div style={{ flex: 1, minWidth: 0 }}>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em' }}>{item.title.toUpperCase()}</div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.04em', marginTop: '0.1rem' }}>{item.description}</div>
                                {item.code && <CodeBlock code={item.code} licenseKey={license?.license_key || ''} />}
                                {item.step === 1 && (
                                    <a href="/docs/sdk/download" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.3rem', marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', textDecoration: 'none' }}>
                                        <Download size={11} />
                                        DOWNLOAD SDK
                                        <ExternalLink size={9} />
                                    </a>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Architecture note */}
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
                    <Server size={13} style={{ color: 'var(--text-dim)', flexShrink: 0, marginTop: '0.05rem' }} />
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '0.04em', marginBottom: '0.25rem' }}>
                            A.B.S.O.L.U.T.E. RUNS ON YOUR INFRASTRUCTURE
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.5 }}>
                            The SDK executes all computations on your server — your data never leaves your infrastructure.
                            This dashboard shows statistics reported by your SDK.
                        </div>
                    </div>
                </div>
            </div>

            {/* Actions */}
            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                <button
                    onClick={() => router.push('/dashboard')}
                    style={{
                        flex: '1 1 140px',
                        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
                        padding: '0.75rem',
                        background: 'var(--cyan)', color: '#000',
                        border: 'none',
                        fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
                        letterSpacing: '0.1em', cursor: 'pointer',
                    }}
                >
                    <Zap size={13} />
                    [ GO TO DASHBOARD ]
                </button>
                <a
                    href="/docs"
                    style={{
                        flex: '1 1 140px',
                        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem',
                        padding: '0.75rem',
                        background: 'transparent', color: 'var(--text-primary)',
                        border: '1px solid var(--border)',
                        fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
                        letterSpacing: '0.1em', textDecoration: 'none',
                    }}
                >
                    <ExternalLink size={13} />
                    [ READ THE DOCS ]
                </a>
            </div>
        </div>
    );
}
