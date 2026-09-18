'use client';

// K-310 (19.09.2026, audit/findings/K.md): extracted from app/(dashboard)/
// assistant/page.tsx so the new floating widget (components/
// FloatingAssistant.tsx) and the full /assistant page share the exact
// same message types, tool-call humanization (including the K-309
// live-verified protein_lookup/pharma_lookup defensive fallbacks), and
// markdown rendering -- a fix or a bug in one must never be able to
// silently diverge from the other. This file is deliberately state-free
// (no hooks besides CopyButton's own local one) -- both call sites own
// their own session/message state independently.

import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

// ─── Types ────────────────────────────────────────────────────────────────────

export interface SessionInfo {
  session_id: string;
  mode: string;
  user_level: string;
  greeting?: string;
  instructions?: string;
  status: string;
}

// GET /lab/session/{id}/ask -- agent_respond()'s tools_called, previously
// computed by the backend and silently discarded on the frontend (same
// "real data computed, then thrown away before the UI" pattern found and
// fixed several times this session). result_preview is a size-bounded
// real slice of what the tool actually returned (api/utils/lab_agent.py::
// _bounded_preview()), not just field names.
export interface ToolCallLogEntry {
  tool: string;
  input?: Record<string, unknown>;
  result_keys?: string[];
  result_preview?: unknown;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  error_detected?: boolean;
  turn?: number;
  timestamp: number;
  tools_called?: ToolCallLogEntry[];
  // K-311 (19.09.2026, audit/findings/K.md): partner, live-observed --
  // "Розумний чи шаблонний" needed to be visible per message, not a
  // one-time disclaimer. "llm" = the client's own BYOK model actually
  // answered; "rule_based" = the narrow pattern-matching fallback (no
  // key configured, OR a configured key's call failed and
  // api/utils/lab_agent.py::_llm_respond() silently fell back --
  // honestly reported either way, see that function's own docstring).
  // Undefined only for the static session-start greeting, which isn't
  // model-generated at all.
  engine?: 'llm' | 'rule_based';
}

// GET /lab/sessions -- durable chat history: every chat that's had at
// least one real message, named (title) and resumable, regardless of
// whether it's still active or already marked complete.
export interface PastSession {
  session_id: string;
  mode: string;
  user_level: string;
  title: string | null;
  status: string;
  total_turns: number;
  created_at: string;
  updated_at: string;
}

export type AgentMode = 'manual' | 'semi_auto';
export type UserLevel = 'professional' | 'beginner';

export const ACCENT = 'var(--mint)';

// ─── Quick-start templates ────────────────────────────────────────────────────
// Reflects the real, differentiated capabilities built into this pipeline:
// target-aware EGFR/kinase screening (core/target_reference_screening.py),
// CNS-penetration ML (core/cns_penetration_predictor.py), and cascade
// multi-stage screening (/pharma/cascade-screen) -- not generic OTC-drug
// examples that say nothing about what this platform does differently.
export const CHAT_TEMPLATES: { label: string; message: string; mode: AgentMode }[] = [
  { label: 'Скринінг за мішенню', message: "Перевір спорідненість Gefitinib до EGFR і розрахуй ADMET", mode: 'semi_auto' },
  { label: "CNS-проникнення", message: "Чи проникає ця сполука через гематоенцефалічний бар'єр — перевір Caffeine", mode: 'semi_auto' },
  { label: 'Каскадний скринінг', message: 'Поясни каскадний скринінг Lipinski → ADMET → VQE', mode: 'manual' },
  { label: 'Формула AQOE', message: 'Що таке cos²(2εθ) в контексті AQOE?', mode: 'manual' },
];

// ─── Message rendering helpers ─────────────────────────────────────────────────

// K-309 (19.09.2026, audit/findings/K.md): "Дії агента" used to dump raw
// JSON.stringify(tc.input) / (tc.result_preview) at the user -- accurate,
// but unreadable to anyone who doesn't already know the 12 backend tool
// names in api/utils/lab_agent.py::_execute_tool(). This maps each REAL
// tool (verified against that function, not guessed) to a plain-language
// label and a one-line human summary of what it actually did, built from
// the real input/result fields -- the raw JSON stays available one click
// deeper for anyone who wants it, never hidden, just not the default view.
export const TOOL_LABELS: Record<string, string> = {
  list_my_compounds: 'Перегляд бібліотеки сполук',
  pharma_lookup: 'Пошук сполуки (PubChem + ADMET)',
  protein_lookup: 'Пошук білка (AlphaFold)',
  aqoe_compute: 'O(1)-обчислення амплітуди',
  optimize: 'Оптимізація',
  certify: 'Сертифікація EU AI Act',
  security_audit: 'Аудит безпеки',
  chemistry: 'Квантова хімія (VQE)',
  pharma_discovery_screen: 'Скринінг сполук (Discovery Pipeline)',
  plate_layout: 'Розкладка лабораторного планшета',
  verify_reproducibility: 'Верифікація відтворюваності',
  synthesis_executor: 'Виконавчий лист синтезу',
};

export function humanizeToolCall(tc: ToolCallLogEntry): string {
  const input = tc.input ?? {};
  const result = (tc.result_preview ?? {}) as Record<string, unknown>;
  switch (tc.tool) {
    case 'pharma_lookup': {
      // K-309 live-verified: input isn't always populated by the backend
      // -- molecule_resolver's real to_dict() always carries name/formula
      // when found, so fall back to that rather than showing "undefined".
      const queried = input.molecule ?? result.name;
      return result.found === false
        ? `Не знайдено сполуку «${queried ?? '?'}»`
        : `Знайдено «${result.name ?? queried ?? '?'}»${result.formula ? ` (${result.formula})` : ''}`;
    }
    case 'protein_lookup': {
      // K-309 live-verified finding: tc.input is sometimes not populated
      // by the backend for this tool at all (input.protein then reads as
      // undefined) -- result_preview always carries gene_name/
      // protein_name from the real AlphaFold response, so fall back to
      // that rather than showing a literal "undefined" to the user.
      const name = input.protein ?? result.gene_name ?? result.protein_name;
      return name ? `Знайдено білок «${name}»` : 'Пошук білка в AlphaFold';
    }
    case 'pharma_discovery_screen':
      return `Скринінг проти мішені «${input.target}»` +
        (typeof result.n_screened === 'number' ? ` — перевірено ${result.n_screened} сполук` : '');
    case 'verify_reproducibility':
      return 'Перевірено відтворюваність результату' +
        (typeof result.verified === 'boolean' ? (result.verified ? ' — підтверджено' : ' — розбіжність знайдена') : '');
    case 'certify':
      return 'Згенеровано сертифікат EU AI Act' +
        (typeof result.certificate_id === 'string' ? ` (${result.certificate_id.slice(0, 12)}…)` : '');
    case 'chemistry':
      return `Квантовий розрахунок: ${input.operation ?? 'VQE'}`;
    case 'list_my_compounds':
      return typeof result.count === 'number' ? `Знайдено ${result.count} сполук у бібліотеці` : 'Перегляд бібліотеки сполук';
    case 'plate_layout':
      return 'Згенеровано розкладку планшета';
    case 'synthesis_executor':
      return 'Сформовано лист синтезу';
    case 'security_audit':
      return 'Проведено аудит безпеки';
    case 'optimize':
      return `Оптимізація домену «${input.domain}»`;
    case 'aqoe_compute':
      return `O(1)-обчислення (${input.qubits ?? '?'} qubits)`;
    default:
      return TOOL_LABELS[tc.tool] ?? tc.tool;
  }
}

export function formatRelativeTime(ts: number): string {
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
// markdown -- **bold**, `| tables |`, bullet lists -- so this renders
// through react-markdown rather than a raw <pre> (which used to show
// users literal asterisks/pipe characters). Component overrides keep the
// existing dark/mono theme rather than react-markdown's default styling.
export const markdownComponents: Components = {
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

export function MarkdownMessage({ content }: { content: string }) {
  return (
    <div style={{ lineHeight: 1.6 }}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>{content}</ReactMarkdown>
    </div>
  );
}

export function CopyButton({ text }: { text: string }) {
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

// K-311: compact, always-visible per-message indicator -- "Розумний"
// (real BYOK LLM answered) vs "Шаблонний" (rule-based pattern match, no
// key configured or the LLM call failed and silently fell back). Renders
// nothing for the static session-start greeting (engine is undefined
// there -- it was never model-generated at all, labeling it either way
// would be dishonest).
export function EngineBadge({ engine }: { engine?: 'llm' | 'rule_based' }) {
  if (!engine) return null;
  const isLlm = engine === 'llm';
  return (
    <span
      title={isLlm
        ? 'Відповів реальний AI-провайдер (ваш BYOK-ключ)'
        : 'Шаблонна відповідь без підключеної AI-моделі — розпізнає обмежений набір запитів. Додайте API-ключ у НАЛАШТУВАННЯ → API KEY для повного розуміння.'}
      style={{
        display: 'inline-flex', alignItems: 'center', gap: '0.2rem',
        fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700,
        padding: '0.05rem 0.35rem', borderRadius: '0.6rem', letterSpacing: '0.03em',
        ...(isLlm
          ? { color: 'var(--mint)', border: '1px solid rgba(28,138,75,0.4)', background: 'rgba(28,138,75,0.1)' }
          : { color: 'var(--amber, #d97706)', border: '1px solid rgba(217,119,6,0.4)', background: 'rgba(217,119,6,0.1)' }),
      }}
    >
      {isLlm ? '🧠 РОЗУМНИЙ' : '📋 ШАБЛОННИЙ'}
    </span>
  );
}
