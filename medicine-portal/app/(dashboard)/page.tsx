'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import {
  Activity, Atom, Beaker, CheckCircle2, ChevronDown, ChevronRight,
  ChevronUp, Dna, ExternalLink, FlaskConical, Key, Loader2, Mail,
  Microscope, MessageSquare, ShieldCheck, Users, Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { useHistory, type HistoryItem } from '@/hooks/useHistory';
import { SparkLine } from '@/components/module/MiniChart';
// K-307 (19.09.2026, audit/findings/K.md): партнерське прохання --
// /license та /history більше не окремі пункти меню (Sidebar.tsx);
// їхній детальний вміст рендериться тут же, у кабінеті, компактно й
// згорнуто за замовчуванням ("мінімалізм до деталей").
import { LicensePanel } from '@/components/LicensePanel';
import { HistoryPanel } from '@/components/HistoryPanel';

// ─── Types ────────────────────────────────────────────────────────────────────

interface BalanceData {
  balance: number;
  estimated_calls_remaining: number;
  low_balance_warning: boolean;
}

interface AccountLicense {
  tier: string;
  status: string;
  expires_at: string;
  validation_count: number;
  modules: string[];
}

interface AccountProfile {
  full_name: string;
  company: string;
  email: string;
}

// K-312 (19.09.2026, audit/findings/K.md): real per-operation usage --
// most of the platform's distinct tools (screening, ADMET, protein
// folding, VQE, discovery, cascade screening, chemistry lookup/compare/
// reaction...) persist under the same module="pharma"/"pharma_chem"/
// "chemistry" bucket, distinguished only by `operation` -- the old
// module-level /history/summary can't tell them apart, so the кабінет
// never showed which tools an account actually uses.
interface OperationSummaryItem {
  module: string;
  operation: string;
  total: number;
  verified: number;
  last_computed_at: string | null;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const OP_META: Record<string, { label: string; icon: typeof FlaskConical; color: string }> = {
  screen: { label: 'Скринінг сполук', icon: FlaskConical, color: 'var(--mint)' },
  vqe: { label: 'Квантова хімія (VQE)', icon: Atom, color: 'var(--cyan)' },
  admet: { label: 'ADMET-аналіз', icon: Beaker, color: 'var(--amber)' },
  alphafold: { label: 'Згортання білка', icon: Dna, color: '#a78bfa' },
  kinetics: { label: 'Кінетика реакції', icon: Activity, color: 'var(--cyan)' },
  bond: { label: 'Аналіз зв’язку', icon: Microscope, color: 'var(--text-dim)' },
  // 2026-08-18: audit of the live activity feed found these real `operation`
  // values (grepped across api/routes/*.py's _persist_*_history() calls)
  // had no OP_META entry at all — every one silently fell back to the raw
  // snake_case backend code (e.g. "cascade_screen", "vqe_compute") instead
  // of a translated label, visible directly on the client's own dashboard.
  screen_selectivity: { label: 'Селективність до мішеней', icon: FlaskConical, color: 'var(--mint)' },
  cascade_screen: { label: 'Каскадний скринінг', icon: Zap, color: 'var(--amber)' },
  discovery_screen: { label: 'Discovery-скринінг', icon: FlaskConical, color: 'var(--mint)' },
  validate: { label: 'Валідація хімії', icon: CheckCircle2, color: 'var(--cyan)' },
  analyze: { label: 'Аналіз сполуки', icon: Microscope, color: 'var(--text-dim)' },
  compare: { label: 'Порівняння сполук', icon: Activity, color: 'var(--cyan)' },
  reaction: { label: 'Хімічна реакція', icon: Beaker, color: 'var(--amber)' },
  lookup: { label: 'Пошук сполуки', icon: FlaskConical, color: 'var(--mint)' },
  protein_lookup: { label: 'Пошук білка', icon: Dna, color: '#a78bfa' },
  fold: { label: 'Згортання білка', icon: Dna, color: '#a78bfa' },
  protein_folding: { label: 'Згортання білка', icon: Dna, color: '#a78bfa' },
  binding_energy: { label: 'Енергія зв’язування', icon: Atom, color: 'var(--cyan)' },
  dynamics: { label: 'Молекулярна динаміка', icon: Activity, color: 'var(--cyan)' },
  vqe_compute: { label: 'Квантова хімія (VQE)', icon: Atom, color: 'var(--cyan)' },
  bond_analysis: { label: 'Аналіз зв’язку', icon: Microscope, color: 'var(--text-dim)' },
  reaction_kinetics: { label: 'Кінетика реакції', icon: Activity, color: 'var(--cyan)' },
  reaction_enthalpy: { label: 'Ентальпія реакції', icon: Beaker, color: 'var(--amber)' },
  electronegativity: { label: 'Електронегативність', icon: Zap, color: 'var(--cyan)' },
  ionization_potential: { label: 'Потенціал іонізації', icon: Zap, color: 'var(--cyan)' },
  mol_properties: { label: 'Властивості молекули', icon: Microscope, color: 'var(--text-dim)' },
  // 2026-09-19 (K-312): found live in the real usage widget -- module="pharma"
  // operation from POST /pharma/physicochemistry (pKa + LogS profile), had
  // no OP_META entry so it fell back to the raw backend code.
  physicochemistry: { label: 'Фізико-хімічний профіль (pKa/LogS)', icon: Beaker, color: 'var(--amber)' },
  // K-324 (19.09.2026, audit/findings/K.md K-323): genomics_pipeline.py's
  // 4 tools never wrote history at all before this — first time these
  // operation codes exist in opSummary, so their OP_META entries are new
  // too (not just a missing-translation gap like the ones above).
  codon_optimize: { label: 'Оптимізація кодонів', icon: Dna, color: '#a78bfa' },
  rna_fold: { label: 'Згортання РНК', icon: Dna, color: '#a78bfa' },
  crispr_screen: { label: 'CRISPR-скринінг', icon: Zap, color: '#a78bfa' },
  sequence_analyze: { label: 'Аналіз послідовності', icon: Microscope, color: '#a78bfa' },
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function fmtNum(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(0)}K`;
  return n.toLocaleString();
}

function fmtDateTime(iso: string) {
  return new Date(iso).toLocaleString('uk-UA', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
}

function fmtDay(d: Date) {
  return d.toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit' });
}

function daysUntil(iso: string): number {
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}

const TIER_LABEL: Record<string, string> = {
  starter: 'STARTER', professional: 'PROFESSIONAL', enterprise: 'ENTERPRISE', unlimited: 'UNLIMITED',
};

// K-314 (19.09.2026): партнерське прохання -- "нові блоки, з посиланнями
// на той чи інший інструмент", приклад геноміки (ОПТИМІЗАЦІЯ КОДОНІВ/
// ЗГОРТАННЯ РНК/CRISPR-СКРИНІНГ/АНАЛІЗ ПОСЛІДОВНОСТІ). Кожен пункт --
// реальна вкладка реальної сторінки (`?tab=...`), перевірена читанням
// самого коду відповідної сторінки, а не вигадана назва: /screen,
// /discover, /chem, /ask вже підтримували deep-link через ?tab= до
// цього; /reports отримав таку саму підтримку в цій же сесії (K-314).
// /library, /prefilter, /compliance навмисно без під-переліку -- в них
// немає внутрішніх вкладок, лише один суцільний інструмент.
const ECOSYSTEM_SECTIONS: { title: string; icon: typeof FlaskConical; tools: { label: string; href: string }[] }[] = [
  {
    title: 'СКРИНІНГ ТА ADMET', icon: FlaskConical, tools: [
      { label: 'Скринінг за мішенню', href: '/screen?tab=screen' },
      { label: 'Селективність до мішеней', href: '/screen?tab=selectivity' },
      { label: 'Фізико-хімія (pKa/LogS)', href: '/screen?tab=physchem' },
      { label: 'SDF-файл', href: '/screen?tab=sdf' },
      { label: 'Каскадний скринінг', href: '/screen?tab=cascade' },
      { label: 'Універсальний каскад', href: '/screen?tab=ucf' },
      { label: 'Бенчмарк каскаду', href: '/screen?tab=cascade_bench' },
      { label: 'Синтез', href: '/screen?tab=synthesis' },
    ],
  },
  {
    title: 'DISCOVERY', icon: Zap, tools: [
      { label: 'Скринінг за мішенню', href: '/discover?tab=screen' },
      { label: 'O(1) бенчмарк', href: '/discover?tab=benchmark' },
      { label: 'Розміщення на планшеті', href: '/discover?tab=plate' },
    ],
  },
  {
    title: 'ХІМІЯ', icon: Atom, tools: [
      { label: 'Згортання білка', href: '/chem?tab=fold' },
      { label: 'VQE', href: '/chem?tab=vqe' },
      { label: 'Universal VQE (ab-initio)', href: '/chem?tab=universal_vqe' },
      { label: "Зв'язки та кінетика", href: '/chem?tab=bonds' },
      { label: 'Розширена хімія', href: '/chem?tab=advanced' },
    ],
  },
  {
    title: 'ГЕНОМІКА', icon: Dna, tools: [
      { label: 'Оптимізація кодонів', href: '/genomics?tab=codon' },
      { label: 'Згортання РНК', href: '/genomics?tab=rnafold' },
      { label: 'CRISPR-скринінг', href: '/genomics?tab=crispr' },
      { label: 'Аналіз послідовності', href: '/genomics?tab=analyze' },
    ],
  },
  {
    title: 'ЗАПИТАТИ', icon: MessageSquare, tools: [
      { label: 'Сполука', href: '/ask?tab=compound' },
      { label: 'Білок', href: '/ask?tab=protein' },
      { label: 'Порівняти', href: '/ask?tab=compare' },
    ],
  },
  {
    title: 'СЕРТИФІКАТИ', icon: ShieldCheck, tools: [
      { label: 'EU AI Act відповідність', href: '/reports?tab=compliance' },
      { label: 'Валідація методології', href: '/reports?tab=validation' },
    ],
  },
];

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

// ─── Sub-components ──────────────────────────────────────────────────────────

// K-314 (19.09.2026): partner asked to merge every "СТАТИСТИКА АКАУНТА"
// box into one panel, standard (non-bold) text instead of the previous
// bordered-card-per-metric look -- the number itself is the emphasis,
// not a box around it.
function StatItem({ label, value, highlight }: {
  label: string; value: string; highlight?: boolean;
}) {
  return (
    <div style={{ minWidth: '9rem' }}>
      <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: highlight ? 'var(--mint)' : 'var(--text-primary)' }}>
        {value}
      </div>
    </div>
  );
}

function ActivityRow({ item }: { item: HistoryItem }) {
  const meta = OP_META[item.operation] ?? { label: item.operation, icon: Activity, color: 'var(--text-dim)' };
  const Icon = meta.icon;
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', padding: '0.55rem 0', borderBottom: '1px solid var(--border-dim, var(--border))' }}>
      <div style={{ width: '1.75rem', height: '1.75rem', flexShrink: 0, border: `1px solid ${meta.color}`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Icon size={13} style={{ color: meta.color }} />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-primary)', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {meta.label}
        </div>
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginTop: '0.1rem', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {item.label ?? '—'} · {fmtDateTime(item.created_at)}
        </div>
      </div>
      {item.verified && (
        <div title="Підтверджено математичним сертифікатом" style={{ display: 'flex', alignItems: 'center', flexShrink: 0 }}>
          <ShieldCheck size={13} style={{ color: 'var(--mint)' }} />
        </div>
      )}
    </div>
  );
}

// K-312/K-313: one row of real tool-usage — icon/label from OP_META (or a
// dedicated icon for non-ModuleResult sources like library jobs / AI
// sessions), a real count, a proportional bar against the busiest tool,
// and how many of those runs carry a verified math certificate. Standard
// (non-bold) text weight throughout — the number is the emphasis, not
// the font weight. Clickable (href, for a real page, or onClick, for an
// in-page evidence deep-link) so a scientist can go verify a count
// instead of just trusting it.
function UsageRow({ icon: Icon, label, color, total, verified, maxTotal, href, onClick }: {
  icon: typeof Activity; label: string; color: string; total: number; verified: number;
  maxTotal: number; href?: string; onClick?: () => void;
}) {
  const pct = maxTotal > 0 ? Math.max(4, Math.round((total / maxTotal) * 100)) : 0;
  const clickable = !!href || !!onClick;
  const content = (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', padding: '0.4rem 0' }}>
      <div style={{ width: '1.6rem', height: '1.6rem', flexShrink: 0, border: `1px solid ${color}`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        <Icon size={12} style={{ color }} />
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: '0.5rem' }}>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: clickable ? 'var(--cyan)' : 'var(--text-primary)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {label}
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.15rem', flexShrink: 0 }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>
              {total.toLocaleString()}
            </span>
            {clickable && <ChevronRight size={10} style={{ color: 'var(--text-dim)' }} />}
          </span>
        </div>
        <div style={{ height: '3px', background: 'var(--bg-void)', marginTop: '0.3rem', overflow: 'hidden' }}>
          <div style={{ height: '100%', width: `${pct}%`, background: color, opacity: 0.75 }} />
        </div>
        {verified > 0 && (
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
            {verified} підтверджено сертифікатом
          </div>
        )}
      </div>
    </div>
  );
  if (href) return <Link href={href} style={{ display: 'block' }}>{content}</Link>;
  if (onClick) return (
    <button onClick={onClick} style={{ display: 'block', width: '100%', background: 'transparent', border: 'none', padding: 0, textAlign: 'left', cursor: 'pointer' }} title="Показати реальні записи, що склали цей рахунок">
      {content}
    </button>
  );
  return content;
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function DashboardPage() {
  const historyManager = useHistory('pharma');
  const [balance, setBalance] = useState<BalanceData | null>(null);
  const [loadingBalance, setLoadingBalance] = useState(true);
  const [license, setLicense] = useState<AccountLicense | null>(null);
  const [licenseError, setLicenseError] = useState(false);
  const [profile, setProfile] = useState<AccountProfile | null>(null);
  const [sessionCount, setSessionCount] = useState<number | null>(null);
  const [loadingAccount, setLoadingAccount] = useState(true);
  // K-307: collapsed by default -- expand-in-place instead of navigating
  // to a separate /license or /history page.
  const [licenseExpanded, setLicenseExpanded] = useState(false);
  const [historyExpanded, setHistoryExpanded] = useState(false);
  // K-313: which tool's evidence to pre-filter HistoryPanel to when a
  // scientist clicks a usage row to verify a count. null = unfiltered.
  const [historyFilter, setHistoryFilter] = useState<{
    // K-324 (19.09.2026): "genomics" added -- see the same fix's note at
    // evidenceModule below (usageByTool.map) for why the fallback to
    // 'pharma' would otherwise silently misfile every genomics click.
    module: 'pharma' | 'chemistry' | 'pharma_chem' | 'genomics'; operations: string[]; label: string; total: number;
  } | null>(null);
  const historyPanelRef = useRef<HTMLDivElement>(null);

  function verifyUsage(module: 'pharma' | 'chemistry' | 'pharma_chem' | 'genomics', operations: string[], label: string, total: number) {
    setHistoryFilter({ module, operations, label, total });
    setHistoryExpanded(true);
    requestAnimationFrame(() => historyPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  }

  // K-312: real usage across every tool -- see OperationSummaryItem above.
  const [opSummary, setOpSummary] = useState<OperationSummaryItem[] | null>(null);
  const [libraryJobCount, setLibraryJobCount] = useState<number | null>(null);
  const [assistantSessionCount, setAssistantSessionCount] = useState<number | null>(null);
  const [loadingUsage, setLoadingUsage] = useState(true);

  useEffect(() => {
    apiClient.get('/billing/credits/balance')
      .then(res => setBalance(res.data))
      .catch(() => setBalance({ balance: 0, estimated_calls_remaining: 0, low_balance_warning: false }))
      .finally(() => setLoadingBalance(false));
  }, []);

  useEffect(() => {
    Promise.allSettled([
      apiClient.get('/history/summary/by-operation'),
      // limit=100: an honest "at least this many, capped for a cheap call"
      // count -- there is no total-count endpoint for library jobs today.
      apiClient.get('/pharma/library/screen/jobs', { params: { limit: 100 } }),
      apiClient.get('/lab/sessions'),
    ]).then(([ops, jobs, sessions]) => {
      if (ops.status === 'fulfilled') setOpSummary(ops.value.data);
      else setOpSummary([]);
      if (jobs.status === 'fulfilled') setLibraryJobCount(jobs.value.data?.jobs?.length ?? 0);
      if (sessions.status === 'fulfilled') {
        const list = sessions.value.data?.sessions;
        setAssistantSessionCount(Array.isArray(list) ? list.length : 0);
      }
    }).finally(() => setLoadingUsage(false));
  }, []);

  // Real per-tool usage, grouped by OP_META's human label so operation-key
  // synonyms that mean the same thing to a user (e.g. "vqe" and
  // "vqe_compute", or "fold"/"protein_folding"/"alphafold") collapse into
  // one row instead of fragmenting the same tool across several bars.
  const usageByTool = useMemo(() => {
    // K-313: also collect which real backend `operation` values (and
    // which single `module`) feed each grouped label, so a click can
    // deep-link to GET /history/{module}?operations=... and show the
    // scientist the actual records behind the number.
    const groups = new Map<string, {
      icon: typeof Activity; color: string; total: number; verified: number;
      operations: string[]; module: string;
    }>();
    for (const row of opSummary ?? []) {
      const meta = OP_META[row.operation] ?? { label: row.operation, icon: Activity, color: 'var(--text-dim)' };
      const g = groups.get(meta.label) ?? { icon: meta.icon, color: meta.color, total: 0, verified: 0, operations: [], module: row.module };
      g.total += row.total;
      g.verified += row.verified;
      g.operations.push(row.operation);
      groups.set(meta.label, g);
    }
    return Array.from(groups.entries())
      .map(([label, g]) => ({ label, ...g }))
      .sort((a, b) => b.total - a.total);
  }, [opSummary]);

  const totalOpsAll = useMemo(
    () => (opSummary ?? []).reduce((s, r) => s + r.total, 0),
    [opSummary]
  );
  const verifiedOpsAll = useMemo(
    () => (opSummary ?? []).reduce((s, r) => s + r.verified, 0),
    [opSummary]
  );
  const verifiedPctAll = totalOpsAll > 0 ? Math.round((verifiedOpsAll / totalOpsAll) * 100) : null;
  const lastActivityAll = useMemo(() => {
    const timestamps = (opSummary ?? [])
      .map(r => r.last_computed_at)
      .filter((t): t is string => !!t);
    if (timestamps.length === 0) return null;
    return timestamps.reduce((a, b) => (a > b ? a : b));
  }, [opSummary]);

  const maxToolTotal = useMemo(
    () => Math.max(1, ...usageByTool.map(u => u.total), libraryJobCount ?? 0, assistantSessionCount ?? 0),
    [usageByTool, libraryJobCount, assistantSessionCount]
  );

  // Account statistics — license tier/status, active sessions, profile.
  // /license/* requires a license key (set in Settings → API & Keys); a
  // missing key is a normal state here (not every account has bound one
  // yet), so a 404/error just means "no license bound" rather than a
  // real failure — same handling as the full /license page.
  useEffect(() => {
    Promise.allSettled([
      apiClient.get('/license/info'),
      apiClient.get('/license/sessions'),
      apiClient.get('/auth/me'),
    ]).then(([info, sessions, me]) => {
      if (info.status === 'fulfilled') setLicense(info.value.data);
      else setLicenseError(true);
      if (sessions.status === 'fulfilled') setSessionCount(Array.isArray(sessions.value.data) ? sessions.value.data.length : null);
      if (me.status === 'fulfilled') setProfile(me.value.data);
    }).finally(() => setLoadingAccount(false));
  }, []);

  // Bucket the last 14 days of activity into a daily count trend.
  const activityTrend = useMemo(() => {
    const days = 14;
    const counts = new Array(days).fill(0);
    const now = new Date();
    const todayMidnight = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    for (const item of historyManager.items) {
      const d = new Date(item.created_at);
      const dayMidnight = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      const diffDays = Math.round((todayMidnight.getTime() - dayMidnight.getTime()) / 86_400_000);
      if (diffDays >= 0 && diffDays < days) counts[days - 1 - diffDays] += 1;
    }
    return counts;
  }, [historyManager.items]);

  const trendLabelStart = fmtDay(new Date(Date.now() - 13 * 86_400_000));
  const trendLabelEnd = fmtDay(new Date());

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

      {/* Hero */}
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <FlaskConical size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, letterSpacing: '0.06em', color: 'var(--text-primary)', margin: 0 }}>
            ВІТАЄМО У КАБІНЕТІ
          </h1>
          <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
            EU AI Act 2026
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Не знаєте, з чого почати? Натисніть «AI-Помічник» зліва і опишіть завдання звичайною мовою —
          він сам підбере потрібний інструмент (скринінг, ADMET, білки, хімія).
        </p>
      </div>

      {/* K-314: one merged "account + usage" panel -- was two separate
          blocks (a bordered-card grid for license/session/org, and a
          second bordered-card row for operation totals). Standard text
          weight, no per-metric box; the usage-derived items (ops/
          verified/credits/last-activity) don't depend on a bound
          license key, so they render even when licenseError is true. */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <Key size={13} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">СТАТИСТИКА АКАУНТА</span>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.1rem 2rem' }}>
          {loadingAccount ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <Loader2 size={13} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</span>
            </div>
          ) : licenseError ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                Ліцензійний ключ не прив&apos;язано.
              </span>
              <Link href="/settings?tab=api" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
                Додати ключ у налаштуваннях <ChevronRight size={11} />
              </Link>
            </div>
          ) : (
            <>
              <StatItem
                label="ТАРИФ"
                value={license ? (TIER_LABEL[license.tier] || license.tier.toUpperCase()) : '—'}
                highlight
              />
              <StatItem
                label="СТАТУС ЛІЦЕНЗІЇ"
                value={license ? (license.status === 'active' ? 'АКТИВНА' : license.status.toUpperCase()) : '—'}
                highlight={license?.status === 'active'}
              />
              <StatItem
                label="ДІЄ ДО"
                value={license ? `${daysUntil(license.expires_at)}д` : '—'}
                highlight={license ? daysUntil(license.expires_at) > 60 : false}
              />
              <StatItem
                label="ВСЬОГО ВАЛІДАЦІЙ"
                value={license ? license.validation_count.toLocaleString() : '—'}
              />
              <StatItem
                label="АКТИВНІ СЕСІЇ"
                value={sessionCount !== null ? String(sessionCount) : '—'}
              />
              <StatItem
                label="ОРГАНІЗАЦІЯ"
                value={profile?.company || profile?.full_name || 'НЕ ВКАЗАНО'}
              />
            </>
          )}

          {/* K-312: totals now cover every tool (pharma + pharma_chem +
              chemistry), not just the pharma module. */}
          <StatItem label="ВСЬОГО ОПЕРАЦІЙ" value={loadingUsage ? '…' : String(totalOpsAll)} />
          <StatItem label="ПІДТВЕРДЖЕНО" value={verifiedPctAll !== null ? `${verifiedPctAll}%` : '—'} highlight={!!verifiedPctAll && verifiedPctAll >= 90} />
          <StatItem
            label="ЗАЛИШИЛОСЬ ОПЕРАЦІЙ"
            value={loadingBalance ? '…' : fmtNum(balance?.balance ?? 0)}
            highlight={!balance?.low_balance_warning}
          />
          <StatItem
            label="ОСТАННЯ АКТИВНІСТЬ"
            value={lastActivityAll ? fmtDateTime(lastActivityAll) : 'Ще немає'}
          />
        </div>

        <div style={{ display: 'flex', gap: '1rem', marginTop: '1rem', paddingTop: '0.6rem', borderTop: '1px solid var(--border)' }}>
          <button
            onClick={() => setLicenseExpanded(v => !v)}
            style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}
          >
            Деталі ліцензії та сесій {licenseExpanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
          </button>
          <Link href="/billing" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
            Підписка та рахунки <ChevronRight size={11} />
          </Link>
        </div>
      </div>

      {/* K-307: license detail, expanded in-place -- was a separate
          /license page linked from the main sidebar menu. LicensePanel
          renders its own bordered sub-panels, so no extra wrapper here. */}
      {licenseExpanded && <LicensePanel />}

      {balance?.low_balance_warning && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.875rem' }}>
          <Zap size={13} style={{ color: 'var(--red)', flexShrink: 0 }} />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)', letterSpacing: '0.04em' }}>
            МАЛО ОПЕРАЦІЙ ЗАЛИШИЛОСЬ
          </span>
          <Link href="/billing/credits" style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)', fontWeight: 700, textDecoration: 'underline' }}>
            ЗАМОВИТИ ПАКЕТ →
          </Link>
        </div>
      )}

      {/* Activity + trend */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 1fr)', gap: '0.75rem' }}>
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem' }}>
            <div className="section-label">ОСТАННЯ ДІЯЛЬНІСТЬ</div>
            {/* K-307: full history, expanded in-place -- was a separate
                /history page linked from the main sidebar menu. */}
            <button
              onClick={() => setHistoryExpanded(v => !v)}
              style={{ background: 'none', border: 'none', padding: 0, cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}
            >
              ПОВНА ІСТОРІЯ {historyExpanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
            </button>
          </div>
          {historyManager.loading ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '1.5rem 0', justifyContent: 'center' }}>
              <Loader2 size={13} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</span>
            </div>
          ) : historyManager.items.length === 0 ? (
            <div style={{ padding: '1.5rem 0', textAlign: 'center' }}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>
                Ще немає жодної операції
              </p>
              <Link href="/assistant" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.04em', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
                Почати з AI-помічника <ChevronRight size={11} />
              </Link>
            </div>
          ) : (
            <div style={{ maxHeight: '360px', overflowY: 'auto' }}>
              {historyManager.items.slice(0, 20).map(item => <ActivityRow key={item.id} item={item} />)}
            </div>
          )}
        </div>

        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>АКТИВНІСТЬ ЗА 14 ДНІВ</div>
          {activityTrend.some(v => v > 0) ? (
            <>
              <SparkLine values={activityTrend} width={220} height={64} color="var(--mint)" showDots />
              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: '0.4rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{trendLabelStart}</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{trendLabelEnd}</span>
              </div>
            </>
          ) : (
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Немає даних за останні 14 днів</p>
          )}
        </div>
      </div>

      {/* K-307: HistoryPanel renders its own bordered sub-panels.
          K-313: historyFilter (set by clicking a usage row below) deep-
          links it to the real records behind a displayed count -- the
          `key` forces a clean remount so its internal state matches
          whichever tool was just clicked. */}
      <div ref={historyPanelRef}>
        {historyExpanded && (
          <HistoryPanel
            key={historyFilter ? `${historyFilter.module}:${historyFilter.operations.join(',')}` : 'default'}
            initialModule={historyFilter?.module}
            initialOperations={historyFilter?.operations}
            initialFilterLabel={historyFilter?.label}
            initialFilterTotal={historyFilter?.total}
          />
        )}
      </div>

      {/* K-312: real per-tool usage — replaces a static "what we do"
          marketing block (4 generic cards, zero real numbers) that used
          to sit here. Every number below comes from a real backend
          aggregate (GET /history/summary/by-operation,
          GET /pharma/library/screen/jobs, GET /lab/sessions) — a tool
          the account never used simply doesn't appear, rather than
          showing a fake zero. */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.75rem' }}>ВИКОРИСТАННЯ ІНСТРУМЕНТІВ</div>

        {loadingUsage ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '1.5rem 0', justifyContent: 'center' }}>
            <Loader2 size={13} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</span>
          </div>
        ) : usageByTool.length === 0 && !libraryJobCount && !assistantSessionCount ? (
          <div style={{ padding: '1.5rem 0', textAlign: 'center' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>
              Жоден інструмент ще не використовувався
            </p>
            <Link href="/assistant" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.04em', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
              Почати з AI-помічника <ChevronRight size={11} />
            </Link>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', columnGap: '1.5rem' }}>
            {usageByTool.map(u => {
              // K-324 (19.09.2026, audit/findings/K.md K-323): "genomics"
              // used to fall through to 'pharma' here (any module besides
              // chemistry/pharma_chem did) -- clicking a genomics usage row
              // would deep-link into pharma's history instead of its own,
              // showing the wrong (or empty) records.
              const evidenceModule: 'pharma' | 'chemistry' | 'pharma_chem' | 'genomics' =
                u.module === 'chemistry' || u.module === 'pharma_chem' || u.module === 'genomics' ? u.module : 'pharma';
              return (
                <UsageRow
                  key={u.label} icon={u.icon} label={u.label} color={u.color} total={u.total}
                  verified={u.verified} maxTotal={maxToolTotal}
                  onClick={() => verifyUsage(evidenceModule, u.operations, u.label, u.total)}
                />
              );
            })}
            {!!libraryJobCount && (
              <UsageRow icon={FlaskConical} label="Бібліотека (CSV-скринінг)" color="var(--mint)" total={libraryJobCount} verified={0} maxTotal={maxToolTotal} href="/library" />
            )}
            {!!assistantSessionCount && (
              <UsageRow icon={MessageSquare} label="AI-Помічник (розмови)" color="var(--cyan)" total={assistantSessionCount} verified={0} maxTotal={maxToolTotal} href="/assistant" />
            )}
          </div>
        )}

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', paddingTop: '0.75rem', marginTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
          <Link href="/assistant" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.04em' }}>
            <MessageSquare size={12} /> Запитати AI-помічника <ChevronRight size={11} />
          </Link>
          <a href="mailto:contracts@realityforge.ai" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.04em', marginLeft: 'auto' }}>
            <Mail size={12} /> Написати підтримці
          </a>
        </div>
      </div>

      {/* K-314: ecosystem tool directory -- real sub-tools per section,
          each a working deep-link (?tab=...) straight to that specific
          tool, not a generic marketing description of the section. */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.9rem' }}>КАРТА ІНСТРУМЕНТІВ</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1.25rem' }}>
          {ECOSYSTEM_SECTIONS.map(section => (
            <div key={section.title}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
                <section.icon size={13} style={{ color: 'var(--text-dim)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', letterSpacing: '0.04em' }}>
                  {section.title}
                </span>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                {section.tools.map(tool => (
                  <Link key={tool.href} href={tool.href} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--cyan)' }}>
                    {tool.label}
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
