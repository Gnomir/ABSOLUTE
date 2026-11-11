'use client';

/**
 * ДОСТАТНІСТЬ — Classical Sufficiency Screen (ISS-089, рівень 4).
 *
 * Сторінка свідомо показує ВИМІРЮВАННЯ і ніколи вердикт. ISS-087/ISS-088
 * виміряли індекс-із-вердиктом (Entanglement Necessity Index) проти
 * спостережуваної складності на 238 інстанціях із відомим брутфорсом
 * оптимумом і не знайшли придатного зв'язку (|ρ| ≤ 0.18 pooled, 0.164
 * within-family, знак нестабільний). Тому тут немає жодного елемента, який
 * класифікує задачу як таку, що «потребує квантового» — є лише те, що
 * реально знайшли 300 випадкових спусків, і скільки це коштує в мілісекундах.
 *
 * WORK_DISCIPLINE Принцип 4: межі сервісу живуть у самому UI, не лише в
 * документації — `disclaimer` із відповіді рендериться на сторінці, а не
 * ховається в консолі.
 */

import { useState } from 'react';
import {
  AlertTriangle, Gauge, Loader2, Play, RotateCcw, Timer,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';
import {
  EXAMPLE_EASY_QUBO, MAX_RESTARTS, MAX_VARS, parseQuboMatrix,
} from '@/lib/qubo-matrix';
// Сервер відповідає англійською прозою; код поруч із кожним реченням дає
// українську версію без повторення умови, що його породила — див. шапку
// lib/sufficiency-text.ts.
import {
  basisUk, confidenceBasisUk, disclaimerUk, noteUk,
} from '@/lib/sufficiency-text';

// ─── Типи (точно за ScreenResponse у api/routes/sufficiency.py) ──────────────

interface ScreenResult {
  n_vars: number;
  restarts: number;
  seed: number;
  best_energy: number;
  best_solution: number[];
  hit_fraction: number;
  distinct_local_optima: number;
  deceptiveness: number;
  // ISS-101: null, коли жоден спуск не дійшов до доведеного оптимуму —
  // бюджет спроєктувати неможливо, і сервер віддає null, а не вигадане число.
  expected_restarts: number | null;
  restarts_for_99pct: number | null;
  ms_per_restart: number;
  projected_ms_for_99pct: number | null;
  hits: number;
  optimum_confidence: string;
  confidence_basis: string;
  confidence_code: string;
  elapsed_ms: number;
  summary: string;
  notes: string[];
  note_codes: string[];
  basis: string;
  disclaimer: string;
  disclaimer_id: string;
  validation: string;
  // ISS-101 — точний маршрут.
  is_exact: boolean;
  exact_ms: number | null;
  treewidth_upper_bound: number | null;
  sampling_ms: number;
}

/** Зелена / жовта / червона зона — та сама конвенція, що в LAB_INTEGRATION_GUIDE. */
function zoneOf(confidence: string): { color: string; dim: string; label: string } {
  if (confidence === 'strong') {
    return { color: 'var(--mint)', dim: 'var(--mint-dim)', label: 'ЗЕЛЕНА ЗОНА' };
  }
  if (confidence === 'moderate') {
    return { color: 'var(--amber)', dim: 'var(--amber-dim)', label: 'ЖОВТА ЗОНА' };
  }
  return { color: 'var(--red)', dim: 'var(--red-dim)', label: 'ЧЕРВОНА ЗОНА' };
}

// ─── Компонент ──────────────────────────────────────────────────────────────

export default function SufficiencyPage() {
  const [text, setText] = useState('');
  const [restarts, setRestarts] = useState(300);
  const [seed, setSeed] = useState(0);
  const [result, setResult] = useState<ScreenResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    const parsed = parseQuboMatrix(text);
    if ('error' in parsed) { setError(parsed.error); setResult(null); return; }

    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/sufficiency/screen', {
        matrix: parsed.matrix, restarts, seed,
      });
      setResult(r.data as ScreenResult);
    } catch (err) {
      setError(extractApiError(err, 'Не вдалося виконати скринінг достатності'));
    } finally {
      setLoading(false);
    }
  };

  const reset = () => { setText(''); setResult(null); setError(null); };

  const zone = result ? zoneOf(result.optimum_confidence) : null;

  return (
    <div style={{ padding: '1.5rem', maxWidth: '1100px' }}>
      {/* ─── Заголовок ─── */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: '0.75rem',
        marginBottom: '0.35rem', flexWrap: 'wrap',
      }}>
        <Gauge size={20} style={{ color: 'var(--cyan)' }} />
        <h1 style={{
          fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700,
          letterSpacing: '0.04em', margin: 0, color: 'var(--text-primary)',
        }}>
          ДОСТАТНІСТЬ КЛАСИЧНОГО ПОШУКУ
        </h1>
        <HelpLink />
      </div>

      <p style={{
        fontSize: '0.8rem', color: 'var(--text-secondary)',
        marginTop: 0, marginBottom: '1.25rem', lineHeight: 1.6, maxWidth: '72ch',
      }}>
        Скільки випадкових спусків 1-opt потрібно саме вашій задачі, перш ніж
        локальний пошук імовірно знайшов свій найкращий басейн — і скільки це
        коштує в мілісекундах. Сторінка віддає <strong>вимірювання, не вердикт</strong>:
        тут немає оцінки «потрібне квантове обладнання», бо таку оцінку не
        вдалося підтвердити вимірюванням (ISS-087/088).
      </p>

      {/* ─── Вхід ─── */}
      <div style={{
        background: 'var(--bg-panel)', border: '1px solid var(--border)',
        borderRadius: '4px', padding: '1rem', marginBottom: '1rem',
      }}>
        <label htmlFor="qubo" style={{
          display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.62rem',
          fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-dim)',
          marginBottom: '0.4rem',
        }}>
          МАТРИЦЯ QUBO — CSV АБО JSON (МАКС. {MAX_VARS}×{MAX_VARS})
        </label>
        <textarea
          id="qubo"
          value={text}
          onChange={e => setText(e.target.value)}
          rows={8}
          spellCheck={false}
          placeholder={'2,-1,-1\n-1,2,-1\n-1,-1,2\n\nабо  [[2,-1],[-1,2]]'}
          style={{
            width: '100%', fontFamily: 'var(--font-mono)', fontSize: '0.78rem',
            padding: '0.6rem', background: 'var(--bg-elevated)',
            border: '1px solid var(--border)', borderRadius: '3px',
            color: 'var(--text-primary)', resize: 'vertical',
          }}
        />

        <div style={{
          display: 'flex', gap: '1rem', alignItems: 'flex-end',
          flexWrap: 'wrap', marginTop: '0.75rem',
        }}>
          <div>
            <label htmlFor="restarts" style={{
              display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
              fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-dim)',
              marginBottom: '0.25rem',
            }}>
              СПУСКІВ
            </label>
            <input
              id="restarts" type="number" min={1} max={MAX_RESTARTS} value={restarts}
              onChange={e => setRestarts(Number(e.target.value))}
              style={{
                width: '7rem', fontFamily: 'var(--font-mono)', fontSize: '0.78rem',
                padding: '0.4rem 0.5rem', background: 'var(--bg-elevated)',
                border: '1px solid var(--border)', borderRadius: '3px',
                color: 'var(--text-primary)',
              }}
            />
          </div>
          <div>
            <label htmlFor="seed" style={{
              display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.58rem',
              fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-dim)',
              marginBottom: '0.25rem',
            }}>
              СІД
            </label>
            <input
              id="seed" type="number" min={0} value={seed}
              onChange={e => setSeed(Number(e.target.value))}
              style={{
                width: '7rem', fontFamily: 'var(--font-mono)', fontSize: '0.78rem',
                padding: '0.4rem 0.5rem', background: 'var(--bg-elevated)',
                border: '1px solid var(--border)', borderRadius: '3px',
                color: 'var(--text-primary)',
              }}
            />
          </div>

          <button
            onClick={run}
            disabled={loading}
            style={{
              display: 'inline-flex', alignItems: 'center', gap: '0.4rem',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
              letterSpacing: '0.06em', padding: '0.5rem 1rem',
              background: loading ? 'var(--bg-active)' : 'var(--cyan)',
              color: loading ? 'var(--text-dim)' : '#fff',
              border: 'none', borderRadius: '3px',
              cursor: loading ? 'default' : 'pointer',
            }}
          >
            {loading
              ? <><Loader2 size={13} className="spin" /> ВИМІРЮЮ…</>
              : <><Play size={13} /> ВИМІРЯТИ</>}
          </button>

          <button
            onClick={() => { setText(EXAMPLE_EASY_QUBO); setResult(null); setError(null); }}
            style={{
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
              letterSpacing: '0.06em', padding: '0.45rem 0.8rem',
              background: 'transparent', color: 'var(--cyan)',
              border: '1px solid var(--border)', borderRadius: '3px',
              cursor: 'pointer',
            }}
          >
            ПРИКЛАД
          </button>

          <button
            onClick={reset}
            style={{
              display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
              letterSpacing: '0.06em', padding: '0.45rem 0.8rem',
              background: 'transparent', color: 'var(--text-dim)',
              border: '1px solid var(--border)', borderRadius: '3px',
              cursor: 'pointer',
            }}
          >
            <RotateCcw size={12} /> ОЧИСТИТИ
          </button>
        </div>

        <p style={{
          fontSize: '0.68rem', color: 'var(--text-dim)',
          margin: '0.6rem 0 0', lineHeight: 1.5,
        }}>
          300 спусків — саме та кількість, на якій калібрувались усі опубліковані
          числа. Змінивши її, ви зміните роздільну здатність частки попадань, а
          з нею й мітку довіри.
        </p>
      </div>

      {/* ─── Помилка ─── */}
      {error && (
        <div style={{
          display: 'flex', gap: '0.5rem', alignItems: 'flex-start',
          background: 'var(--red-dim)', border: '1px solid var(--red)',
          borderRadius: '4px', padding: '0.7rem 0.9rem', marginBottom: '1rem',
        }}>
          <AlertTriangle size={15} style={{ color: 'var(--red)', flexShrink: 0, marginTop: '1px' }} />
          <span style={{ fontSize: '0.78rem', color: 'var(--text-primary)' }}>{error}</span>
        </div>
      )}

      {/* ─── Результат ─── */}
      {result && zone && (
        <div style={{
          background: 'var(--bg-panel)', border: '1px solid var(--border)',
          borderRadius: '4px', padding: '1rem',
        }}>
          {/* мітка зони */}
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: '0.4rem',
            background: zone.dim, border: `1px solid ${zone.color}`,
            borderRadius: '3px', padding: '0.3rem 0.7rem', marginBottom: '0.9rem',
          }}>
            <span style={{
              fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
              letterSpacing: '0.08em', color: zone.color,
            }}>
              {result.is_exact
                ? `ДОВЕДЕНИЙ ОПТИМУМ · ПЕРЕБРАНО ВСІ 2^${result.n_vars} НАБОРІВ`
                : `${zone.label} · ДОВІРА ДО ОПТИМУМУ: ${result.optimum_confidence.toUpperCase()}`}
            </span>
          </div>

          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
            gap: '0.75rem', marginBottom: '1rem',
          }}>
            <Metric label={result.is_exact ? 'ДОВЕДЕНИЙ ОПТИМУМ' : 'НАЙКРАЩА ЕНЕРГІЯ (ЗНАЙДЕНА)'}
                    value={result.best_energy.toFixed(6)} />
            <Metric label="ДОСЯГНУТО СПУСКАМИ"
                    value={`${(result.hit_fraction * 100).toFixed(1)}%`} />
            <Metric label="РІЗНИХ ЛОКАЛЬНИХ ОПТИМУМІВ"
                    value={`${result.distinct_local_optima} / ${result.restarts}`} />
            <Metric label="ОМАНЛИВІСТЬ" value={result.deceptiveness.toFixed(6)} />
            <Metric label="СПУСКІВ НА 99%"
                    value={result.restarts_for_99pct === null
                      ? '—' : String(result.restarts_for_99pct)} />
            <Metric label="ЧАС НА 99% (ТУТ)"
                    value={result.projected_ms_for_99pct === null
                      ? '—' : `${result.projected_ms_for_99pct.toFixed(1)} мс`}
                    icon={<Timer size={11} />} />
            <Metric label="ЗМІННИХ" value={String(result.n_vars)} />
            <Metric label="МС / СПУСК" value={result.ms_per_restart.toFixed(4)} />
            {result.is_exact && result.exact_ms !== null && (
              <Metric label="ДОВЕДЕНО ЗА"
                      value={`${result.exact_ms.toFixed(1)} мс`}
                      icon={<Timer size={11} />} />
            )}
            {result.treewidth_upper_bound !== null && (
              <Metric label="TREEWIDTH ≤"
                      value={String(result.treewidth_upper_bound)} />
            )}
          </div>

          <div style={{
            fontSize: '0.74rem', color: 'var(--text-secondary)',
            lineHeight: 1.6, marginBottom: '0.8rem',
          }}>
            <strong style={{ color: 'var(--text-primary)' }}>Чому саме така мітка: </strong>
            {confidenceBasisUk(result.confidence_code, result, result.confidence_basis)}
          </div>

          {result.notes.map((note, i) => (
            <div key={i} style={{
              display: 'flex', gap: '0.5rem', alignItems: 'flex-start',
              background: 'var(--amber-dim)', border: '1px solid var(--amber)',
              borderRadius: '3px', padding: '0.6rem 0.8rem', marginBottom: '0.6rem',
            }}>
              <AlertTriangle size={14} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '1px' }} />
              <span style={{ fontSize: '0.74rem', color: 'var(--text-primary)', lineHeight: 1.55 }}>
                {noteUk(result.note_codes[i], result, note)}
              </span>
            </div>
          ))}

          {/* Принцип 4: межі сервісу — у самому UI, не лише в документації. */}
          <div style={{
            borderTop: '1px solid var(--border-dim)', paddingTop: '0.8rem',
            marginTop: '0.4rem',
          }}>
            <p style={{
              fontSize: '0.7rem', color: 'var(--text-dim)',
              margin: '0 0 0.5rem', lineHeight: 1.55,
            }}>
              {disclaimerUk(result.disclaimer_id, result.disclaimer)}
            </p>
            <p style={{
              fontSize: '0.68rem', color: 'var(--text-dim)',
              margin: 0, lineHeight: 1.55, fontFamily: 'var(--font-mono)',
            }}>
              {basisUk(result, result.seed)}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value, icon }: {
  label: string; value: string; icon?: React.ReactNode;
}) {
  return (
    <div style={{
      background: 'var(--bg-elevated)', border: '1px solid var(--border-dim)',
      borderRadius: '3px', padding: '0.6rem 0.7rem',
    }}>
      <div style={{
        display: 'flex', alignItems: 'center', gap: '0.25rem',
        fontFamily: 'var(--font-mono)', fontSize: '0.55rem', fontWeight: 700,
        letterSpacing: '0.07em', color: 'var(--text-dim)', marginBottom: '0.3rem',
      }}>
        {icon}{label}
      </div>
      <div style={{
        fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700,
        color: 'var(--text-primary)',
      }}>
        {value}
      </div>
    </div>
  );
}
