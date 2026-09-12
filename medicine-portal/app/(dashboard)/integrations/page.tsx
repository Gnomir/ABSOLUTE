'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  Beaker, Check, Copy, ExternalLink, FlaskConical, Search, Terminal, Wrench,
} from 'lucide-react';
import Link from 'next/link';
import apiClient from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';

// ─── Types (matching GET /developer/marketplace exactly, api/routes/developer.py:790) ───

interface MarketplaceItem {
  id: string;
  name: string;
  category: string;
  description: string;
  install_cmd: string;
  status: string;
  tests_count: number;
  tags: string[];
}

interface MarketplaceResponse {
  categories: string[];
  items: MarketplaceItem[];
  total: number;
}

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

const CATEGORY_ICON: Record<string, React.ElementType> = {
  'SDK': FlaskConical,
  'Lab Integration': Beaker,
  'Tool': Wrench,
};

const CATEGORY_LABEL: Record<string, string> = {
  'all': 'ВСІ',
  'SDK': 'SDK',
  'Lab Integration': 'ЛАБОРАТОРНІ ІНТЕГРАЦІЇ',
  'Tool': 'ІНСТРУМЕНТИ',
};

export default function IntegrationsPage() {
  const [data, setData] = useState<MarketplaceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState('all');
  const [search, setSearch] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await apiClient.get('/developer/marketplace', {
        params: { category: category === 'all' ? undefined : category, search: search || undefined },
      });
      setData(r.data);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [category, search]);

  useEffect(() => {
    const t = setTimeout(load, 200); // debounce search
    return () => clearTimeout(t);
  }, [load]);

  async function copyCmd(id: string, cmd: string) {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch { /* clipboard unavailable — ignore */ }
  }

  const labCount = data?.items.filter(i => i.category === 'Lab Integration').length ?? null;
  const sdkCount = data?.items.filter(i => i.category === 'SDK').length ?? null;
  const toolCount = data?.items.filter(i => i.category === 'Tool').length ?? null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            ІНТЕГРАЦІЇ
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="integrations" />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Уже працюєте в Schrödinger, KNIME, Excel чи Jupyter? Не потрібно нікуди переходити —
          підключіть AQOE прямо у звичний інструмент. Нижче — повний каталог SDK, лабораторних плагінів та утиліт.
        </p>
        <Link href="/integrations/cli" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.6rem', padding: '0.45rem 0.8rem', background: 'var(--mint)', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, textDecoration: 'none', width: 'fit-content' }}>
          <Terminal size={12} /> ПОВНА ДОВІДКА: AQOE CLI, ЛАБОРАТОРНІ ІНТЕГРАЦІЇ ТА MCP
        </Link>
      </div>

      {/* Category summary */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem' }}>
        {[
          { label: 'ЛАБОРАТОРНІ ПЛАГІНИ', value: labCount },
          { label: 'SDK (МОВИ ПРОГРАМУВАННЯ)', value: sdkCount },
          { label: 'ІНСТРУМЕНТИ', value: toolCount },
          { label: 'ВСЬОГО', value: data?.total ?? null },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>{s.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              {s.value ?? '…'}
            </div>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem', flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ position: 'relative', flex: 1, minWidth: '200px' }}>
            <Search size={13} style={{ position: 'absolute', left: '0.6rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Пошук: назва, тег, опис (напр. «excel», «docking», «hts»)…"
              style={{
                width: '100%', background: 'var(--bg-panel)', border: '1px solid var(--border)',
                color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem',
                padding: '0.5rem 0.75rem 0.5rem 2rem', outline: 'none', boxSizing: 'border-box',
              }}
            />
          </div>
          <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
            {['all', 'SDK', 'Lab Integration', 'Tool'].map(c => (
              <button
                key={c}
                onClick={() => setCategory(c)}
                style={{
                  padding: '0.4rem 0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', letterSpacing: '0.04em',
                  background: category === c ? 'var(--mint)' : 'transparent',
                  color: category === c ? 'var(--bg-void)' : 'var(--text-dim)',
                  border: `1px solid ${category === c ? 'var(--mint)' : 'var(--border)'}`,
                  cursor: 'pointer', fontWeight: 600,
                }}
              >
                {CATEGORY_LABEL[c] ?? c.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div style={{ padding: '1.5rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</div>
        ) : !data || data.items.length === 0 ? (
          <div style={{ padding: '1.5rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
            Нічого не знайдено за цим фільтром
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '0.75rem' }}>
            {data.items.map(item => {
              const Icon = CATEGORY_ICON[item.category] ?? Wrench;
              return (
                <div key={item.id} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
                    <Icon size={14} style={{ color: 'var(--cyan)', flexShrink: 0, marginTop: '0.15rem' }} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{item.name}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.05em' }}>{item.category.toUpperCase()}</div>
                    </div>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--mint)', flexShrink: 0, whiteSpace: 'nowrap' }}>
                      {item.tests_count} тестів
                    </span>
                  </div>

                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', lineHeight: 1.5, margin: 0, flex: 1 }}>
                    {item.description}
                  </p>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                    {item.tags.map(t => (
                      <span key={t} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', border: '1px solid var(--border-dim)', padding: '0.1rem 0.35rem' }}>
                        {t}
                      </span>
                    ))}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'var(--bg-panel)', border: '1px solid var(--border-dim)', padding: '0.4rem 0.5rem' }}>
                    <code style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', overflowX: 'auto', whiteSpace: 'nowrap' }}>
                      {item.install_cmd}
                    </code>
                    <button
                      onClick={() => copyCmd(item.id, item.install_cmd)}
                      title="Скопіювати"
                      aria-label={copiedId === item.id ? 'Скопійовано' : `Скопіювати команду встановлення для ${item.name}`}
                      style={{ background: 'transparent', border: 'none', color: copiedId === item.id ? 'var(--mint)' : 'var(--text-dim)', cursor: 'pointer', flexShrink: 0 }}
                    >
                      {copiedId === item.id ? <Check size={12} /> : <Copy size={12} />}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div style={{ ...panelStyle, display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
        <ExternalLink size={14} style={{ color: 'var(--text-dim)', flexShrink: 0 }} />
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Кожна з {labCount ?? '…'} лабораторних інтеграцій — це легкий overlay поверх звичного середовища, а не заміна.
          Жодна ще не перевірена наживо проти реального стороннього інстансу — чесно позначено як межа поточної зрілості.
          Для встановлення API-ключа й ліміту використання — сторінка «РОЗРОБНИКАМ».
        </p>
      </div>
    </div>
  );
}
