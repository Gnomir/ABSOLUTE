'use client';

// K-310 (19.09.2026, audit/findings/K.md): partner directive -- "ШІ
// асистент повинен допомагати усім на сайті, а не лише на одній
// сторінці... якщо ми зробимо цей інтерфейс чату у спливаючому вікні,
// начебто відокремлений... тоді ми можемо рухатись по різним сторінках,
// а чат буде незмінним?" -- yes: mounted once in (dashboard)/layout.tsx
// (same pattern as the pre-existing ErrorReportWidget), so Next.js never
// remounts it on client-side navigation between pages that share this
// layout -- its session/message state survives exactly like the partner
// described, with zero extra plumbing needed for that part.
//
// Deliberately reuses the REAL, already-working backend (POST /lab/
// session/start, POST /lab/session/{id}/ask) and the exact same message
// types/tool-call humanization/markdown rendering as the full /assistant
// page (lib/lab-assistant-shared.tsx) -- this is a compact alternative
// presentation of the same real agent, not a second implementation that
// could silently drift from the first (the K-309 protein_lookup fix
// benefits both automatically).
import { useEffect, useRef, useState } from 'react';
import { usePathname } from 'next/navigation';
import {
  Bot, Loader2, MessageSquare, Send, X, ExternalLink, History, Plus,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import {
  type SessionInfo, type ChatMessage, type PastSession, type AgentMode,
  ACCENT, humanizeToolCall, formatRelativeTime, MarkdownMessage, CopyButton, EngineBadge,
} from '@/lib/lab-assistant-shared';

export function FloatingAssistant() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pastSessions, setPastSessions] = useState<PastSession[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Never show the floating widget on the full /assistant page itself --
  // that page already IS the chat, a second copy on top of it would be
  // pure redundant clutter, not "help on every page."
  const onAssistantPage = pathname?.startsWith('/assistant');

  useEffect(() => {
    if (!open) return;
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, open]);

  function fetchPastSessions() {
    apiClient.get('/lab/sessions').then(r => setPastSessions(r.data.sessions ?? [])).catch(() => {});
  }

  useEffect(() => { if (open) fetchPastSessions(); }, [open]);

  function autoResize(el: HTMLTextAreaElement | null) {
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 100)}px`;
  }

  function startNewChat() {
    setSession(null);
    setMessages([]);
    setInput('');
    setError('');
    setShowHistory(false);
    setTimeout(() => inputRef.current?.focus(), 50);
  }

  async function resumeSession(s: PastSession) {
    setError('');
    setShowHistory(false);
    try {
      const res = await apiClient.get(`/lab/session/${s.session_id}`);
      const data = res.data;
      setSession({ session_id: data.session_id, mode: data.mode, user_level: data.user_level, status: 'ready' });
      const resumedAt = new Date(s.updated_at).getTime();
      setMessages((data.history ?? []).map((m: { role: 'user' | 'assistant'; content: string }) => ({
        role: m.role, content: m.content, timestamp: resumedAt,
      })));
    } catch (e: unknown) {
      setError(extractApiError(e, 'Не вдалося відкрити чат'));
    }
  }

  // Same real logic as app/(dashboard)/assistant/page.tsx::ChatTab's
  // sendMessage() -- see that file's comment for why the 90s timeout
  // (multi-tool BYOK LLM turns can run several sequential model calls
  // server-side, api/utils/lab_agent.py::_llm_respond).
  async function sendMessage() {
    if (!input.trim() || loading) return;
    const text = input.trim();
    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    setLoading(true);
    setError('');

    let activeSession = session;
    if (!activeSession) {
      try {
        const startRes = await apiClient.post('/lab/session/start', {
          mode: 'semi_auto' as AgentMode, user_level: 'beginner',
        });
        activeSession = startRes.data;
        setSession(activeSession);
        if (activeSession!.greeting) {
          setMessages([{ role: 'assistant', content: activeSession!.greeting, timestamp: Date.now() }]);
        }
      } catch (e: unknown) {
        setError(extractApiError(e, 'Не вдалося почати чат'));
        setLoading(false);
        setInput(text);
        return;
      }
    }

    setMessages(prev => [...prev, { role: 'user', content: text, timestamp: Date.now() }]);
    try {
      const res = await apiClient.post(`/lab/session/${activeSession!.session_id}/ask`, { message: text }, { timeout: 90000 });
      const data = res.data;
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.response ?? data.message ?? '(no response)',
        error_detected: data.error_detected === true,
        turn: data.turn,
        timestamp: Date.now(),
        tools_called: Array.isArray(data.tools_called) ? data.tools_called : undefined,
        engine: data.engine === 'llm' || data.engine === 'rule_based' ? data.engine : undefined,
      }]);
      if (data.turn === 1) fetchPastSessions();
    } catch (e: unknown) {
      const detail = extractApiError(e, 'Помилка запиту');
      setError(detail);
      setMessages(prev => [...prev, { role: 'assistant', content: `Помилка: ${detail}`, timestamp: Date.now() }]);
    } finally {
      setLoading(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  }

  if (onAssistantPage) return null;

  return (
    <>
      {/* Collapsed: floating action button, same fixed-corner convention
          as ErrorReportWidget so the two never overlap (that one anchors
          bottom-left via its own modal; this anchors bottom-right). */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Відкрити AI-помічника"
          style={{
            position: 'fixed', bottom: '1.25rem', right: '1.25rem', zIndex: 40,
            width: '3.25rem', height: '3.25rem', borderRadius: '50%',
            background: ACCENT, border: 'none', cursor: 'pointer',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            boxShadow: '0 4px 16px rgba(0,0,0,0.35)',
          }}
        >
          <Bot size={22} style={{ color: '#fff' }} />
        </button>
      )}

      {/* Expanded panel -- fixed position, independent of page scroll/layout,
          so navigating between pages never unmounts or resets it (the
          component itself lives in (dashboard)/layout.tsx, outside {children}). */}
      {open && (
        <div style={{
          position: 'fixed', bottom: '1.25rem', right: '1.25rem', zIndex: 40,
          width: 'min(380px, calc(100vw - 2rem))', height: 'min(560px, calc(100vh - 6rem))',
          background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem',
          boxShadow: '0 8px 32px rgba(0,0,0,0.45)', display: 'flex', flexDirection: 'column', overflow: 'hidden',
        }}>
          <div style={{
            display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.6rem 0.75rem',
            borderBottom: '1px solid var(--border)', background: 'var(--bg-elevated, var(--bg-void))', flexShrink: 0,
          }}>
            <Bot size={15} style={{ color: ACCENT }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              AI-ПОМІЧНИК
            </span>
            <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.1rem' }}>
              <button onClick={startNewChat} title="Новий чат" style={iconBtnStyle}><Plus size={14} /></button>
              <button onClick={() => setShowHistory(v => !v)} title="Історія чатів" style={{ ...iconBtnStyle, color: showHistory ? ACCENT : 'var(--text-dim)' }}><History size={14} /></button>
              <a href="/assistant" title="Відкрити на повну сторінку" style={iconBtnStyle}><ExternalLink size={14} /></a>
              <button onClick={() => setOpen(false)} title="Згорнути" style={iconBtnStyle}><X size={14} /></button>
            </div>
          </div>

          {showHistory ? (
            <div style={{ flex: 1, overflowY: 'auto', padding: '0.5rem' }}>
              {pastSessions.length === 0 ? (
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', padding: '0.75rem', textAlign: 'center' }}>
                  Ще немає чатів
                </p>
              ) : pastSessions.map(s => (
                <button
                  key={s.session_id}
                  onClick={() => resumeSession(s)}
                  style={{
                    display: 'block', width: '100%', textAlign: 'left', background: 'var(--bg-void)',
                    border: '1px solid var(--border)', borderRadius: '0.5rem', padding: '0.5rem 0.65rem',
                    marginBottom: '0.35rem', cursor: 'pointer', color: 'var(--text-primary)',
                  }}
                >
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.64rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {s.title || 'Без назви'}
                  </div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
                    {new Date(s.updated_at).toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit' })} · {new Date(s.updated_at).toLocaleTimeString('uk-UA', { hour: '2-digit', minute: '2-digit' })}
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <div style={{ flex: 1, overflowY: 'auto', padding: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
              {messages.length === 0 && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '1rem 0.25rem' }}>
                  <MessageSquare size={13} style={{ color: 'var(--text-dim)', flexShrink: 0 }} />
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', margin: 0 }}>
                    Запитайте про скринінг, ADMET, білки чи будь-який інструмент сайту.
                  </p>
                </div>
              )}
              {messages.map((msg, i) => (
                <div key={i} style={{ display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start' }}>
                  <div style={{
                    maxWidth: '88%', borderRadius: '0.6rem', padding: '0.5rem 0.7rem', fontSize: '0.72rem', lineHeight: 1.5,
                    ...(msg.role === 'user'
                      ? { background: 'rgba(28,138,75,0.15)', border: '1px solid rgba(28,138,75,0.3)', color: 'var(--text-primary)' }
                      : { background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)' }),
                  }}>
                    {msg.role === 'assistant' ? <MarkdownMessage content={msg.content} /> : <span style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</span>}
                    {msg.tools_called && msg.tools_called.length > 0 && (
                      <div style={{ marginTop: '0.35rem', display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                        {msg.tools_called.map((tc, ti) => (
                          <div key={ti} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--mint)', display: 'flex', gap: '0.3rem' }}>
                            <span>✓</span><span>{humanizeToolCall(tc)}</span>
                          </div>
                        ))}
                      </div>
                    )}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.54rem', color: 'var(--text-dim)' }}>
                      <span>{formatRelativeTime(msg.timestamp)}</span>
                      {msg.role === 'assistant' && <EngineBadge engine={msg.engine} />}
                      {msg.role === 'assistant' && <CopyButton text={msg.content} />}
                    </div>
                  </div>
                </div>
              ))}
              {loading && (
                <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
                  <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', borderRadius: '0.6rem', padding: '0.5rem 0.7rem' }}>
                    <Loader2 size={13} style={{ color: ACCENT, animation: 'spin 0.8s linear infinite' }} />
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}

          {error && !showHistory && (
            <div style={{ padding: '0.4rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)', borderTop: '1px solid var(--border)' }}>
              {error}
            </div>
          )}

          {!showHistory && (
            <div style={{ display: 'flex', gap: '0.4rem', padding: '0.6rem', borderTop: '1px solid var(--border)', flexShrink: 0 }}>
              <textarea
                ref={inputRef}
                value={input}
                onChange={e => { setInput(e.target.value); autoResize(e.target); }}
                onKeyDown={handleKeyDown}
                placeholder="Напишіть повідомлення…"
                rows={1}
                style={{
                  flex: 1, background: 'var(--bg-void)', border: '1px solid var(--border)',
                  color: 'var(--text-primary)', fontSize: '0.7rem', borderRadius: '0.5rem',
                  padding: '0.5rem 0.65rem', resize: 'none', outline: 'none', fontFamily: 'inherit', maxHeight: '100px',
                }}
              />
              <button onClick={sendMessage} disabled={loading || !input.trim()} style={{
                display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
                width: '2.2rem', borderRadius: '0.5rem', border: 'none',
                background: loading || !input.trim() ? 'var(--bg-elevated, var(--border))' : ACCENT,
                color: loading || !input.trim() ? 'var(--text-dim)' : '#fff',
                cursor: loading || !input.trim() ? 'not-allowed' : 'pointer',
              }}>
                <Send size={14} />
              </button>
            </div>
          )}
        </div>
      )}
    </>
  );
}

const iconBtnStyle: React.CSSProperties = {
  display: 'flex', alignItems: 'center', justifyContent: 'center',
  width: '1.6rem', height: '1.6rem', background: 'none', border: 'none',
  color: 'var(--text-dim)', cursor: 'pointer', borderRadius: '0.3rem',
  textDecoration: 'none',
};
