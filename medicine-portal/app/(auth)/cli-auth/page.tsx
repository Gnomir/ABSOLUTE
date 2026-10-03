'use client';

import { CheckCircle2, Copy, Eye, EyeOff, Loader2, Terminal, TriangleAlert } from 'lucide-react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';

// K-449 (`aqoe login`): the CLI starts a local, 127.0.0.1-only HTTP server
// on a random port, opens this page with ?port=<port>&state=<state>, and
// waits for a GET /callback?token=...&state=... on that local server. This
// page's only job is: confirm the visitor is logged in (bouncing through
// /login?next=... if not, preserving these params), fetch that session's
// own token from GET /auth/cli-token, and hand it to the CLI's local server
// via a top-level browser navigation (not fetch/XHR -- a plain navigation
// to http://127.0.0.1 from an https page is not blocked by mixed-content
// rules, unlike a subresource request would be). The manual copy/paste
// fallback below exists for headless/SSH CLI sessions, where the browser
// and the CLI are on different machines and localhost can't bridge them.
//
// K-449 live-verified fix #1: this deliberately does NOT gate on useAuth()'s
// isAuthenticated/isLoading. That context refetches /auth/me exactly once,
// on AuthProvider's initial mount -- right after a fresh login's
// router.push() lands here (same SPA session, no remount), it still holds
// the PRE-login snapshot (user=null) for some time, since nothing re-runs
// refreshUser() on navigation. Trusting it here produced a real, reproduced
// /login<->/cli-auth redirect loop (browser nav log: 5 round-trips) in live
// testing. Calling GET /auth/cli-token directly sidesteps this entirely --
// cookies go out with every request regardless of React state, so a
// just-completed login already succeeds here even while the client cache
// is stale; only a REAL 401 bounces to /login.
//
// K-449 live-verified fix #2: the fetch below uses plain `fetch()`, not the
// shared `apiClient` (axios) instance -- mirroring auth-context.tsx's own
// refreshUser(), for the identical reason stated there. apiClient's 401
// interceptor tries a silent refresh and, on failure, hard-redirects to a
// bare `/login` via `window.location.href` and then returns a Promise that
// never resolves OR rejects -- so a `.catch()` on the original call never
// runs either way. Going through apiClient here would silently drop the
// port/state this page needs to hand back to /login's `next` param.

function _validPort(raw: string | null): number | null {
    if (!raw) return null;
    const n = Number(raw);
    if (!Number.isInteger(n) || n < 1 || n > 65535) return null;
    return n;
}

type Phase = 'checking' | 'redirecting-to-login' | 'relaying' | 'done' | 'error';

function CliAuthContent() {
    const router = useRouter();
    const searchParams = useSearchParams();

    const port = _validPort(searchParams.get('port'));
    const state = searchParams.get('state') ?? '';

    const [phase, setPhase] = useState<Phase>('checking');
    const [error, setError] = useState('');
    const [token, setToken] = useState('');
    const [userId, setUserId] = useState('');
    const [showToken, setShowToken] = useState(false);
    const attempted = useRef(false);

    const linkIsValid = port !== null && state.length > 0;

    useEffect(() => {
        if (!linkIsValid) {
            setPhase('error');
            setError('Невірне посилання. Запустіть "aqoe login" знову з термінала.');
            return;
        }
        if (attempted.current) return;
        attempted.current = true;

        setPhase('relaying');
        (async () => {
            try {
                const res = await fetch('/api/v1/auth/cli-token', {
                    headers: { 'X-Requested-With': 'XMLHttpRequest' },
                    credentials: 'include',
                });
                if (res.status === 401) {
                    setPhase('redirecting-to-login');
                    const dest = `/cli-auth?port=${port}&state=${encodeURIComponent(state)}`;
                    router.replace(`/login?next=${encodeURIComponent(dest)}`);
                    return;
                }
                if (!res.ok) throw new Error(`HTTP ${res.status}`);
                const data = await res.json();
                const t = data?.access_token as string;
                if (!t) throw new Error('empty token');
                setToken(t);
                setUserId(data?.user_id ?? '');
                const callbackUrl =
                    `http://127.0.0.1:${port}/callback?token=${encodeURIComponent(t)}` +
                    `&state=${encodeURIComponent(state)}`;
                window.location.href = callbackUrl;
                // The browser may navigate away immediately -- this timer
                // only fires if that navigation was blocked/ignored (e.g.
                // the CLI's local server isn't actually listening, or the
                // CLI runs on a different machine over SSH).
                setTimeout(() => setPhase('done'), 1200);
            } catch {
                setPhase('error');
                setError('Не вдалося отримати токен сесії. Спробуйте увійти знову.');
            }
        })();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [linkIsValid]);

    const copyToken = async () => {
        try {
            await navigator.clipboard.writeText(token);
            toast.success('Токен скопійовано');
        } catch {
            toast.error('Не вдалося скопіювати — виділіть і скопіюйте вручну');
        }
    };

    return (
        <div style={{
            width: '100%',
            maxWidth: '460px',
            background: 'var(--bg-panel)',
            border: '1px solid var(--border)',
            borderTop: '3px solid var(--cyan)',
            padding: '2rem',
        }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', marginBottom: '1.5rem' }}>
                <Terminal size={16} style={{ color: 'var(--cyan)' }} />
                <span style={{
                    fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700,
                    letterSpacing: '0.1em', color: 'var(--cyan)',
                }}>
                    AQOE CLI · АВТОРИЗАЦІЯ
                </span>
            </div>

            {phase === 'error' && (
                <div style={{ textAlign: 'center' }}>
                    <TriangleAlert size={28} style={{ color: 'var(--red)', marginBottom: '0.75rem' }} />
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--red)', letterSpacing: '0.04em', lineHeight: 1.6 }}>
                        {error}
                    </div>
                </div>
            )}

            {(phase === 'checking' || phase === 'redirecting-to-login' || phase === 'relaying') && (
                <div style={{ textAlign: 'center' }}>
                    <Loader2 size={24} className="spin" style={{ color: 'var(--cyan)', marginBottom: '0.75rem' }} />
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-dim)', letterSpacing: '0.06em' }}>
                        {phase === 'redirecting-to-login'
                            ? 'Потрібен вхід у систему...'
                            : 'Передача токена у CLI...'}
                    </div>
                </div>
            )}

            {(phase === 'relaying' || phase === 'done') && token && (
                <div style={{ marginTop: '1.5rem', paddingTop: '1.25rem', borderTop: '1px solid var(--border)' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                        <CheckCircle2 size={14} style={{ color: 'var(--mint)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', letterSpacing: '0.06em' }}>
                            ВХІД ВИКОНАНО ЯК {userId}
                        </span>
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.6, marginBottom: '0.75rem' }}>
                        Якщо термінал не підхопив це автоматично — закрийте цю вкладку
                        й поверніться туди. Якщо CLI працює на ІНШІЙ машині (напр. через
                        SSH), localhost-переадресація не спрацює — скопіюйте токен нижче
                        і виконайте:
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--cyan)', marginBottom: '0.5rem' }}>
                        aqoe auth set-token &lt;ТОКЕН&gt;
                    </div>
                    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                        <input
                            readOnly
                            value={showToken ? token : '•'.repeat(32)}
                            style={{
                                flex: 1, padding: '0.5rem 0.6rem', background: 'var(--bg-void)',
                                border: '1px solid var(--border)', color: 'var(--text-primary)',
                                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', outline: 'none',
                            }}
                        />
                        <button
                            type="button"
                            onClick={() => setShowToken(s => !s)}
                            title={showToken ? 'Сховати' : 'Показати'}
                            style={{ background: 'none', border: '1px solid var(--border)', padding: '0.5rem', cursor: 'pointer', color: 'var(--text-dim)' }}
                        >
                            {showToken ? <EyeOff size={13} /> : <Eye size={13} />}
                        </button>
                        <button
                            type="button"
                            onClick={copyToken}
                            title="Копіювати"
                            style={{ background: 'none', border: '1px solid var(--border)', padding: '0.5rem', cursor: 'pointer', color: 'var(--cyan)' }}
                        >
                            <Copy size={13} />
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}

export default function CliAuthPage() {
    return (
        <Suspense>
            <CliAuthContent />
        </Suspense>
    );
}
