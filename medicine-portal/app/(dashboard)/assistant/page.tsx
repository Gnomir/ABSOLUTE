'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  AlertCircle,
  Award,
  Bot,
  Check,
  Copy,
  Eye,
  EyeOff,
  FlaskConical,
  Key,
  Loader2,
  MessageSquare,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  User,
  Wrench,
  Zap,
} from 'lucide-react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import apiClient, { extractApiError } from '@/lib/api-client';
import { ModuleLayout } from '@/components/module/ModuleLayout';

// ─── Types ────────────────────────────────────────────────────────────────────

interface SessionInfo {
  session_id: string;
  mode: string;
  user_level: string;
  greeting?: string;
  instructions?: string;
  status: string;
}

// GET /lab/session/{id}/ask -- agent_respond()'s tools_called, previously
// computed by the backend and silently discarded here (same "real data
// computed, then thrown away before the UI" pattern found and fixed
// several times earlier this session -- grover_math.py's epsilon clamp,
// pharma_discovery.py's amplitude disclosure, chemistry.py's
// homo_lumo_gap_note). result_preview is a size-bounded real slice of
// what the tool actually returned (core/… no -- api/utils/lab_agent.py::
// _bounded_preview()), not just field names.
interface ToolCallLogEntry {
  tool: string;
  input?: Record<string, unknown>;
  result_keys?: string[];
  result_preview?: unknown;
}

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  error_detected?: boolean;
  turn?: number;
  timestamp: number;
  tools_called?: ToolCallLogEntry[];
}

interface AutoResult {
  status: string;
  steps_completed: number | string;
  goal: string;
  certificate_id?: string;
  report?: string;
  error?: string;
}

interface CapabilityTool {
  name: string;
  description: string;
}

interface CapabilityMode {
  description: string;
  use_case: string;
  behavior: string;
}

interface Capabilities {
  module: string;
  version: string;
  // 2026-08-09: was Record<string, string> — GET /lab/capabilities actually
  // returns a nested object per mode ({description, use_case, behavior}),
  // not a plain string. Rendering `desc` directly as a React child with the
  // wrong type crashed the whole tab (React error #31, confirmed live —
  // clicking "Capabilities" took down the entire page, not just this panel).
  modes: Record<string, CapabilityMode>;
  tools: CapabilityTool[];
  llm_backend: string;
  user_levels?: Record<string, string>;
}

interface CredentialInfo {
  provider: string;
  key_last4: string;
  model_override: string | null;
  is_active: boolean;
  updated_at: string | null;
}

// GET /lab/sessions -- durable chat history behind "кабінет як дашборд
// активності": every chat that's had at least one real message, named
// (title) and resumable, regardless of whether it's still active or
// already marked complete.
interface PastSession {
  session_id: string;
  mode: string;
  user_level: string;
  title: string | null;
  status: string;
  total_turns: number;
  created_at: string;
  updated_at: string;
}

const PROVIDER_LABELS: Record<string, string> = {
  anthropic: 'Claude (Anthropic)',
  gemini: 'Gemini (Google)',
  openai: 'GPT (OpenAI)',
  qwen: 'Qwen (Alibaba)',
  kimi: 'Kimi (Moonshot)',
  openrouter: 'OpenRouter (мультимодельний)',
};

type AgentMode = 'manual' | 'semi_auto';
type UserLevel = 'professional' | 'beginner';

const ACCENT = 'var(--mint)';

// ─── Quick-start templates ────────────────────────────────────────────────────
// 2026-08-09: was generic OTC-drug examples (Ibuprofen/Aspirin/Paracetamol) that
// said nothing about what this platform actually does differently — replaced
// with examples that reflect the real, differentiated capabilities built into
// this pipeline: target-aware EGFR/kinase screening (core/target_reference_
// screening.py), CNS-penetration ML (core/cns_penetration_predictor.py), and
// cascade multi-stage screening (/pharma/cascade-screen).

const CHAT_TEMPLATES: { label: string; message: string; mode: AgentMode }[] = [
  { label: 'Скринінг за мішенню', message: "Перевір спорідненість Gefitinib до EGFR і розрахуй ADMET", mode: 'semi_auto' },
  { label: 'CNS-проникнення', message: "Чи проникає ця сполука через гематоенцефалічний бар'єр — перевір Caffeine", mode: 'semi_auto' },
  { label: 'Каскадний скринінг', message: 'Поясни каскадний скринінг Lipinski → ADMET → VQE', mode: 'manual' },
  { label: 'Формула AQOE', message: 'Що таке cos²(2εθ) в контексті AQOE?', mode: 'manual' },
];

const AUTO_TEMPLATES = [
  'Оціни Gefitinib як інгібітор EGFR — спорідненість, ADMET, CNS-проникнення',
  'Знайди кандидатів для NSCLC з високою спорідненістю до EGFR серед моєї бібліотеки',
  'Проаналізуй Osimertinib: PubChem + AlphaFold + VQE + ADMET + сертифікат',
  'Порівняй ADMET-профілі Erlotinib та Afatinib для вибору кандидата',
];

// ─── Shared styles ────────────────────────────────────────────────────────────

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  borderRadius: '0.75rem',
  padding: '1.25rem',
  display: 'flex',
  flexDirection: 'column',
  gap: '1rem',
};

const labelStyle: React.CSSProperties = {
  fontFamily: 'var(--font-mono)',
  fontSize: '0.6rem',
  color: 'var(--text-dim)',
  letterSpacing: '0.1em',
  textTransform: 'uppercase' as const,
  display: 'block',
  marginBottom: '0.375rem',
};

const modeBadgeStyle: Record<AgentMode, React.CSSProperties> = {
  manual: {
    background: 'rgba(59,130,246,0.15)',
    color: 'var(--cyan)',
    border: '1px solid rgba(59,130,246,0.4)',
  },
  semi_auto: {
    background: 'rgba(28,138,75,0.15)',
    color: 'var(--mint)',
    border: '1px solid rgba(28,138,75,0.4)',
  },
};

// ─── Message rendering helpers ─────────────────────────────────────────────────

function formatRelativeTime(ts: number): string {
  const diffSec = Math.round((Date.now() - ts) / 1000);
  if (diffSec < 5) return 'щойно';
  if (diffSec < 60) return `${diffSec}с тому`;
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}хв тому`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}год тому`;
  return new Date(ts).toLocaleDateString('uk-UA', { day: 'numeric', month: 'short' });
}

// Backend responses (both rule-based templates and real LLM output) use
// markdown -- **bold**, `| tables |`, bullet lists -- but the old renderer
// was a raw <pre>, so users saw literal asterisks/pipe characters instead
// of formatted text. Component overrides keep the existing dark/mono theme
// rather than react-markdown's default styling.
const markdownComponents: Components = {
  p: ({ children }) => <p style={{ margin: '0 0 0.5rem 0' }}>{children}</p>,
  strong: ({ children }) => <strong style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{children}</strong>,
  ul: ({ children }) => <ul style={{ margin: '0.25rem 0', paddingLeft: '1.25rem' }}>{children}</ul>,
  ol: ({ children }) => <ol style={{ margin: '0.25rem 0', paddingLeft: '1.25rem' }}>{children}</ol>,
  li: ({ children }) => <li style={{ marginBottom: '0.2rem' }}>{children}</li>,
  code: ({ children }) => (
    <code style={{
      fontFamily: 'var(--font-mono)', fontSize: '0.85em',
      background: 'var(--bg-void)', padding: '0.1rem 0.3rem', borderRadius: '3px',
    }}>{children}</code>
  ),
  table: ({ children }) => (
    <div style={{ overflowX: 'auto', margin: '0.5rem 0' }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: '0.85em' }}>{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th style={{
      textAlign: 'left', padding: '0.3rem 0.6rem', borderBottom: '1px solid var(--border)',
      color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', textTransform: 'uppercase',
    }}>{children}</th>
  ),
  td: ({ children }) => <td style={{ padding: '0.3rem 0.6rem', borderBottom: '1px solid var(--border)' }}>{children}</td>,
  h1: ({ children }) => <h3 style={{ fontSize: '0.95em', margin: '0.5rem 0 0.25rem', color: 'var(--text-primary)' }}>{children}</h3>,
  h2: ({ children }) => <h3 style={{ fontSize: '0.9em', margin: '0.5rem 0 0.25rem', color: 'var(--text-primary)' }}>{children}</h3>,
  h3: ({ children }) => <h3 style={{ fontSize: '0.85em', margin: '0.4rem 0 0.2rem', color: 'var(--text-primary)' }}>{children}</h3>,
  a: ({ children, href }) => <a href={href} style={{ color: 'var(--cyan)' }} target="_blank" rel="noopener noreferrer">{children}</a>,
  hr: () => <hr style={{ border: 'none', borderTop: '1px solid var(--border)', margin: '0.5rem 0' }} />,
  blockquote: ({ children }) => (
    <blockquote style={{ borderLeft: '2px solid var(--border)', paddingLeft: '0.6rem', margin: '0.4rem 0', color: 'var(--text-dim)' }}>
      {children}
    </blockquote>
  ),
};

function MarkdownMessage({ content }: { content: string }) {
  return (
    <div style={{ lineHeight: 1.6 }}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>{content}</ReactMarkdown>
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        } catch { /* clipboard permission denied — silently ignore */ }
      }}
      title="Копіювати відповідь"
      style={{
        display: 'flex', alignItems: 'center', gap: '0.25rem',
        background: 'none', border: 'none', cursor: 'pointer', padding: '0.15rem',
        color: copied ? 'var(--mint)' : 'var(--text-dim)',
        fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
      }}
    >
      {copied ? <Check size={11} /> : <Copy size={11} />}
    </button>
  );
}

// ─── Chat Tab ─────────────────────────────────────────────────────────────────

function ChatTab({ onSessionActiveChange }: { onSessionActiveChange?: (active: boolean) => void }) {
  const searchParams = useSearchParams();
  const [sessionMode, setSessionMode] = useState<AgentMode>('semi_auto');
  const [userLevel, setUserLevel] = useState<UserLevel>('beginner');
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  // K-226 (02.09.2026): /help's "ПОСТАВИТИ ЗАПИТАННЯ ШІ" links here with
  // ?q=<контекст> -- prefill only (never auto-send), so the user reviews
  // and completes the question before it becomes a real, billed LLM call.
  const [input, setInput] = useState(() => searchParams.get('q') ?? '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const [hasByokKey, setHasByokKey] = useState<boolean | null>(null);

  // "Кабінет як дашборд активності": past chats, most recent first. Loaded
  // once up front and refreshed after anything that changes the list
  // (a chat's first real message giving it a title, complete, delete).
  const [pastSessions, setPastSessions] = useState<PastSession[]>([]);
  const [loadingPastSessions, setLoadingPastSessions] = useState(true);

  const fetchPastSessions = useCallback(async () => {
    setLoadingPastSessions(true);
    try {
      const res = await apiClient.get('/lab/sessions');
      setPastSessions(res.data.sessions ?? []);
    } catch {
      // Non-fatal -- an empty list just means "no chat history yet"
    } finally {
      setLoadingPastSessions(false);
    }
  }, []);

  useEffect(() => { fetchPastSessions(); }, [fetchPastSessions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    apiClient.get('/lab/credentials')
      .then(r => setHasByokKey((r.data.credentials ?? []).length > 0))
      .catch(() => setHasByokKey(null));
  }, []);

  useEffect(() => {
    onSessionActiveChange?.(session !== null);
    return () => onSessionActiveChange?.(false);
  }, [session, onSessionActiveChange]);

  // Focus + cursor-to-end once, only when the field actually arrived
  // pre-filled from ?q= (K-226) -- never steal focus on a plain page visit.
  useEffect(() => {
    if (!searchParams.get('q') || !inputRef.current) return;
    const el = inputRef.current;
    autoResize(el);
    el.focus();
    el.setSelectionRange(el.value.length, el.value.length);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- run once on mount only
  }, []);

  // Auto-resize the textarea to fit its content (up to a cap) instead of a
  // fixed 2-row box that forces scrolling inside itself on longer questions.
  function autoResize(el: HTMLTextAreaElement | null) {
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }

  // "End Session" used to mean DELETE — the conversation was gone for good
  // the moment you were done with it. Now that's two separate, explicit
  // actions: completing a chat keeps it in the account's history (this
  // function); deleteSession() below is the one that actually removes it.
  async function completeSession() {
    if (!session) return;
    try { await apiClient.put(`/lab/session/${session.session_id}/complete`); } catch { /* best-effort */ }
    setSession(null);
    setMessages([]);
    setInput('');
    fetchPastSessions();
  }

  // PUT /lab/session/{id}/mode -- existed, tested, zero UI: switching an
  // ACTIVE session's mode (e.g. manual -> semi_auto) without losing chat
  // history. Before this, the only way to change mode was completeSession()
  // + start a brand-new session, discarding the whole conversation.
  const [modeSwitching, setModeSwitching] = useState(false);
  const [modeSwitchError, setModeSwitchError] = useState<string | null>(null);

  async function switchMode(newMode: AgentMode) {
    if (!session || session.mode === newMode) return;
    setModeSwitching(true); setModeSwitchError(null);
    try {
      await apiClient.put(`/lab/session/${session.session_id}/mode`, { mode: newMode });
      setSession({ ...session, mode: newMode });
      setSessionMode(newMode);
    } catch (err: unknown) {
      setModeSwitchError(extractApiError(err, 'Не вдалося змінити режим'));
    } finally {
      setModeSwitching(false);
    }
  }

  async function deleteSession(e: React.MouseEvent, sessionId: string) {
    e.stopPropagation();
    try {
      await apiClient.delete(`/lab/session/${sessionId}`);
      setPastSessions(prev => prev.filter(s => s.session_id !== sessionId));
    } catch {
      setError('Не вдалося видалити чат');
    }
  }

  // Reopen a past chat (active or already completed) and continue it --
  // GET /lab/session/{id} now falls back to the durable Postgres record
  // even if it's aged out of memory/Redis (server restart, 24h+ old).
  async function resumeSession(s: PastSession) {
    setError('');
    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    try {
      const res = await apiClient.get(`/lab/session/${s.session_id}`);
      const data = res.data;
      setSession({
        session_id: data.session_id,
        mode: data.mode,
        user_level: data.user_level,
        status: 'ready',
      });
      setSessionMode(data.mode as AgentMode);
      setUserLevel(data.user_level as UserLevel);
      // session.history only ever stores {role, content} -- no per-message
      // timestamp (it doubles as the literal conversation sent to the LLM,
      // and providers reject unexpected fields in a message object) -- so
      // resumed messages share the session's own last-activity time rather
      // than a fabricated, individually-wrong "щойно" for every line.
      const resumedAt = new Date(s.updated_at).getTime();
      const restored: ChatMessage[] = (data.history ?? []).map((m: { role: 'user' | 'assistant'; content: string }) => ({
        role: m.role,
        content: m.content,
        timestamp: resumedAt,
      }));
      setMessages(restored);
    } catch (e: unknown) {
      setError(extractApiError(e, 'Не вдалося відкрити чат'));
    }
  }

  async function sendMessage() {
    if (!input.trim() || loading) return;
    const text = input.trim();
    setInput('');
    if (inputRef.current) inputRef.current.style.height = 'auto';
    setLoading(true);
    setError('');

    let activeSession = session;
    if (!activeSession) {
      // First message of a brand new chat: no more separate "Start
      // Session" step. POST /session/start has no LLM call in it (just
      // creates the session + optionally a static greeting), so it
      // resolves near-instantly -- the greeting appears right away while
      // the slow part (the real question, below) is still in flight.
      try {
        const startRes = await apiClient.post('/lab/session/start', {
          mode: sessionMode,
          user_level: userLevel,
        });
        activeSession = startRes.data;
        setSession(activeSession);
        if (activeSession!.greeting) {
          setMessages([{ role: 'assistant', content: activeSession!.greeting, timestamp: Date.now() }]);
        }
      } catch (e: unknown) {
        setError(extractApiError(e, 'Failed to start session'));
        setLoading(false);
        setInput(text);
        return;
      }
    }

    setMessages(prev => [...prev, { role: 'user', content: text, timestamp: Date.now() }]);
    try {
      // BYOK LLM turns can run up to _MAX_LLM_TOOL_ITERATIONS+1 sequential
      // model calls server-side (api/utils/lab_agent.py::_llm_respond) --
      // live-verified this can exceed apiClient's global 10s default on a
      // multi-tool research question, especially against a reasoning model.
      // The rule-based fallback path (no BYOK key) stays fast regardless.
      const res = await apiClient.post(`/lab/session/${activeSession!.session_id}/ask`, { message: text }, { timeout: 90000 });
      const data = res.data;
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: data.response ?? data.message ?? '(no response)',
        error_detected: data.error_detected === true,
        turn: data.turn,
        timestamp: Date.now(),
        tools_called: Array.isArray(data.tools_called) ? data.tools_called : undefined,
      }]);
      if (data.turn === 1) fetchPastSessions();  // this chat just earned its title
    } catch (e: unknown) {
      const detail = extractApiError(e, 'Request failed');
      setError(detail);
      setMessages(prev => [...prev, { role: 'assistant', content: `Error: ${detail}`, timestamp: Date.now() }]);
    } finally {
      setLoading(false);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends (matches the convention users already know from every
    // other chat UI); Shift+Enter inserts a newline for multi-line questions.
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  }

  function applyTemplate(t: typeof CHAT_TEMPLATES[0]) {
    setSessionMode(t.mode);
    setInput(t.message);
    inputRef.current?.focus();
  }

  const modeLabel: Record<AgentMode, string> = {
    manual: 'Manual — Expert mode',
    semi_auto: 'Semi-Auto — Active partner',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {!session ? (
        <>
          {!loadingPastSessions && pastSessions.length > 0 && (
            <div style={panelStyle}>
              <p style={labelStyle}>Ваші чати</p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {pastSessions.map(s => (
                  <div key={s.session_id} onClick={() => resumeSession(s)} style={{
                    display: 'flex', alignItems: 'center', gap: '0.75rem',
                    background: 'var(--bg-void)', border: '1px solid var(--border)',
                    borderRadius: '0.5rem', padding: '0.625rem 0.75rem', cursor: 'pointer',
                  }}>
                    <MessageSquare size={14} style={{ color: ACCENT, flexShrink: 0 }} />
                    <span style={{
                      flex: 1, minWidth: 0, fontSize: '0.75rem', color: 'var(--text-primary)',
                      whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis',
                    }}>
                      {s.title ?? 'Без назви'}
                    </span>
                    <span style={{
                      fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.1rem 0.4rem', borderRadius: '4px',
                      flexShrink: 0,
                      ...(s.status === 'completed'
                        ? { border: '1px solid var(--border)', color: 'var(--text-dim)' }
                        : { border: '1px solid rgba(28,138,75,0.4)', color: 'var(--mint)' }),
                    }}>
                      {s.status === 'completed' ? 'завершено' : 'активний'}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', flexShrink: 0 }}>
                      {s.total_turns} · {formatRelativeTime(new Date(s.updated_at).getTime())}
                    </span>
                    <button onClick={e => deleteSession(e, s.session_id)} title="Видалити" style={{
                      flexShrink: 0, background: 'none', border: 'none', cursor: 'pointer',
                      color: 'var(--text-dim)', padding: '0.15rem', display: 'flex',
                    }}>
                      <Trash2 size={12} />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div style={panelStyle}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
              {/* Mode */}
              <div>
                <label style={labelStyle}>Agent Mode</label>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  {(['manual', 'semi_auto'] as AgentMode[]).map(m => (
                    <button key={m} onClick={() => setSessionMode(m)} style={{
                      flex: 1, padding: '0.5rem 0.75rem', borderRadius: '0.5rem',
                      fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 500, cursor: 'pointer',
                      ...(sessionMode === m ? modeBadgeStyle[m] : { background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)' }),
                    }}>
                      {m === 'manual' ? 'Manual' : 'Semi-Auto'}
                    </button>
                  ))}
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.375rem' }}>
                  {modeLabel[sessionMode]}
                </p>
              </div>

              {/* User level */}
              <div>
                <label style={labelStyle}>User Level</label>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                  {(['professional', 'beginner'] as UserLevel[]).map(l => (
                    <button key={l} onClick={() => setUserLevel(l)} style={{
                      flex: 1, padding: '0.5rem 0.75rem', borderRadius: '0.5rem',
                      fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 500, cursor: 'pointer',
                      ...(userLevel === l
                        ? { background: 'rgba(28,138,75,0.15)', color: 'var(--mint)', border: '1px solid rgba(28,138,75,0.4)' }
                        : { background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)' }),
                    }}>
                      {l.charAt(0).toUpperCase() + l.slice(1)}
                    </button>
                  ))}
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.375rem' }}>
                  {userLevel === 'professional' ? 'JSON-first, no greeting, technical' : 'Plain language, guided explanations'}
                </p>
              </div>
            </div>

            {hasByokKey !== null && (
              <div style={{
                display: 'flex', alignItems: 'center', gap: '0.5rem',
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
                color: hasByokKey ? 'var(--mint)' : 'var(--text-dim)',
              }}>
                <Key size={12} />
                {hasByokKey
                  ? 'Працює на вашому власному API-ключі'
                  : 'Безкоштовний режим (без LLM) — додайте свій ключ у вкладці "API Key"'}
              </div>
            )}

            {/* Quick templates */}
            <div>
              <p style={{ ...labelStyle, marginBottom: '0.5rem' }}>Quick Start</p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                {CHAT_TEMPLATES.map(t => (
                  <button key={t.label} onClick={() => applyTemplate(t)} style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
                    padding: '0.35rem 0.75rem', borderRadius: '999px',
                    border: '1px solid var(--border)', background: 'none',
                    color: 'var(--text-dim)', cursor: 'pointer',
                  }}>
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
              Напишіть своє перше питання нижче — чат почнеться одразу.
            </p>

            {error && (
              <div style={{
                display: 'flex', alignItems: 'center', gap: '0.5rem',
                color: 'var(--red)', fontSize: '0.8rem',
                background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
                borderRadius: '0.5rem', padding: '0.75rem',
              }}>
                <AlertCircle size={16} style={{ flexShrink: 0 }} />{error}
              </div>
            )}
          </div>
        </>
      ) : (
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          background: 'var(--bg-panel)', border: '1px solid var(--border)',
          borderRadius: '0.5rem', padding: '0.625rem 1rem',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{ width: '0.5rem', height: '0.5rem', borderRadius: '50%', background: 'var(--mint)', animation: 'pulse 2s ease-in-out infinite' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 500, color: 'var(--text-primary)' }}>Session active</span>
            <span style={{
              fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
              padding: '0.1rem 0.5rem', borderRadius: '4px',
              ...(modeBadgeStyle[session.mode as AgentMode] ?? { border: '1px solid var(--border)', color: 'var(--text-dim)' }),
            }}>
              {session.mode}
            </span>
            {(['manual', 'semi_auto'] as AgentMode[]).filter(m => m !== session.mode).map(m => (
              <button
                key={m}
                onClick={() => switchMode(m)}
                disabled={modeSwitching}
                title="Змінити режим без втрати історії розмови"
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.25rem',
                  fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)',
                  border: '1px dashed var(--border)', background: 'none',
                  padding: '0.1rem 0.5rem', borderRadius: '4px',
                  cursor: modeSwitching ? 'not-allowed' : 'pointer', opacity: modeSwitching ? 0.5 : 1,
                }}
              >
                {modeSwitching ? <Loader2 size={10} /> : <RefreshCw size={10} />} → {m}
              </button>
            ))}
            {modeSwitchError && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{modeSwitchError}</span>}
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', padding: '0.1rem 0.5rem', borderRadius: '4px', border: '1px solid var(--border)', color: 'var(--text-dim)' }}>
              {session.user_level}
            </span>
            {/* Was only shown pre-session -- during the actual chat there was
                no way to tell if a reply came from real LLM reasoning or the
                rule-based fallback (BYOK provider errors degrade silently). */}
            {hasByokKey !== null && (
              <span style={{
                display: 'flex', alignItems: 'center', gap: '0.3rem',
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
                padding: '0.1rem 0.5rem', borderRadius: '4px',
                color: hasByokKey ? 'var(--mint)' : 'var(--text-dim)',
                border: `1px solid ${hasByokKey ? 'rgba(28,138,75,0.4)' : 'var(--border)'}`,
              }} title={hasByokKey ? 'Відповіді генерує ваш LLM-провайдер' : 'Rule-based режим — без LLM'}>
                <Key size={10} />{hasByokKey ? 'LLM' : 'Rule-based'}
              </span>
            )}
          </div>
          <button onClick={completeSession} title="Чат лишиться у вашому кабінеті — не видаляється" style={{
            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)',
            border: '1px solid var(--border)', background: 'none',
            padding: '0.25rem 0.75rem', borderRadius: '4px', cursor: 'pointer',
          }}>
            Завершити
          </button>
        </div>
      )}

      {/* Chat window — only takes up space once there's something to show;
          the input below is always available, even before any messages. */}
      {messages.length > 0 && (
          <div style={{
            background: 'var(--bg-void)', border: '1px solid var(--border)',
            borderRadius: '0.75rem', padding: '1rem',
            display: 'flex', flexDirection: 'column', gap: '0.75rem',
            maxHeight: '640px', overflowY: 'auto',
          }}>
            {messages.map((msg, i) => (
              <div key={i} style={{ display: 'flex', gap: '0.75rem', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start' }}>
                {msg.role === 'assistant' && (
                  <div style={{
                    width: '1.75rem', height: '1.75rem', borderRadius: '50%',
                    background: 'rgba(28,138,75,0.2)', border: '1px solid rgba(28,138,75,0.4)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0, marginTop: '0.125rem',
                  }}>
                    <Bot size={14} style={{ color: 'var(--mint)' }} />
                  </div>
                )}
                <div style={{
                  maxWidth: '80%', borderRadius: '0.75rem', padding: '0.625rem 1rem',
                  fontSize: '0.8rem', lineHeight: 1.6,
                  ...(msg.role === 'user'
                    ? { background: 'rgba(28,138,75,0.15)', border: '1px solid rgba(28,138,75,0.3)', color: 'var(--text-primary)' }
                    : { background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)' }),
                }}>
                  {msg.error_detected && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', color: 'var(--amber)', fontSize: '0.65rem', marginBottom: '0.375rem', fontWeight: 500 }}>
                      <AlertCircle size={12} />
                      Input issue detected — see correction below
                    </div>
                  )}
                  {msg.role === 'assistant'
                    ? <MarkdownMessage content={msg.content} />
                    : <p style={{ whiteSpace: 'pre-wrap', margin: 0 }}>{msg.content}</p>}
                  {msg.tools_called && msg.tools_called.length > 0 && (
                    <details style={{ marginTop: '0.5rem' }}>
                      <summary style={{
                        display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer',
                        fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', fontWeight: 600,
                      }}>
                        <Wrench size={11} />Дії агента ({msg.tools_called.length})
                      </summary>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.4rem' }}>
                        {msg.tools_called.map((tc, ti) => (
                          <div key={ti} style={{
                            background: 'var(--bg-void)', border: '1px solid rgba(59,130,246,0.25)',
                            borderRadius: '0.4rem', padding: '0.5rem 0.6rem',
                          }}>
                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--cyan)', fontWeight: 700, margin: 0 }}>
                              {tc.tool}
                            </p>
                            {tc.input && (
                              <pre style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', margin: '0.25rem 0 0 0', whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                                {JSON.stringify(tc.input)}
                              </pre>
                            )}
                            {tc.result_preview !== undefined && (
                              <pre style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-primary)', margin: '0.25rem 0 0 0', whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                                {JSON.stringify(tc.result_preview, null, 0)}
                              </pre>
                            )}
                          </div>
                        ))}
                      </div>
                    </details>
                  )}
                  <div style={{
                    display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.375rem',
                    fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)',
                  }}>
                    <span>{formatRelativeTime(msg.timestamp)}</span>
                    {msg.turn !== undefined && <span>· turn {msg.turn}</span>}
                    {msg.role === 'assistant' && <CopyButton text={msg.content} />}
                  </div>
                </div>
                {msg.role === 'user' && (
                  <div style={{
                    width: '1.75rem', height: '1.75rem', borderRadius: '50%',
                    background: 'rgba(59,130,246,0.2)', border: '1px solid rgba(59,130,246,0.4)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    flexShrink: 0, marginTop: '0.125rem',
                  }}>
                    <User size={14} style={{ color: 'var(--cyan)' }} />
                  </div>
                )}
              </div>
            ))}
            {loading && (
              <div style={{ display: 'flex', gap: '0.75rem' }}>
                <div style={{
                  width: '1.75rem', height: '1.75rem', borderRadius: '50%',
                  background: 'rgba(28,138,75,0.2)', border: '1px solid rgba(28,138,75,0.4)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0,
                }}>
                  <Bot size={14} style={{ color: 'var(--mint)' }} />
                </div>
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem', padding: '0.75rem 1rem' }}>
                  <Loader2 size={16} style={{ color: 'var(--mint)', animation: 'spin 0.8s linear infinite' }} />
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
      )}

      {/* Always available -- typing here is what starts a brand new chat
          (no separate "Start Session" step) as well as how you continue
          an active or just-resumed one. */}
      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-end' }}>
        <textarea
          ref={inputRef}
          value={input}
          onChange={e => { setInput(e.target.value); autoResize(e.target); }}
          onKeyDown={handleKeyDown}
          placeholder={session
            ? "Запитайте Lab Assistant… (Enter — надіслати, Shift+Enter — новий рядок)"
            : "Напишіть своє питання, щоб почати новий чат… (Enter — надіслати)"}
          rows={2}
          style={{
            flex: 1, background: 'var(--bg-panel)', border: '1px solid var(--border)',
            color: 'var(--text-primary)', fontSize: '0.8rem',
            borderRadius: '0.75rem', padding: '0.75rem 1rem',
            resize: 'none', outline: 'none', fontFamily: 'inherit',
            maxHeight: '160px', overflowY: 'auto',
          }}
        />
        <button onClick={sendMessage} disabled={loading || !input.trim()} style={{
          display: 'flex', alignItems: 'center', gap: '0.375rem',
          padding: '0.75rem 1rem',
          background: loading || !input.trim() ? 'var(--bg-elevated)' : ACCENT,
          color: loading || !input.trim() ? 'var(--text-dim)' : '#fff',
          border: 'none', borderRadius: '0.75rem',
          fontSize: '0.8rem', fontWeight: 500,
          cursor: loading || !input.trim() ? 'not-allowed' : 'pointer',
        }}>
          {loading ? <Loader2 size={16} style={{ animation: 'spin 0.8s linear infinite' }} /> : <Send size={16} />}
        </button>
      </div>
    </div>
  );
}

// ─── Auto Pipeline Tab ─────────────────────────────────────────────────────────

function AutoTab() {
  const [goal, setGoal] = useState('');
  const [userLevel, setUserLevel] = useState<UserLevel>('beginner');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AutoResult | null>(null);
  const [error, setError] = useState('');

  async function runPipeline() {
    if (!goal.trim() || loading) return;
    setLoading(true); setResult(null); setError('');
    try {
      const res = await apiClient.post('/lab/auto/run', { goal: goal.trim(), user_level: userLevel });
      setResult(res.data);
    } catch (e: unknown) {
      const detail = extractApiError(e, 'Pipeline failed');
      setError(detail);
    } finally {
      setLoading(false);
    }
  }

  const statusBg = (s: string): React.CSSProperties =>
    s === 'completed' ? { background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.4)' }
    : s === 'error'   ? { background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.4)' }
                      : { background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.4)' };

  const statusColor = (s: string) =>
    s === 'completed' ? 'var(--mint)' : s === 'error' ? 'var(--red)' : 'var(--amber)';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={panelStyle}>
        <div>
          <label style={labelStyle}>Research Goal (natural language)</label>
          <textarea
            value={goal}
            onChange={e => setGoal(e.target.value)}
            placeholder="Describe your research goal in plain language…"
            rows={3}
            style={{
              width: '100%', background: 'var(--bg-void)', border: '1px solid var(--border)',
              color: 'var(--text-primary)', fontSize: '0.8rem',
              borderRadius: '0.5rem', padding: '0.75rem 1rem',
              resize: 'none', outline: 'none', fontFamily: 'inherit', boxSizing: 'border-box',
            }}
          />
        </div>

        <div>
          <p style={{ ...labelStyle, marginBottom: '0.5rem' }}>Examples</p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
            {AUTO_TEMPLATES.map((t, i) => (
              <button key={i} onClick={() => setGoal(t)} style={{
                textAlign: 'left', fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
                padding: '0.5rem 0.75rem', borderRadius: '0.5rem',
                border: '1px solid var(--border)', background: 'none',
                color: 'var(--text-dim)', cursor: 'pointer',
              }}>
                {t}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label style={labelStyle}>Report Language</label>
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            {(['professional', 'beginner'] as UserLevel[]).map(l => (
              <button key={l} onClick={() => setUserLevel(l)} style={{
                padding: '0.375rem 1rem', borderRadius: '0.5rem',
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 500, cursor: 'pointer',
                ...(userLevel === l
                  ? { background: 'rgba(28,138,75,0.15)', color: 'var(--mint)', border: '1px solid rgba(28,138,75,0.4)' }
                  : { background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)' }),
              }}>
                {l === 'professional' ? 'Professional (JSON + Markdown)' : 'Beginner (Plain language)'}
              </button>
            ))}
          </div>
        </div>

        <button onClick={runPipeline} disabled={loading || !goal.trim()} style={{
          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem',
          padding: '0.75rem 1.5rem',
          background: loading || !goal.trim() ? 'rgba(28,138,75,0.2)' : ACCENT,
          color: loading || !goal.trim() ? 'var(--mint)' : '#fff',
          border: 'none', borderRadius: '0.5rem',
          fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600,
          cursor: loading || !goal.trim() ? 'not-allowed' : 'pointer',
        }}>
          {loading
            ? <><Loader2 size={16} style={{ animation: 'spin 0.8s linear infinite' }} />Running pipeline…</>
            : <><Sparkles size={16} />Run Auto Pipeline</>}
        </button>

        {error && (
          <div style={{
            display: 'flex', alignItems: 'center', gap: '0.5rem',
            color: 'var(--red)', fontSize: '0.8rem',
            background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
            borderRadius: '0.5rem', padding: '0.75rem',
          }}>
            <AlertCircle size={16} style={{ flexShrink: 0 }} />{error}
          </div>
        )}
      </div>

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={{
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            borderRadius: '0.5rem', padding: '0.75rem 1rem',
            ...statusBg(result.status),
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              {result.status === 'completed' ? <ShieldCheck size={16} style={{ color: statusColor(result.status) }} />
               : result.status === 'error'   ? <AlertCircle size={16} style={{ color: statusColor(result.status) }} />
                                              : <Loader2 size={16} style={{ color: statusColor(result.status) }} />}
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', textTransform: 'capitalize' }}>
                {result.status}
              </span>
            </div>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
              {result.steps_completed} steps completed
            </span>
          </div>

          {result.certificate_id && (
            <div style={{
              display: 'flex', alignItems: 'center', gap: '0.75rem',
              background: 'rgba(16,185,129,0.1)', border: '1px solid rgba(16,185,129,0.4)',
              borderRadius: '0.5rem', padding: '0.75rem 1rem',
            }}>
              <Award size={20} style={{ color: 'var(--mint)', flexShrink: 0 }} />
              <div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', fontWeight: 600 }}>EU AI Act 2026 Certificate</p>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', marginTop: '0.125rem' }}>{result.certificate_id}</p>
              </div>
            </div>
          )}

          {result.report && (
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem', overflow: 'hidden' }}>
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                padding: '0.625rem 1rem', borderBottom: '1px solid var(--border)', background: 'var(--bg-elevated)',
              }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                  Research Report
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                  Goal: {result.goal?.slice(0, 60)}
                </span>
              </div>
              <div style={{ padding: '1rem', maxHeight: '500px', overflowY: 'auto' }}>
                <pre style={{ fontSize: '0.8rem', color: 'var(--text-primary)', whiteSpace: 'pre-wrap', fontFamily: 'inherit', lineHeight: 1.6, margin: 0 }}>
                  {result.report}
                </pre>
              </div>
            </div>
          )}

          <button onClick={() => { setResult(null); setGoal(''); }} style={{
            alignSelf: 'flex-start', display: 'flex', alignItems: 'center', gap: '0.375rem',
            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)',
            background: 'none', border: 'none', cursor: 'pointer',
          }}>
            <RefreshCw size={14} />New pipeline
          </button>
        </div>
      )}
    </div>
  );
}

// ─── Capabilities Tab ─────────────────────────────────────────────────────────

function CapabilitiesTab() {
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    apiClient.get('/lab/capabilities')
      .then(r => setCaps(r.data))
      .catch(() => setError('Could not load capabilities'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return (
    <div style={{ display: 'flex', justifyContent: 'center', padding: '2.5rem 0' }}>
      <Loader2 size={24} style={{ color: 'var(--mint)', animation: 'spin 0.8s linear infinite' }} />
    </div>
  );
  if (error) return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--red)', fontSize: '0.8rem', padding: '1rem' }}>
      <AlertCircle size={16} />{error}
    </div>
  );
  if (!caps) return null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
        {[
          { label: 'Module', value: caps.module },
          { label: 'Version', value: caps.version },
          { label: 'LLM Backend', value: caps.llm_backend },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.5rem', padding: '0.75rem 1rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.25rem' }}>{s.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)' }}>{s.value}</p>
          </div>
        ))}
      </div>

      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem', padding: '1rem' }}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <MessageSquare size={14} style={{ color: ACCENT }} />Agent Modes
        </p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
          {Object.entries(caps.modes).map(([mode, info]) => (
            <div key={mode} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem', background: 'var(--bg-void)', borderRadius: '0.5rem', padding: '0.625rem 0.75rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT, minWidth: '80px' }}>{mode}</span>
              <div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{info.description}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', opacity: 0.7, marginTop: '0.15rem' }}>{info.use_case}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderRadius: '0.75rem', padding: '1rem' }}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-primary)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Wrench size={14} style={{ color: ACCENT }} />Available Tools ({caps.tools.length})
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.5rem' }}>
          {caps.tools.map(t => (
            <div key={t.name} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', borderRadius: '0.5rem', padding: '0.625rem 0.75rem' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT }}>{t.name}</p>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.125rem' }}>{t.description}</p>
            </div>
          ))}
        </div>
      </div>

      <div style={{ background: 'rgba(28,138,75,0.06)', border: '1px solid rgba(28,138,75,0.25)', borderRadius: '0.75rem', padding: '1rem' }}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: ACCENT, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Zap size={14} />Full Pipeline (Auto Mode)
        </p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
          {[
            '1. Natural language goal → molecule/task detection',
            '2. PubChem lookup (115M compounds) → SMILES + MW + formula',
            '3. AlphaFold lookup (200M proteins) → pLDDT confidence score',
            '4. AQOE cos²(2εθ) O(1) engine → ground_state_energy + ADMET',
            '5. EU AI Act Article 9 certification → SHA-256 certificate',
            '6. Markdown report (professional: JSON; beginner: plain language)',
          ].map(step => (
            <div key={step} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
              <span style={{ color: ACCENT, fontWeight: 700 }}>→</span>
              <span>{step}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ─── API Key (BYOK) Tab ────────────────────────────────────────────────────────
//
// Bring-your-own-key: the client's LLM API key (Claude/GPT/Gemini/Qwen/Kimi)
// is stored encrypted (AES-256-GCM, api/utils/credential_vault.py) and used
// only server-side, just-in-time, for this client's own Lab Assistant turns.
// The plaintext key is never returned by any endpoint after creation — this
// UI only ever shows the last 4 characters of an already-saved key.

function SettingsTab() {
  const [credentials, setCredentials] = useState<CredentialInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [provider, setProvider] = useState('anthropic');
  const [apiKey, setApiKey] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [savedNotice, setSavedNotice] = useState('');

  async function loadCredentials() {
    setLoading(true);
    try {
      const res = await apiClient.get('/lab/credentials');
      setCredentials(res.data.credentials ?? []);
    } catch {
      // Non-fatal — an empty list just means "no BYOK key configured yet"
      setCredentials([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadCredentials(); }, []);

  async function saveKey() {
    if (!apiKey.trim()) return;
    setSaving(true);
    setError('');
    setSavedNotice('');
    try {
      const res = await apiClient.post('/lab/credentials', { provider, api_key: apiKey.trim() });
      setApiKey('');
      setSavedNotice(`Збережено: ${PROVIDER_LABELS[provider] ?? provider} (...${res.data.key_last4})`);
      await loadCredentials();
    } catch (e: unknown) {
      const detail = extractApiError(e, 'Не вдалося зберегти ключ');
      setError(detail);
    } finally {
      setSaving(false);
    }
  }

  async function deleteKey(p: string) {
    try {
      await apiClient.delete(`/lab/credentials/${p}`);
      await loadCredentials();
    } catch {
      setError(`Не вдалося видалити ключ для ${p}`);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{
        background: 'rgba(28,138,75,0.06)', border: '1px solid rgba(28,138,75,0.25)',
        borderRadius: '0.75rem', padding: '1rem',
        display: 'flex', gap: '0.75rem', alignItems: 'flex-start',
      }}>
        <ShieldCheck size={18} style={{ color: ACCENT, flexShrink: 0, marginTop: '0.1rem' }} />
        <div>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.25rem' }}>
            Bring Your Own Key (BYOK)
          </p>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
            Ваш ключ шифрується (AES-256-GCM) і використовується лише для ваших власних запитів до Lab Assistant.
            Ми ніколи не показуємо повний ключ після збереження — лише останні 4 символи. Без ключа асистент
            працює у безкоштовному rule-based режимі (без LLM-міркувань).
          </p>
        </div>
      </div>

      <div style={panelStyle}>
        <p style={labelStyle}>Додати / оновити ключ</p>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '0.75rem' }}>
          <select value={provider} onChange={e => setProvider(e.target.value)} style={{
            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', padding: '0.5rem 0.75rem',
            borderRadius: '0.5rem', border: '1px solid var(--border)',
            background: 'var(--bg-void)', color: 'var(--text-primary)',
          }}>
            {Object.entries(PROVIDER_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
          <div style={{ position: 'relative' }}>
            <input
              type={showKey ? 'text' : 'password'}
              value={apiKey}
              onChange={e => setApiKey(e.target.value)}
              placeholder="Ваш API-ключ провайдера"
              style={{
                width: '100%', fontFamily: 'var(--font-mono)', fontSize: '0.75rem',
                padding: '0.5rem 2.25rem 0.5rem 0.75rem', borderRadius: '0.5rem',
                border: '1px solid var(--border)', background: 'var(--bg-void)', color: 'var(--text-primary)',
              }}
            />
            <button onClick={() => setShowKey(v => !v)} style={{
              position: 'absolute', right: '0.5rem', top: '50%', transform: 'translateY(-50%)',
              background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', padding: 0,
            }} aria-label={showKey ? 'Приховати ключ' : 'Показати ключ'}>
              {showKey ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
        </div>

        <button onClick={saveKey} disabled={saving || !apiKey.trim()} style={{
          display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem',
          padding: '0.6rem 1.25rem', alignSelf: 'flex-start',
          background: saving || !apiKey.trim() ? 'rgba(28,138,75,0.2)' : ACCENT,
          color: saving || !apiKey.trim() ? 'var(--mint)' : '#fff',
          border: 'none', borderRadius: '0.5rem',
          fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 600,
          cursor: saving || !apiKey.trim() ? 'not-allowed' : 'pointer',
        }}>
          {saving
            ? <><Loader2 size={14} style={{ animation: 'spin 0.8s linear infinite' }} />Зберігаю…</>
            : <><Key size={14} />Зберегти ключ</>}
        </button>

        {savedNotice && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--mint)', fontSize: '0.7rem' }}>
            <Check size={14} />{savedNotice}
          </div>
        )}
        {error && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--red)', fontSize: '0.7rem' }}>
            <AlertCircle size={14} />{error}
          </div>
        )}
      </div>

      <div style={panelStyle}>
        <p style={labelStyle}>Налаштовані ключі</p>
        {loading ? (
          <div style={{ display: 'flex', justifyContent: 'center', padding: '1.5rem 0' }}>
            <Loader2 size={20} style={{ color: 'var(--mint)', animation: 'spin 0.8s linear infinite' }} />
          </div>
        ) : credentials.length === 0 ? (
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-dim)' }}>
            Жодного ключа ще не налаштовано — асистент працює у безкоштовному режимі.
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            {credentials.map(c => (
              <div key={c.provider} style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                background: 'var(--bg-void)', border: '1px solid var(--border)',
                borderRadius: '0.5rem', padding: '0.625rem 0.75rem',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                  <Key size={14} style={{ color: ACCENT }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-primary)' }}>
                    {PROVIDER_LABELS[c.provider] ?? c.provider}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                    ...{c.key_last4}
                  </span>
                </div>
                <button onClick={() => deleteKey(c.provider)} style={{
                  display: 'flex', alignItems: 'center', gap: '0.375rem',
                  background: 'none', border: '1px solid rgba(239,68,68,0.4)', color: 'var(--red)',
                  borderRadius: '0.375rem', padding: '0.3rem 0.6rem', cursor: 'pointer',
                  fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
                }}>
                  <Trash2 size={12} />Видалити
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Live stats (was hardcoded — "Engine Speed 363M ops/sec" never changed
// regardless of real engine performance) ───────────────────────────────────────
//
// Uses GET /benchmark/quick — a fresh, live 100-iteration measurement taken
// on page load — rather than GET /benchmark/history's last saved row. The
// history endpoint's only stored row was a week-old, anomalously low
// reading (~20M ops/sec) because the container it ran in was silently
// missing the compiled Rust extension and had fallen back to the ~1000x
// slower Python engine (api/routes/_engine_shared.py's last-resort path,
// see Dockerfile's new rust-builder stage) — showing that stale number
// would have been "accurate to a broken deployment," not to the platform's
// real capability (~1.3B ops/sec, matching docs/ARCHITECTURE.md's own
// benchmark and core/native_extension's compiled speed).

interface QuickBenchTier {
  status: string;
  engine?: string;
  ops_per_sec?: number;
  peak_ops_per_sec?: number;
}

function fmtOps(n: number): string {
  if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(n >= 10_000_000_000 ? 0 : 1)}B`;
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(n >= 10_000_000 ? 0 : 1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
  return String(Math.round(n));
}

function useLiveStats() {
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [engineOps, setEngineOps] = useState(0);
  const [benchLoading, setBenchLoading] = useState(true);

  useEffect(() => {
    apiClient.get('/lab/capabilities').then(r => setCaps(r.data)).catch(() => {});
    apiClient.get('/benchmark/quick')
      .then(r => {
        const rust: QuickBenchTier = r.data?.rust_native ?? {};
        const wasm: QuickBenchTier = r.data?.wasm_log_scalar ?? {};
        setEngineOps(Math.max(rust.peak_ops_per_sec ?? 0, wasm.peak_ops_per_sec ?? 0));
      })
      .catch(() => {})
      .finally(() => setBenchLoading(false));
  }, []);

  const modeCount = caps ? Object.keys(caps.modes).length : null;

  return { caps, benchLoading, engineOps, modeCount };
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function LabPage() {
  const { benchLoading, engineOps, modeCount } = useLiveStats();
  // The comparison block below is useful context before you start chatting,
  // but pure overhead once you're mid-conversation — it used to stay fixed
  // at full height regardless, pushing the chat further down the page and
  // forcing more scrolling on every reply. Auto-collapse it while a chat
  // session is active; it comes back the moment you end the session.
  const [chatActive, setChatActive] = useState(false);
  const onSessionActiveChange = useCallback((active: boolean) => setChatActive(active), []);

  return (
    <ModuleLayout
      title="Lab Assistant"
      subtitle="AI-powered research assistant — 3 modes: Manual · Semi-Auto · Auto pipeline · NLP → PubChem → AlphaFold → AQOE → EU AI Act"
      accentColor="mint"
      icon={<FlaskConical size={20} />}
      badge="LAB BRIDGE"
      stats={[
        { label: 'PubChem DB', value: '115M', delta: 'compounds' },
        { label: 'AlphaFold DB', value: '200M', delta: 'proteins' },
        {
          label: 'Engine Speed',
          value: benchLoading ? '…' : (engineOps > 0 ? fmtOps(engineOps) : '—'),
          delta: engineOps > 0 ? 'ops/sec (last measured)' : 'not yet benchmarked',
        },
        { label: 'Agent Modes', value: modeCount != null ? String(modeCount) : '…', delta: 'manual · semi · auto' },
      ]}
      tabs={[
        { id: 'chat', label: 'Chat Session', icon: <MessageSquare size={14} />, content: <ChatTab onSessionActiveChange={onSessionActiveChange} /> },
        { id: 'auto', label: 'Auto Pipeline', icon: <Sparkles size={14} />, content: <AutoTab /> },
        { id: 'capabilities', label: 'Capabilities', icon: <Wrench size={14} />, content: <CapabilitiesTab /> },
        { id: 'settings', label: 'API Key', icon: <Key size={14} />, content: <SettingsTab /> },
      ]}
    >
      {!chatActive && (
        <div style={{ marginTop: '0.5rem', borderRadius: '0.75rem', border: '1px solid var(--border)', background: 'var(--bg-panel)', padding: '1rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 600, color: 'var(--text-dim)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>
            Why LabAssistant vs Schrödinger / ChemDraw / MatLab
          </p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
            {[
              { vs: 'Schrödinger Suite', them: '$50K/yr + GPU cluster', us: 'O(1) AQOE, 1M compounds 42ms' },
              { vs: 'MatLab Bioinformatics', them: 'No NL interface', us: 'Natural language → full pipeline' },
              { vs: 'ChemDraw Cloud', them: 'Structure drawing only', us: 'PubChem + AlphaFold + ADMET' },
              { vs: 'IBM Quantum', them: '-273°C + $15M hardware', us: '19V adapter, 0.001s, O(1)' },
            ].map(c => (
              <div key={c.vs} style={{ background: 'var(--bg-void)', borderRadius: '0.5rem', padding: '0.75rem', border: '1px solid var(--border)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                <p style={{ fontWeight: 600, color: 'var(--text-primary)', marginBottom: '0.25rem' }}>{c.vs}</p>
                <p style={{ color: 'var(--red)', marginBottom: '0.25rem' }}>❌ {c.them}</p>
                <p style={{ color: 'var(--mint)' }}>✓ {c.us}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </ModuleLayout>
  );
}
