'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Activity, Atom, Beaker, Building2, CheckCircle2, ChevronDown, ChevronRight,
  ChevronUp, Clock, Dna, ExternalLink, FlaskConical, Key, Loader2, Mail,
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

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

// ─── Sub-components ──────────────────────────────────────────────────────────

function StatCard({ label, value, icon: Icon, highlight }: {
  label: string; value: string; icon: typeof Activity; highlight?: boolean;
}) {
  return (
    <div style={{ background: 'var(--bg-void)', border: `1px solid ${highlight ? 'var(--mint)' : 'var(--border)'}`, padding: '0.85rem 1rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.3rem' }}>
        <Icon size={12} style={{ color: highlight ? 'var(--mint)' : 'var(--text-dim)' }} />
        <span className="section-label">{label}</span>
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.3rem', fontWeight: 700, color: highlight ? 'var(--mint)' : 'var(--text-primary)', lineHeight: 1.2 }}>
        {value}
      </p>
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

function InfoCard({ icon: Icon, title, children }: { icon: typeof FlaskConical; title: string; children: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.9rem 1rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
        <Icon size={14} style={{ color: 'var(--cyan)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>{title}</span>
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
        {children}
      </p>
    </div>
  );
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

  useEffect(() => {
    apiClient.get('/billing/credits/balance')
      .then(res => setBalance(res.data))
      .catch(() => setBalance({ balance: 0, estimated_calls_remaining: 0, low_balance_warning: false }))
      .finally(() => setLoadingBalance(false));
  }, []);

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

  const verifiedPct = historyManager.summary && historyManager.summary.total > 0
    ? Math.round((historyManager.summary.verified / historyManager.summary.total) * 100)
    : null;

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

      {/* Account statistics — license tier/status, sessions, organization */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <Key size={13} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">СТАТИСТИКА АКАУНТА</span>
        </div>
        {loadingAccount ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.75rem 0' }}>
            <Loader2 size={13} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</span>
          </div>
        ) : licenseError ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
              Ліцензійний ключ не прив&apos;язано — статистика використання недоступна.
            </span>
            <Link href="/settings?tab=api" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', display: 'inline-flex', alignItems: 'center', gap: '0.3rem' }}>
              Додати ключ у налаштуваннях <ChevronRight size={11} />
            </Link>
          </div>
        ) : (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.75rem' }}>
              <StatCard
                label="ТАРИФ"
                value={license ? (TIER_LABEL[license.tier] || license.tier.toUpperCase()) : '—'}
                icon={Key}
                highlight
              />
              <StatCard
                label="СТАТУС ЛІЦЕНЗІЇ"
                value={license ? (license.status === 'active' ? 'АКТИВНА' : license.status.toUpperCase()) : '—'}
                icon={ShieldCheck}
                highlight={license?.status === 'active'}
              />
              <StatCard
                label="ДІЄ ДО"
                value={license ? `${daysUntil(license.expires_at)}д` : '—'}
                icon={Clock}
                highlight={license ? daysUntil(license.expires_at) > 60 : false}
              />
              <StatCard
                label="ВСЬОГО ВАЛІДАЦІЙ"
                value={license ? license.validation_count.toLocaleString() : '—'}
                icon={Activity}
              />
              <StatCard
                label="АКТИВНІ СЕСІЇ"
                value={sessionCount !== null ? String(sessionCount) : '—'}
                icon={Users}
              />
              <StatCard
                label="ОРГАНІЗАЦІЯ"
                value={profile?.company || profile?.full_name || 'НЕ ВКАЗАНО'}
                icon={Building2}
              />
            </div>
            <div style={{ display: 'flex', gap: '1rem', marginTop: '0.75rem', paddingTop: '0.6rem', borderTop: '1px solid var(--border)' }}>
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
          </>
        )}
      </div>

      {/* K-307: license detail, expanded in-place -- was a separate
          /license page linked from the main sidebar menu. LicensePanel
          renders its own bordered sub-panels, so no extra wrapper here. */}
      {licenseExpanded && <LicensePanel />}

      {/* Stat cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem' }}>
        <StatCard label="ВСЬОГО ОПЕРАЦІЙ" value={String(historyManager.summary?.total ?? 0)} icon={Activity} />
        <StatCard label="ПІДТВЕРДЖЕНО" value={verifiedPct !== null ? `${verifiedPct}%` : '—'} icon={CheckCircle2} highlight={!!verifiedPct && verifiedPct >= 90} />
        <StatCard
          label="ЗАЛИШИЛОСЬ ОПЕРАЦІЙ"
          value={loadingBalance ? '…' : fmtNum(balance?.balance ?? 0)}
          icon={Zap}
          highlight={!balance?.low_balance_warning}
        />
        <StatCard
          label="ОСТАННЯ АКТИВНІСТЬ"
          value={historyManager.summary?.last_computed_at ? fmtDateTime(historyManager.summary.last_computed_at) : 'Ще немає'}
          icon={Clock}
        />
      </div>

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

      {/* K-307: HistoryPanel renders its own bordered sub-panels. */}
      {historyExpanded && <HistoryPanel />}

      {/* Довідка */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.75rem' }}>ДОВІДКА — ЩО МИ РОБИМО</div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: '0.75rem', marginBottom: '1rem' }}>
          <InfoCard icon={FlaskConical} title="Скринінг сполук">
            Перевіряємо тисячі-мільйони хімічних сполук на здатність зв&apos;язуватись з обраним білком-мішенню
            і одразу відсіюємо токсичні або нестабільні варіанти.
          </InfoCard>
          <InfoCard icon={Beaker} title="ADMET-аналіз">
            Прогнозуємо, як речовина поводиться в організмі: всмоктування, розподіл, метаболізм,
            виведення та токсичність.
          </InfoCard>
          <InfoCard icon={Dna} title="Згортання білка">
            Отримуємо 3D-структуру білка та оцінку впевненості прогнозу — дані з AlphaFold,
            збагачені нашим верифікаційним шаром.
          </InfoCard>
          <InfoCard icon={Atom} title="Квантова хімія (VQE)">
            Рахуємо енергію основного стану молекули — базові фізичні властивості речовини.
          </InfoCard>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
          <Link href="/assistant" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.04em' }}>
            <MessageSquare size={12} /> Запитати AI-помічника <ChevronRight size={11} />
          </Link>
          <a href="mailto:contracts@realityforge.ai" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.04em', marginLeft: 'auto' }}>
            <Mail size={12} /> Написати підтримці
          </a>
        </div>
      </div>
    </div>
  );
}
