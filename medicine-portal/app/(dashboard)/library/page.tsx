'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  CheckCircle2, Loader2, Search, Sparkles, Trash2, X,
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
                  {['', 'НАЗВА', 'ФОРМУЛА', 'MW', 'LOGP', 'LIPINSKI', ''].map((h, i) => (
                    <th key={`${h}-${i}`} style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {items.map((c, i) => (
                  <tr key={c.id} style={{ borderBottom: '1px solid var(--border-dim)', background: i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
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
