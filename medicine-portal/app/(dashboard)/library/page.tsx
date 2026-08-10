'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Award, CheckCircle2, Columns3, Loader2, Search, Sparkles, Trash2, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { MoleculeStructure } from '@/components/MoleculeStructure';

// ─── Types (matching api/routes/pharma_library.py response shapes exactly) ───

interface LibraryCompound {
  id: number;
  library_id: string;
  name: string;
  smiles: string | null;
  formula: string | null;
  mw: number | null;
  logp: number | null;
  hbd: number | null;
  hba: number | null;
  rotatable_bonds: number | null;
  tpsa: number | null;
  source: string | null;
  notes: string | null;
  lipinski_pass: boolean | null;
  created_at: string | null;
}

interface LibraryStats {
  total_compounds: number;
  total_libraries: number;
  lipinski_pass_count: number;
  avg_mw: number;
  avg_logp: number;
  libraries: Array<{ library_id: string; count: number; created_at: string | null }>;
}

interface SimilarResult {
  compound_id: number;
  name: string;
  smiles: string | null;
  mw: number | null;
  logp: number | null;
  similarity: number;
  angular_distance: number;
}

// ADMET fields actually used in the comparison table — matches
// api/routes/pharma.py::predict_admet's per-compound result dict.
interface CompareAdmet {
  bbb_class: string;
  bbb_class_source: 'ml' | 'rule';
  herg_risk: string;
  ames_mutagenicity_risk: string;
  hepatotoxicity_risk: string;
  overall_drug_likeness: number;
  sa_score: number | null;
  verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
}

// EU AI Act Article 9 certificate — proof of determinism, not a prediction.
// Matches api/routes/pharma.py::_issue_pharma_certificate's return shape.
interface EuAiActCert {
  certificate_id: string;
  issued_at: string;
  domain: string;
  risk_level: string;
  overall_score: number;
  immutable_hash: string;
}

const RISK_COLOR: Record<string, string> = {
  LOW: 'var(--mint)', MEDIUM: 'var(--amber)', HIGH: 'var(--red)',
};
const VERDICT_COLOR: Record<string, string> = {
  PROMISING: 'var(--mint)', BORDERLINE: 'var(--amber)', POOR: 'var(--red)',
};

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.8rem',
  padding: '0.5rem 0.75rem',
  outline: 'none',
  boxSizing: 'border-box',
};

const PAGE_SIZE = 20;

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function LibraryPage() {
  const [stats, setStats] = useState<LibraryStats | null>(null);
  const [loadingStats, setLoadingStats] = useState(true);

  const [items, setItems] = useState<LibraryCompound[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState('');
  const [lipinskiOnly, setLipinskiOnly] = useState(false);
  const [loadingList, setLoadingList] = useState(true);

  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [similarFor, setSimilarFor] = useState<LibraryCompound | null>(null);
  const [similarResults, setSimilarResults] = useState<SimilarResult[] | null>(null);
  const [similarLoading, setSimilarLoading] = useState(false);

  // Compound comparison — the SAR-table workflow: pick 2-6 compounds,
  // see structures + ADMET side by side. Previously the site had no way
  // to look at more than one compound at once anywhere.
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [compareData, setCompareData] = useState<Record<number, CompareAdmet>>({});
  const [compareCertify, setCompareCertify] = useState(false);
  const [compareCert, setCompareCert] = useState<EuAiActCert | null>(null);
  const MAX_COMPARE = 6;

  function toggleSelected(id: number) {
    setSelected(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else if (next.size < MAX_COMPARE) next.add(id);
      return next;
    });
  }

  async function runCompare() {
    const compounds = items.filter(c => selected.has(c.id));
    if (compounds.length < 2) return;
    setCompareOpen(true);
    setCompareLoading(true);
    setCompareError(null);
    setCompareCert(null);
    try {
      const r = await apiClient.post('/pharma/admet', {
        compounds: compounds.map(c => ({
          id: String(c.id),
          smiles: c.smiles ?? undefined,
          molecular_weight: c.mw ?? 0,
          logp: c.logp ?? 0,
          hbd: c.hbd ?? 0,
          hba: c.hba ?? 0,
          rotatable_bonds: c.rotatable_bonds ?? 0,
        })),
        certify: compareCertify,
      });
      const byId: Record<number, CompareAdmet> = {};
      for (const row of r.data.results as (CompareAdmet & { id: string })[]) {
        byId[Number(row.id)] = row;
      }
      setCompareData(byId);
      setCompareCert(r.data.eu_ai_act_cert ?? null);
    } catch (err: unknown) {
      setCompareError(extractApiError(err, 'Не вдалося порівняти сполуки'));
    } finally {
      setCompareLoading(false);
    }
  }

  const loadStats = useCallback(async () => {
    setLoadingStats(true);
    try {
      const r = await apiClient.get('/pharma/library/stats');
      setStats(r.data);
    } catch {
      setStats(null);
    } finally {
      setLoadingStats(false);
    }
  }, []);

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      const r = await apiClient.get('/pharma/library', {
        params: { limit: PAGE_SIZE, offset, search: search || undefined, lipinski_only: lipinskiOnly || undefined },
      });
      setItems(r.data.items ?? []);
      setTotal(r.data.total ?? 0);
    } catch {
      setItems([]);
      setTotal(0);
    } finally {
      setLoadingList(false);
    }
  }, [offset, search, lipinskiOnly]);

  useEffect(() => { loadStats(); }, [loadStats]);
  useEffect(() => { loadList(); }, [loadList]);

  async function handleUpload(file: File) {
    setUploading(true);
    setUploadMsg(null);
    const formData = new FormData();
    formData.append('file', file);
    try {
      const r = await apiClient.post('/pharma/library/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadMsg(`✓ Завантажено ${r.data.inserted} сполук з ${r.data.filename}`);
      setOffset(0);
      loadStats();
      loadList();
    } catch (err: unknown) {
      setUploadMsg(`Помилка: ${extractApiError(err, 'не вдалось завантажити файл')}`);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  }

  async function handleDelete(id: number) {
    try {
      await apiClient.delete(`/pharma/library/${id}`);
      loadStats();
      loadList();
      if (similarFor?.id === id) { setSimilarFor(null); setSimilarResults(null); }
    } catch { /* ignore */ }
  }

  async function handleFindSimilar(compound: LibraryCompound) {
    setSimilarFor(compound);
    setSimilarResults(null);
    setSimilarLoading(true);
    try {
      const r = await apiClient.post('/pharma/library/similar', { compound_id: compound.id, top_k: 8 });
      setSimilarResults(r.data.results ?? []);
    } catch {
      setSimilarResults([]);
    } finally {
      setSimilarLoading(false);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0, marginBottom: '0.4rem' }}>
          МОЯ БІБЛІОТЕКА
        </h1>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Завантажте власний набір сполук (CSV/TSV, колонки <code>name</code> та <code>smiles</code> обов&apos;язкові) —
          і повертайтесь до нього між сесіями: шукайте, фільтруйте, знаходьте схожі.
        </p>
      </div>

      {/* Stats */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem' }}>
        {[
          { label: 'ВСЬОГО СПОЛУК', value: loadingStats ? '…' : String(stats?.total_compounds ?? 0) },
          { label: 'БІБЛІОТЕК', value: loadingStats ? '…' : String(stats?.total_libraries ?? 0) },
          { label: 'ВІДПОВІДАЮТЬ LIPINSKI', value: loadingStats ? '…' : String(stats?.lipinski_pass_count ?? 0) },
          { label: 'СЕРЕДНЯ МАСА', value: loadingStats ? '…' : `${stats?.avg_mw ?? 0} г/моль` },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>{s.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
          </div>
        ))}
      </div>

      {/* Upload */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.6rem' }}>ЗАВАНТАЖИТИ CSV/TSV</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.tsv,.txt"
            onChange={e => { const f = e.target.files?.[0]; if (f) handleUpload(f); }}
            disabled={uploading}
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-secondary)' }}
          />
          {uploading && <Loader2 size={14} style={{ color: 'var(--cyan)' }} />}
        </div>
        {uploadMsg && (
          <div style={{
            marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem',
            color: uploadMsg.startsWith('Помилка') ? 'var(--red)' : 'var(--mint)',
          }}>
            {uploadMsg}
          </div>
        )}
        <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
          Обов&apos;язкові колонки: name, smiles. Опційно: formula, mw, logp, hbd, hba, rotatable_bonds, tpsa, source, notes. До 10 000 рядків.
        </div>
      </div>

      {/* Search + list */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
          <div style={{ position: 'relative', flex: 1, minWidth: '200px' }}>
            <Search size={13} style={{ position: 'absolute', left: '0.6rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
            <input
              value={search}
              onChange={e => { setSearch(e.target.value); setOffset(0); }}
              placeholder="Пошук за назвою або SMILES…"
              style={{ ...inputStyle, paddingLeft: '2rem' }}
            />
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={lipinskiOnly} onChange={e => { setLipinskiOnly(e.target.checked); setOffset(0); }} />
            ЛИШЕ LIPINSKI-СУМІСНІ
          </label>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}
            title="Видати EU AI Act сертифікат (holomisha Ψ незмінний хеш) для найкращої сполуки — доводить детермінованість результату, а не лише прогнозує"
          >
            <input type="checkbox" checked={compareCertify} onChange={e => setCompareCertify(e.target.checked)} />
            EU AI ACT СЕРТИФІКАТ
          </label>
          <button
            onClick={runCompare}
            disabled={selected.size < 2}
            title={selected.size < 2 ? 'Оберіть 2+ сполук у таблиці для порівняння' : `Порівняти ${selected.size} сполук`}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.35rem',
              padding: '0.4rem 0.7rem', background: selected.size >= 2 ? 'var(--mint)' : 'transparent',
              border: '1px solid var(--mint)', color: selected.size >= 2 ? '#fff' : 'var(--mint)',
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
              cursor: selected.size < 2 ? 'not-allowed' : 'pointer', opacity: selected.size < 2 ? 0.5 : 1,
            }}
          >
            <Columns3 size={12} /> ПОРІВНЯТИ {selected.size > 0 ? `(${selected.size})` : ''}
          </button>
        </div>

        {loadingList ? (
          <div style={{ padding: '1.5rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</div>
        ) : items.length === 0 ? (
          <div style={{ padding: '1.5rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
            {total === 0 ? 'Бібліотека порожня — завантажте перший CSV вище' : 'Нічого не знайдено за цим фільтром'}
          </div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  {['', '', 'НАЗВА', 'ФОРМУЛА', 'MW', 'LOGP', 'LIPINSKI', ''].map((h, i) => (
                    <th key={`${h}-${i}`} style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {items.map((c, i) => (
                  <tr key={c.id} style={{ borderBottom: '1px solid var(--border-dim)', background: selected.has(c.id) ? 'var(--mint-dim)' : i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
                    <td style={{ padding: '0.3rem 0.4rem' }}>
                      <input
                        type="checkbox"
                        checked={selected.has(c.id)}
                        onChange={() => toggleSelected(c.id)}
                        disabled={!selected.has(c.id) && selected.size >= MAX_COMPARE}
                        title={!selected.has(c.id) && selected.size >= MAX_COMPARE ? `Максимум ${MAX_COMPARE} для порівняння` : 'Обрати для порівняння'}
                      />
                    </td>
                    <td style={{ padding: '0.3rem 0.6rem' }}><MoleculeStructure smiles={c.smiles} size={40} title={c.name} /></td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-primary)', fontWeight: 600 }}>{c.name}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{c.formula ?? '—'}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{c.mw ?? '—'}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{c.logp ?? '—'}</td>
                    <td style={{ padding: '0.4rem 0.6rem' }}>
                      {c.lipinski_pass === true && <CheckCircle2 size={13} style={{ color: 'var(--mint)' }} />}
                      {c.lipinski_pass === false && <X size={13} style={{ color: 'var(--red)' }} />}
                      {c.lipinski_pass === null && <span style={{ color: 'var(--text-dim)' }}>—</span>}
                    </td>
                    <td style={{ padding: '0.4rem 0.6rem', textAlign: 'right', whiteSpace: 'nowrap' }}>
                      <button
                        onClick={() => handleFindSimilar(c)}
                        title="Знайти схожі"
                        style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--cyan)', padding: '0.25rem 0.4rem', cursor: 'pointer', marginRight: '0.3rem' }}
                      >
                        <Sparkles size={11} />
                      </button>
                      <button
                        onClick={() => handleDelete(c.id)}
                        title="Видалити"
                        style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--red)', padding: '0.25rem 0.4rem', cursor: 'pointer' }}
                      >
                        <Trash2 size={11} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {total > PAGE_SIZE && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: '0.75rem', marginTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
              {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} з {total} · сторінка {currentPage}/{totalPages}
            </span>
            <div style={{ display: 'flex', gap: '0.4rem' }}>
              <button onClick={() => setOffset(o => Math.max(0, o - PAGE_SIZE))} disabled={offset === 0} style={{ padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer', opacity: offset === 0 ? 0.4 : 1 }}>НАЗАД</button>
              <button onClick={() => setOffset(o => o + PAGE_SIZE)} disabled={offset + PAGE_SIZE >= total} style={{ padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer', opacity: offset + PAGE_SIZE >= total ? 0.4 : 1 }}>ДАЛІ</button>
            </div>
          </div>
        )}
      </div>

      {/* Compound comparison — SAR-table workflow */}
      {compareOpen && (
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
            <Columns3 size={14} style={{ color: 'var(--mint)' }} />
            <span className="section-label">ПОРІВНЯННЯ СПОЛУК ({selected.size})</span>
            <button
              onClick={() => { setCompareOpen(false); setSelected(new Set()); setCompareData({}); }}
              style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}
            >
              <X size={14} />
            </button>
          </div>

          {compareError && (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--red)', marginBottom: '0.75rem' }}>{compareError}</div>
          )}

          <div style={{ overflowX: 'auto' }}>
            <div style={{ display: 'flex', gap: '0.75rem', minWidth: 'min-content' }}>
              {items.filter(c => selected.has(c.id)).map(c => {
                const admet = compareData[c.id];
                return (
                  <div key={c.id} style={{
                    flex: '0 0 200px', background: 'var(--bg-void)', border: '1px solid var(--border)',
                    padding: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.5rem',
                  }}>
                    <div style={{ display: 'flex', justifyContent: 'center' }}>
                      <MoleculeStructure smiles={c.smiles} size={100} title={c.name} />
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', textAlign: 'center' }}>
                      {c.name}
                    </div>

                    {[
                      { label: 'MW', value: c.mw != null ? `${c.mw} г/моль` : '—' },
                      { label: 'LogP', value: c.logp ?? '—' },
                      { label: 'HBD / HBA', value: `${c.hbd ?? '—'} / ${c.hba ?? '—'}` },
                      { label: 'Lipinski', value: c.lipinski_pass === true ? '✓' : c.lipinski_pass === false ? '✗' : '—' },
                    ].map(f => (
                      <div key={f.label} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                        <span style={{ color: 'var(--text-dim)' }}>{f.label}</span>
                        <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{f.value}</span>
                      </div>
                    ))}

                    <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.5rem', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                      {compareLoading ? (
                        <div style={{ textAlign: 'center', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
                          <Loader2 size={12} /> ADMET…
                        </div>
                      ) : admet ? (
                        <>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                            <span style={{ color: 'var(--text-dim)' }} title={admet.bbb_class_source === 'ml' ? 'ML-модель (RandomForest)' : 'Правило пасивної дифузії'}>
                              ГЕБ {admet.bbb_class_source === 'ml' ? '(ML)' : '(правило)'}
                            </span>
                            <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{admet.bbb_class}</span>
                          </div>
                          {([
                            ['hERG', admet.herg_risk],
                            ['AMES', admet.ames_mutagenicity_risk],
                            ['Гепатотокс.', admet.hepatotoxicity_risk],
                          ] as const).map(([label, risk]) => (
                            <div key={label} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                              <span style={{ color: 'var(--text-dim)' }}>{label}</span>
                              <span style={{ color: RISK_COLOR[risk] ?? 'var(--text-primary)', fontWeight: 700 }}>{risk}</span>
                            </div>
                          ))}
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                            <span style={{ color: 'var(--text-dim)' }} title="Synthetic Accessibility (Ertl & Schuffenhauer 2009): 1=легко синтезувати, 10=дуже важко">
                              SA-score
                            </span>
                            <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{admet.sa_score ?? '—'}</span>
                          </div>
                          <div style={{
                            marginTop: '0.25rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
                            color: VERDICT_COLOR[admet.verdict], border: `1px solid ${VERDICT_COLOR[admet.verdict]}`, padding: '0.25rem',
                          }}>
                            {admet.verdict === 'PROMISING' ? 'ПЕРСПЕКТИВНО' : admet.verdict === 'BORDERLINE' ? 'НА МЕЖІ' : 'СЛАБКО'}
                          </div>
                        </>
                      ) : null}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {compareCertify && !compareLoading && (
            compareCert ? (
              <div style={{ marginTop: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap', background: 'var(--bg-void)', border: '1px solid var(--mint)', padding: '0.6rem 0.75rem' }}>
                <Award size={16} style={{ color: 'var(--mint)', flexShrink: 0 }} />
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>
                  Сертифікат <b>{compareCert.certificate_id}</b> — доведена детермінованість (не прогноз), не лише передбачення
                </div>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{compareCert.immutable_hash.slice(0, 24)}…</span>
              </div>
            ) : (
              <div style={{ marginTop: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                Сертифікат не видано (assessment не пройшов перевірку відповідності).
              </div>
            )
          )}
        </div>
      )}

      {/* Similarity results */}
      {similarFor && (
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
            <Sparkles size={14} style={{ color: 'var(--cyan)' }} />
            <span className="section-label">СХОЖІ НА «{similarFor.name}»</span>
            <button onClick={() => { setSimilarFor(null); setSimilarResults(null); }} style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
              <X size={14} />
            </button>
          </div>
          {similarLoading ? (
            <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
              <Loader2 size={13} /> ПОШУК…
            </div>
          ) : !similarResults || similarResults.length === 0 ? (
            <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
              Немає інших сполук для порівняння в бібліотеці
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {similarResults.map(r => (
                <div key={r.compound_id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.5rem 0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                  <MoleculeStructure smiles={r.smiles} size={40} title={r.name} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)', minWidth: '120px' }}>{r.name}</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>MW {r.mw ?? '—'} · LogP {r.logp ?? '—'}</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--mint)' }}>
                    {(r.similarity * 100).toFixed(1)}%
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
