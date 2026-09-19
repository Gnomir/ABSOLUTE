'use client';

import { useState } from 'react';
import {
  Beaker, ChevronDown, ChevronUp, Clock, Dna, FlaskConical,
  History as HistoryIcon, Loader2, ShieldCheck, Star, Trash2,
} from 'lucide-react';
import { useHistory, type HistoryItem } from '@/hooks/useHistory';
import { HelpLink } from '@/components/HelpLink';

// ─── Config ─────────────────────────────────────────────────────────────────
// The only modules anything in this portal (or a connected MCP agent) ever
// actually writes to today — see api/routes/pharma.py::_persist_pharma_history,
// api/routes/pharma_chem.py, api/routes/chemistry.py::_persist_chemistry_history,
// api/routes/genomics_pipeline.py::_persist_genomics_history (K-324, 19.09.2026).

const MODULES = [
  { id: 'pharma', label: 'СКРИНІНГ ТА ADMET', icon: FlaskConical },
  { id: 'chemistry', label: 'ХІМІЯ', icon: Beaker },
  { id: 'pharma_chem', label: 'ПОШУК СПОЛУК', icon: HistoryIcon },
  { id: 'genomics', label: 'ГЕНОМІКА', icon: Dna },
] as const;

type ModuleId = typeof MODULES[number]['id'];

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

function fmtDateTime(iso: string) {
  return new Date(iso).toLocaleString('uk-UA', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

function HistoryRow({ item, onStar, onDelete }: {
  item: HistoryItem;
  onStar: (id: string) => void;
  onDelete: (id: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [deleting, setDeleting] = useState(false);

  async function handleDelete() {
    if (!confirm(`Видалити запис "${item.label ?? item.operation}"? Цю дію не можна скасувати.`)) return;
    setDeleting(true);
    await onDelete(item.id);
  }

  return (
    <div style={{ borderBottom: '1px solid var(--border-dim, var(--border))' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', padding: '0.6rem 0.3rem', flexWrap: 'wrap' }}>
        <button
          onClick={() => setExpanded(e => !e)}
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'transparent', border: 'none', cursor: 'pointer', padding: 0, flex: 1, minWidth: '200px', textAlign: 'left' }}
        >
          {expanded ? <ChevronUp size={13} style={{ color: 'var(--text-dim)', flexShrink: 0 }} /> : <ChevronDown size={13} style={{ color: 'var(--text-dim)', flexShrink: 0 }} />}
          <div style={{ minWidth: 0 }}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)' }}>
              {item.operation}{item.label ? ` — ${item.label}` : ''}
            </div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
              {fmtDateTime(item.created_at)}
              {item.engine ? ` · ${item.engine}` : ''}
              {item.qubits ? ` · ${item.qubits} кубітів` : ''}
              {item.compute_ms != null ? ` · ${item.compute_ms.toFixed(1)} мс` : ''}
            </div>
          </div>
        </button>
        {item.verified && (
          <div title="Підтверджено математичним сертифікатом">
            <ShieldCheck size={14} style={{ color: 'var(--mint)' }} />
          </div>
        )}
        <button
          onClick={() => onStar(item.id)}
          title={item.starred ? 'Прибрати зірочку' : 'Позначити зірочкою'}
          style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: '0.2rem', display: 'flex' }}
        >
          <Star size={14} style={{ color: item.starred ? 'var(--amber)' : 'var(--text-dim)', fill: item.starred ? 'var(--amber)' : 'none' }} />
        </button>
        <button
          onClick={handleDelete}
          disabled={deleting}
          title="Видалити запис"
          style={{ background: 'transparent', border: 'none', cursor: deleting ? 'not-allowed' : 'pointer', padding: '0.2rem', display: 'flex', opacity: deleting ? 0.5 : 1 }}
        >
          {deleting ? <Loader2 size={14} style={{ color: 'var(--text-dim)' }} /> : <Trash2 size={14} style={{ color: 'var(--text-dim)' }} />}
        </button>
      </div>
      {expanded && (
        <div style={{ padding: '0 0.3rem 0.75rem 1.9rem' }}>
          {item.result_summary && Object.keys(item.result_summary).length > 0 ? (
            <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem', display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>ЩО БУЛО ЗРОБЛЕНО (короткий підсумок результату)</div>
              {Object.entries(item.result_summary).map(([k, v]) => (
                <div key={k} style={{ display: 'flex', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                  <span style={{ color: 'var(--text-dim)', minWidth: '160px' }}>{k}</span>
                  <span style={{ color: 'var(--text-primary)', wordBreak: 'break-word' }}>
                    {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
              Деталей результату немає
            </div>
          )}
          {item.cert_id && (
            <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--mint)' }}>
              Сертифікат: {item.cert_id}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// K-313: a scientist needs to verify a displayed usage count is real, not
// invented -- the dashboard's per-tool usage widget can deep-link straight
// here with a module + operation filter pre-selected (a "×"-clearable
// chip below shows which filter is active and lets them go back to the
// full unfiltered module list).
export interface HistoryPanelProps {
  initialModule?: ModuleId;
  initialOperations?: string[];
  initialFilterLabel?: string;
  // The exact count already shown on the dashboard tile the scientist
  // clicked — /history/summary (module-wide) doesn't know about the
  // operation filter, so without this the stat card above the list
  // would show a bigger, unrelated module-wide total instead of
  // confirming the number they came here to verify.
  initialFilterTotal?: number;
  // K-331 (20.09.2026, audit/findings/K.md): app/(dashboard)/layout.tsx
  // already renders its own "ІСТОРІЯ ДІЙ" page header for the /history
  // route (its pageTitles map) -- this component's own header block
  // below duplicated it verbatim, stacking two near-identical headers
  // on the dedicated page. The КАБІНЕТ (/) embedding has no such
  // duplication (its own outer header says "КАБІНЕТ"), so this only
  // hides the inner header when the standalone page explicitly asks --
  // K-313's inline click-through evidence view in the cabinet is
  // untouched.
  hideOwnHeader?: boolean;
}

export function HistoryPanel({ initialModule, initialOperations, initialFilterLabel, initialFilterTotal, hideOwnHeader }: HistoryPanelProps = {}) {
  const [activeModule, setActiveModule] = useState<ModuleId>(initialModule ?? 'pharma');
  const [starredOnly, setStarredOnly] = useState(false);
  const [operationsFilter, setOperationsFilter] = useState<string[] | undefined>(initialOperations);
  const history = useHistory(activeModule, operationsFilter);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {!hideOwnHeader && (
        <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
            <HistoryIcon size={16} style={{ color: 'var(--mint)' }} />
            <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ІСТОРІЯ ДІЙ</h1>
            <span style={{ marginLeft: 'auto' }}>
              <HelpLink anchor="history" />
            </span>
          </div>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
            Усі обчислення, виконані під вашим обліковим записом — з сайту напряму або через AI-агента (MCP), підключеного вашим особистим ключем з розділу РОЗРОБНИКАМ. Двигун, кількість кубітів, час обчислення та короткий підсумок результату — для кожного запису.
          </p>
        </div>
      )}

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
        {MODULES.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => { setActiveModule(id); setOperationsFilter(undefined); }} style={{
            padding: '0.55rem 1rem', background: 'transparent',
            border: 'none', borderBottom: activeModule === id ? '2px solid var(--cyan)' : '2px solid transparent',
            color: activeModule === id ? 'var(--cyan)' : 'var(--text-dim)',
            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
            letterSpacing: '0.04em', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem',
          }}>
            <Icon size={13} /> {label}
          </button>
        ))}
      </div>

      {operationsFilter && operationsFilter.length > 0 && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
          <span>Фільтр: <strong style={{ color: 'var(--text-primary)' }}>{initialFilterLabel ?? operationsFilter.join(', ')}</strong> — саме ці записи склали показаний рахунок</span>
          <button
            onClick={() => setOperationsFilter(undefined)}
            style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', padding: '0.1rem 0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}
          >
            × прибрати фільтр
          </button>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
        {[
          {
            label: 'ВСЬОГО ЗАПИСІВ',
            // When a filter came from the dashboard tile, show that
            // exact number instead of the unrelated module-wide total.
            value: operationsFilter && initialFilterTotal !== undefined
              ? String(initialFilterTotal)
              : String(history.summary?.total ?? 0),
          },
          { label: 'ПІДТВЕРДЖЕНО', value: String(history.summary?.verified ?? 0) },
          { label: 'ЗІ ЗІРОЧКОЮ', value: String(history.summary?.starred ?? 0) },
          { label: 'ОСТАННЯ ДІЯ', value: history.summary?.last_computed_at ? fmtDateTime(history.summary.last_computed_at) : 'Ще немає' },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.85rem' }}>
            <div className="section-label" style={{ fontSize: '0.52rem', marginBottom: '0.25rem' }}>{s.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
          </div>
        ))}
      </div>

      {operationsFilter && initialFilterTotal !== undefined && initialFilterTotal > history.items.length && (
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', margin: 0 }}>
          Показано {history.items.length} найновіших з {initialFilterTotal} — решта в базі, поза цим списком.
        </p>
      )}

      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.6rem' }}>
          <div className="section-label">ЗАПИСИ</div>
          <label style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={starredOnly}
              onChange={e => { setStarredOnly(e.target.checked); history.fetchHistory(e.target.checked); }}
            />
            ЛИШЕ ЗІ ЗІРОЧКОЮ
          </label>
        </div>

        {history.loading ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '1.5rem 0', justifyContent: 'center' }}>
            <Loader2 size={13} style={{ color: 'var(--cyan)' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</span>
          </div>
        ) : history.items.length === 0 ? (
          <div style={{ padding: '1.5rem 0', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
            <Clock size={20} style={{ marginBottom: '0.5rem', opacity: 0.5 }} />
            <div>Ще немає жодного запису для цього модуля</div>
          </div>
        ) : (
          <div>
            {history.items.map(item => (
              <HistoryRow
                key={item.id}
                item={item}
                onStar={history.toggleStar}
                onDelete={history.remove}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
