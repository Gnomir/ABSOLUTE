'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { AlertTriangle, Bot, Send, X, CheckCircle2 } from 'lucide-react';
import { SupportService } from '@/lib/services/support-service';

// K-227 (02.09.2026) — global JS error catcher + report popup.
//
// Partner: a script hits an error, user clicks a button, a popup lets
// them send a report to a "ШІ-експерт" who can fix it "в туж хвилину" or
// "ще якось". Deliberately honest scope: there is no live pipeline that
// auto-patches production code from an anonymous browser report -- that
// would be unsafe (mutating shipped code from unverified user input).
// What this DOES give the user, both real and already working:
//   1. A durable report (backend: api/routes/support.py) an admin
//      actually reviews (/admin/monitoring) -- not a black hole.
//   2. An immediate hand-off to the AI Lab Assistant with the error's
//      real context pre-filled (same /assistant?q= mechanism as K-226's
//      help-page FAQ) -- a real natural-language agent that can often
//      explain the problem or suggest a workaround in the same session,
//      which is the honest version of "help right now".
//
// Catches window.onerror (uncaught exceptions) and 'unhandledrejection'
// (a rejected Promise nobody caught) -- both are genuine "something
// broke" signals; normal try/catch and .catch() error handling
// elsewhere in the app never reaches either, so this does not fire on
// routine, already-handled API errors (e.g. a 401 redirect).
//
// Captures only the FIRST error per page load (a cascading failure can
// throw dozens of times per second -- one banner, not a flood) and
// dedupes across page navigations within the same tab session so the
// banner does not reappear for an error the user already dismissed.

interface CaughtError {
    message: string;
    stack?: string;
}

const reportedMessages = new Set<string>();

export function ErrorReportWidget() {
    const router = useRouter();
    const [caught, setCaught] = useState<CaughtError | null>(null);
    const [showModal, setShowModal] = useState(false);
    const [note, setNote] = useState('');
    const [sending, setSending] = useState(false);
    const [sendError, setSendError] = useState('');
    const [sentId, setSentId] = useState<number | null>(null);
    const firstCaughtRef = useRef(false);

    useEffect(() => {
        function handleError(event: ErrorEvent) {
            if (firstCaughtRef.current) return;
            const message = event.message || 'Невідома помилка скрипту';
            if (reportedMessages.has(message)) return;
            firstCaughtRef.current = true;
            reportedMessages.add(message);
            setCaught({
                message,
                stack: event.error?.stack ? String(event.error.stack).slice(0, 4000) : undefined,
            });
        }

        function handleRejection(event: PromiseRejectionEvent) {
            if (firstCaughtRef.current) return;
            const reason = event.reason;
            const message = reason instanceof Error ? reason.message : String(reason);
            if (!message || reportedMessages.has(message)) return;
            firstCaughtRef.current = true;
            reportedMessages.add(message);
            setCaught({
                message: `Необроблене відхилення Promise: ${message}`,
                stack: reason instanceof Error && reason.stack ? String(reason.stack).slice(0, 4000) : undefined,
            });
        }

        window.addEventListener('error', handleError);
        window.addEventListener('unhandledrejection', handleRejection);
        return () => {
            window.removeEventListener('error', handleError);
            window.removeEventListener('unhandledrejection', handleRejection);
        };
    }, []);

    function dismissBanner() {
        setCaught(null);
    }

    function openModal() {
        setSendError('');
        setSentId(null);
        setNote('');
        setShowModal(true);
    }

    async function sendReport() {
        if (!caught) return;
        setSending(true);
        setSendError('');
        try {
            const res = await SupportService.submitErrorReport({
                page_url: window.location.pathname + window.location.search,
                error_message: caught.message,
                error_stack: caught.stack,
                user_agent: navigator.userAgent,
                viewport: `${window.innerWidth}x${window.innerHeight}`,
                user_note: note || undefined,
            });
            setSentId(res.report_id);
        } catch {
            // Deliberately NOT re-thrown -- a failed report-submission
            // must never itself trigger another unhandledrejection and
            // loop the widget back into its own error-catcher.
            setSendError('Не вдалося надіслати звіт. Спробуйте пізніше або скористайтесь кнопкою "Запитати ШІ-помічника" нижче.');
        } finally {
            setSending(false);
        }
    }

    function askAssistant() {
        if (!caught) return;
        const context =
            `Помилка на сторінці ${window.location.pathname}: ${caught.message}\n` +
            `Браузер: ${navigator.userAgent}\n` +
            (note ? `Що я робив(ла): ${note}\n` : '') +
            `Питання: `;
        router.push(`/assistant?q=${encodeURIComponent(context)}`);
        setShowModal(false);
        setCaught(null);
    }

    if (!caught) return null;

    return (
        <>
            {/* Corner banner — deliberately small, never blocks the page */}
            {!showModal && (
                <div
                    style={{
                        position: 'fixed', bottom: '1rem', right: '1rem', zIndex: 50,
                        display: 'flex', alignItems: 'center', gap: '0.6rem',
                        background: 'var(--bg-panel)', border: '1px solid var(--red)', borderLeft: '3px solid var(--red)',
                        padding: '0.6rem 0.8rem', maxWidth: '360px', boxShadow: '0 4px 16px rgba(0,0,0,0.3)',
                    }}
                >
                    <AlertTriangle size={16} style={{ color: 'var(--red)', flexShrink: 0 }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', flex: 1 }}>
                        Сталася помилка на сторінці.
                    </span>
                    <button
                        onClick={openModal}
                        style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--red)', background: 'transparent', border: '1px solid var(--red)', padding: '0.3rem 0.5rem', cursor: 'pointer', whiteSpace: 'nowrap' }}
                    >
                        ПОВІДОМИТИ
                    </button>
                    <button onClick={dismissBanner} style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', padding: 0 }} aria-label="Закрити">
                        <X size={13} />
                    </button>
                </div>
            )}

            {showModal && (
                <div
                    style={{ position: 'fixed', inset: 0, zIndex: 60, background: 'rgba(7,10,19,0.85)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1rem' }}
                    onClick={() => setShowModal(false)}
                >
                    <div
                        style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--red)', padding: '1.25rem', maxWidth: '480px', width: '100%', display: 'flex', flexDirection: 'column', gap: '0.9rem' }}
                        onClick={(e) => e.stopPropagation()}
                    >
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                            <AlertTriangle size={16} style={{ color: 'var(--red)' }} />
                            <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ЗВІТ ПРО ПОМИЛКУ</h2>
                            <button onClick={() => setShowModal(false)} style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }} aria-label="Закрити">
                                <X size={15} />
                            </button>
                        </div>

                        {sentId !== null ? (
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem' }}>
                                <CheckCircle2 size={16} />
                                Звіт #{sentId} надіслано команді. Дякуємо — це реально допомагає знаходити нехарактерні помилки (не той браузер, не встановлено розширення тощо).
                            </div>
                        ) : (
                            <>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    Ця інформація буде надіслана разом зі звітом — сторінка, повідомлення помилки, ваш браузер:
                                </div>
                                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.6rem 0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', wordBreak: 'break-word', maxHeight: '100px', overflowY: 'auto' }}>
                                    {caught.message}
                                </div>

                                <div>
                                    <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>
                                        (опційно) Що ви робили, коли сталася помилка?
                                    </label>
                                    <textarea
                                        value={note}
                                        onChange={(e) => setNote(e.target.value)}
                                        rows={2}
                                        placeholder="Напр.: натиснув ЗАПУСТИТИ СКРИНІНГ з порожнім полем мішені..."
                                        style={{ width: '100%', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', padding: '0.5rem', resize: 'vertical' }}
                                    />
                                </div>

                                {sendError && (
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{sendError}</div>
                                )}

                                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                                    <button
                                        onClick={sendReport}
                                        disabled={sending}
                                        style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem', background: 'var(--red)', color: '#fff', border: 'none', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: sending ? 'default' : 'pointer', opacity: sending ? 0.6 : 1 }}
                                    >
                                        <Send size={12} /> {sending ? 'НАДСИЛАННЯ...' : 'НАДІСЛАТИ ЗВІТ КОМАНДІ'}
                                    </button>
                                    <button
                                        onClick={askAssistant}
                                        style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem', background: 'transparent', border: '1px dashed var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: 'pointer' }}
                                    >
                                        <Bot size={12} /> ЗАПИТАТИ ШІ-ПОМІЧНИКА ЗАРАЗ
                                    </button>
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                    Звіт іде команді на розгляд (не автоматичний фікс). ШІ-помічник — реальний агент, що може одразу пояснити чи підказати обхід.
                                </div>
                            </>
                        )}
                    </div>
                </div>
            )}
        </>
    );
}
