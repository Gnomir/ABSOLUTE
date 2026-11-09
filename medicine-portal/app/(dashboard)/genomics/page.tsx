'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Dna, Loader2, RefreshCw, Scissors, Search, Waves, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

const EFFICIENCY_RANK: Record<string, number> = { LOW: 0, MEDIUM: 1, HIGH: 2 };

// ─── Types (matching api/routes/genomics_pipeline.py response shapes exactly) ─

interface CodonOptJob {
  job_id: string;
  organism: string;
  engine: string;
  amplitude: number;
  original_sequence: string;
  optimized_sequence: string;
  n_codons: number;
  n_swapped: number;
  swap_rate: number;
  cai_original: number;
  cai_optimized: number;
  cai_improvement: number;
  final_score: number;
  gc_original: number;
  gc_optimized: number;
}

interface RnaFoldJob {
  job_id: string;
  engine: string;
  amplitude: number;
  rna_sequence: string;
  length: number;
  delta_g_kcal_mol: number;
  gc_content: number;
  stacking_energy: number;
  predicted_stem_loops: number;
  folding_stability: string;
  prediction_confidence: number;
}

interface CrisprGuide {
  guide_seq: string;
  gc_content: number;
  seed_gc: number;
  on_target_score: number;
  off_target_risk: number;
  efficiency_class: 'HIGH' | 'MEDIUM' | 'LOW';
  position: number;
  pam_site: string;
}

interface CrisprJob {
  job_id: string;
  pam: string;
  engine: string;
  amplitude: number;
  target_length: number;
  n_pam_sites: number;
  n_guides_scored: number;
  top_guides: CrisprGuide[];
  best_guide: CrisprGuide | null;
  high_efficiency_count: number;
}

interface OrfHit {
  start: number;
  end: number;
  frame: number;
  length_nt: number;
  length_aa: number;
}

interface AnalyzeJob {
  job_id: string;
  sequence_type: 'DNA' | 'RNA' | 'protein' | 'unknown';
  length: number;
  engine: string;
  amplitude: number;
  gc_content?: number;
  molecular_weight_da?: number;
  cpg_islands?: number;
  orfs_found?: number;
  longest_orf_aa?: number;
  orfs?: OrfHit[];
  codon_adaptation?: Record<string, number>;
  delta_g_kcal_mol?: number;
  predicted_stem_loops?: number;
  folding_stability?: string;
  n_residues?: number;
  aa_composition?: Record<string, number>;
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

const primaryBtnStyle = (loading: boolean): React.CSSProperties => ({
  padding: '0.65rem 1.5rem', background: 'var(--mint)', border: '1px solid var(--mint)',
  color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
  cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1,
  display: 'flex', alignItems: 'center', gap: '0.4rem',
});

const EFFICIENCY_COLOR: Record<string, string> = {
  HIGH: 'var(--mint)', MEDIUM: 'var(--amber)', LOW: 'var(--red)',
};

const DEFAULT_DNA = 'ATGGCTAAACGTGAACTGATTGCCAAACTGGAAGATCTGAAAGCCGATTAA';

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.7rem 0.9rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
      <X size={15} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
      <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{value ?? '—'}</div>
    </div>
  );
}

// GET /genomics/job/{job_id} -- every operation below already stores its
// result in a shared FIFO keyed by job_id (api/routes/genomics_pipeline.py
// ::_fifo_set), real and tested, with zero UI. One store serves all 4
// tools, distinguished by the result's own "endpoint" tag -- this hook
// checks that tag so pasting a codon-optimization ID into the RNA-fold
// tab fails honestly instead of rendering the wrong shape.
function useLoadJobById<T>(expectedEndpoint: string, onLoaded: (job: T) => void) {
  const [loadId, setLoadId] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadLoading, setLoadLoading] = useState(false);

  async function loadById() {
    const id = loadId.trim();
    if (!id) return;
    setLoadLoading(true); setLoadError(null);
    try {
      const r = await apiClient.get(`/genomics/job/${id}`);
      const job = r.data.job;
      if (job?.endpoint !== expectedEndpoint) {
        setLoadError(`ID "${id}" належить іншому інструменту (${job?.endpoint ?? 'невідомо'})`);
        return;
      }
      onLoaded(job as T);
    } catch (err: unknown) {
      setLoadError(extractApiError(err, `Результат "${id}" не знайдено`));
    } finally {
      setLoadLoading(false);
    }
  }

  return { loadId, setLoadId, loadError, loadLoading, loadById };
}

function LoadByIdBar({ loadId, setLoadId, loadError, loadLoading, loadById, placeholder }: {
  loadId: string;
  setLoadId: (v: string) => void;
  loadError: string | null;
  loadLoading: boolean;
  loadById: () => void;
  placeholder: string;
}) {
  return (
    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
      <input
        value={loadId}
        onChange={e => setLoadId(e.target.value)}
        placeholder={placeholder}
        style={{ ...inputStyle, maxWidth: '340px' }}
      />
      <button
        onClick={loadById}
        disabled={loadLoading || !loadId.trim()}
        style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.4rem 0.75rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loadLoading || !loadId.trim() ? 'not-allowed' : 'pointer', opacity: loadLoading || !loadId.trim() ? 0.5 : 1 }}
      >
        {loadLoading ? <Loader2 size={12} /> : <Search size={12} />} ЗАВАНТАЖИТИ
      </button>
      {loadError && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{loadError}</span>}
    </div>
  );
}

// ─── Tool 1: Codon Optimization ────────────────────────────────────────────────

// Hardcoded fallback -- kept in sync with GET /genomics/organisms by hand
// until now (K-238 audit finding: real risk of silent drift if either side
// changes without the other). Used only if the live fetch below fails; the
// canonical source of truth is the backend.
const ORGANISMS_FALLBACK = [
  { id: 'ecoli', label: 'E. coli K-12' },
  { id: 'human', label: 'Homo sapiens' },
  { id: 'yeast', label: 'S. cerevisiae' },
] as const;

const PAM_OPTIONS_FALLBACK = [
  { pam: 'NGG', cas: 'SpCas9' },
  { pam: 'NAG', cas: 'SpCas9' },
  { pam: 'NGA', cas: 'SpRY' },
  { pam: 'NNGRRT', cas: 'SaCas9' },
  { pam: 'TTTN', cas: 'AsCas12a' },
] as const;

function useGenomicsOrganisms() {
  const [organisms, setOrganisms] = useState<{ id: string; label: string }[]>([...ORGANISMS_FALLBACK]);
  const [pamOptions, setPamOptions] = useState<{ pam: string; cas: string }[]>([...PAM_OPTIONS_FALLBACK]);
  useEffect(() => {
    apiClient.get('/genomics/organisms')
      .then(r => {
        if (Array.isArray(r.data?.organisms) && r.data.organisms.length > 0) {
          setOrganisms(r.data.organisms.map((o: { id: string; name: string }) => ({ id: o.id, label: o.name })));
        }
        if (Array.isArray(r.data?.pam_options) && r.data.pam_options.length > 0) {
          setPamOptions(r.data.pam_options.map((p: { pam: string; cas: string }) => ({ pam: p.pam, cas: p.cas })));
        }
      })
      .catch(() => { /* keep hardcoded fallback -- this tab must stay usable offline/on API hiccup */ });
  }, []);
  return { organisms, pamOptions };
}

function CodonOptTab() {
  const ORGANISMS = useGenomicsOrganisms().organisms;
  // K-222 (02.09.2026): ?sequence=&organism= let /help's "СПРОБУВАТИ"
  // deep-link pre-fill this tab instead of always landing on the default.
  const searchParams = useSearchParams();
  const [sequence, setSequence] = useState(searchParams.get('sequence') ?? DEFAULT_DNA);
  const organismParam = searchParams.get('organism');
  const [organism, setOrganism] = useState<typeof ORGANISMS[number]['id']>(
    (ORGANISMS.map(o => o.id) as readonly string[]).includes(organismParam ?? '')
      ? (organismParam as typeof ORGANISMS[number]['id'])
      : 'ecoli'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CodonOptJob | null>(null);
  const loadJob = useLoadJobById<CodonOptJob>('codon_optimize', job => { setResult(job); setError(null); });

  async function run() {
    const seq = sequence.trim().toUpperCase();
    if (seq.length < 3) { setError('Введіть послідовність ДНК (мінімум 1 кодон)'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/genomics/optimize-codon', { sequence: seq, organism });
      setResult(r.data.job);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося оптимізувати кодони'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <LoadByIdBar {...loadJob} placeholder="gen-co-XXXXXXXX — завантажити попередній результат" />
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОСЛІДОВНІСТЬ ДНК (ACGT)</div>
        <textarea value={sequence} onChange={e => setSequence(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical', fontFamily: 'monospace' }} />
        <div style={{ marginTop: '0.75rem' }}>
          <div className="section-label" style={{ marginBottom: '0.3rem' }}>ОРГАНІЗМ-ХАЗЯЇН (КОДОННА ТАБЛИЦЯ)</div>
          <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
            {ORGANISMS.map(o => (
              <button key={o.id} onClick={() => setOrganism(o.id)} style={{
                padding: '0.4rem 0.8rem', background: organism === o.id ? 'var(--cyan-dim)' : 'transparent',
                border: `1px solid ${organism === o.id ? 'var(--cyan)' : 'var(--border)'}`,
                color: organism === o.id ? 'var(--cyan)' : 'var(--text-secondary)',
                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer',
              }}>
                {o.label}
              </button>
            ))}
          </div>
        </div>
        <button onClick={run} disabled={loading} style={{ ...primaryBtnStyle(loading), marginTop: '0.9rem' }}>
          {loading ? <Loader2 size={13} /> : <RefreshCw size={13} />} ОПТИМІЗУВАТИ КОДОНИ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            <Field label="КОДОНІВ" value={result.n_codons} />
            <Field label="ЗАМІНЕНО" value={`${result.n_swapped} (${(result.swap_rate * 100).toFixed(1)}%)`} />
            <Field label="CAI ДО" value={result.cai_original} />
            <Field label="CAI ПІСЛЯ" value={result.cai_optimized} />
            <Field label="ПОКРАЩЕННЯ CAI" value={`+${result.cai_improvement}`} />
            <Field label="ФІНАЛЬНИЙ БАЛ" value={result.final_score} />
            <Field label="GC ДО → ПІСЛЯ" value={`${(result.gc_original * 100).toFixed(1)}% → ${(result.gc_optimized * 100).toFixed(1)}%`} />
            <Field label="ДВИГУН" value={result.engine} />
          </div>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ОПТИМІЗОВАНА ПОСЛІДОВНІСТЬ</div>
            <div style={{ fontFamily: 'monospace', fontSize: '0.68rem', color: 'var(--mint)', wordBreak: 'break-all', lineHeight: 1.6 }}>{result.optimized_sequence}</div>
          </div>
          <NextStepsPanel helpAnchor="genomics-codon" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Tool 2: RNA Fold ───────────────────────────────────────────────────────────

function RnaFoldTab() {
  const [sequence, setSequence] = useState(DEFAULT_DNA);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RnaFoldJob | null>(null);
  const loadJob = useLoadJobById<RnaFoldJob>('rna_fold', job => { setResult(job); setError(null); });

  async function run() {
    const seq = sequence.trim().toUpperCase();
    if (seq.length < 4) { setError('Введіть послідовність (мінімум 4 нуклеотиди)'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/genomics/rna-fold', { sequence: seq });
      setResult(r.data.job);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося згорнути РНК'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <LoadByIdBar {...loadJob} placeholder="gen-rf-XXXXXXXX — завантажити попередній результат" />
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОСЛІДОВНІСТЬ (ДНК АБО РНК)</div>
        <textarea value={sequence} onChange={e => setSequence(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical', fontFamily: 'monospace' }} />
        <button onClick={run} disabled={loading} style={{ ...primaryBtnStyle(loading), marginTop: '0.9rem' }}>
          {loading ? <Loader2 size={13} /> : <Waves size={13} />} ЗГОРНУТИ РНК
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            <Field label="ДОВЖИНА" value={`${result.length} нт`} />
            <Field label="ΔG (ккал/моль)" value={result.delta_g_kcal_mol} />
            <Field label="GC-ВМІСТ" value={`${(result.gc_content * 100).toFixed(1)}%`} />
            <Field label="ЕНЕРГІЯ СТЕКІНГУ" value={result.stacking_energy} />
            <Field label="STEM-LOOPS" value={result.predicted_stem_loops} />
            <Field label="СТАБІЛЬНІСТЬ" value={result.folding_stability} />
            <Field label="ВПЕВНЕНІСТЬ" value={`${(result.prediction_confidence * 100).toFixed(1)}%`} />
            <Field label="ДВИГУН" value={result.engine} />
          </div>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>РНК-ПОСЛІДОВНІСТЬ</div>
            <div style={{ fontFamily: 'monospace', fontSize: '0.68rem', color: 'var(--cyan)', wordBreak: 'break-all', lineHeight: 1.6 }}>{result.rna_sequence}</div>
          </div>
          <NextStepsPanel helpAnchor="genomics-rnafold" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Tool 3: CRISPR Guide Screening ────────────────────────────────────────────

const DEFAULT_TARGET = 'ATGGCTAAACGTGAACTGATTGCCAAACTGGAAGATCTGAAAGCCGATTAACGTGAACTGGAAGATCTGAAA';

function CrisprTab() {
  const PAM_OPTIONS = useGenomicsOrganisms().pamOptions;
  const [target, setTarget] = useState(DEFAULT_TARGET);
  const [pam, setPam] = useState<typeof PAM_OPTIONS[number]['pam']>('NGG');
  const [topN, setTopN] = useState('5');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CrisprJob | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const guideAccessors: Record<string, SortAccessor<CrisprGuide>> = {
    'ПОСЛІДОВНІСТЬ (20 НТ)': g => g.guide_seq,
    PAM: g => g.pam_site,
    'ПОЗ.': g => g.position,
    'ON-TARGET': g => g.on_target_score,
    'OFF-TARGET RISK': g => g.off_target_risk,
    'GC%': g => g.gc_content,
    КЛАС: g => EFFICIENCY_RANK[g.efficiency_class] ?? -1,
  };
  const guideSort = useTableSort<CrisprGuide>(result?.top_guides ?? [], guideAccessors);
  const loadJob = useLoadJobById<CrisprJob>('crispr_screen', job => { setResult(job); setError(null); });

  async function run() {
    const seq = target.trim().toUpperCase();
    if (seq.length < 23) { setError('Цільова послідовність має бути щонайменше 23 нт (20 нт протоспейсер + PAM)'); return; }
    const n = Number(topN);
    if (!Number.isFinite(n) || n < 1 || n > 20) { setError('Кількість напрямних — від 1 до 20'); return; }

    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/genomics/crispr-screen', {
        target_sequence: seq, pam, top_n: n,
      });
      setResult(r.data.job);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати CRISPR-скринінг'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <LoadByIdBar {...loadJob} placeholder="gen-cr-XXXXXXXX — завантажити попередній результат" />
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ЦІЛЬОВА ПОСЛІДОВНІСТЬ ДНК (≥23 НТ)</div>
        <textarea value={target} onChange={e => setTarget(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical', fontFamily: 'monospace' }} />
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem', marginTop: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>PAM / НУКЛЕАЗА</div>
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              {PAM_OPTIONS.map(p => (
                <button key={p.pam} onClick={() => setPam(p.pam)} style={{
                  padding: '0.4rem 0.7rem', background: pam === p.pam ? 'var(--cyan-dim)' : 'transparent',
                  border: `1px solid ${pam === p.pam ? 'var(--cyan)' : 'var(--border)'}`,
                  color: pam === p.pam ? 'var(--cyan)' : 'var(--text-secondary)',
                  fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, cursor: 'pointer',
                }}>
                  {p.pam} · {p.cas}
                </button>
              ))}
            </div>
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>ТОП-N НАПРЯМНИХ</div>
            <input type="number" min={1} max={20} value={topN} onChange={e => setTopN(e.target.value)} style={inputStyle} />
          </div>
        </div>
        <button onClick={run} disabled={loading} style={{ ...primaryBtnStyle(loading), marginTop: '0.9rem' }}>
          {loading ? <Loader2 size={13} /> : <Scissors size={13} />} ЗНАЙТИ НАПРЯМНІ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            <Field label="ДОВЖИНА МІШЕНІ" value={`${result.target_length} нт`} />
            <Field label="PAM-САЙТІВ ЗНАЙДЕНО" value={result.n_pam_sites} />
            <Field label="НАПРЯМНИХ ОЦІНЕНО" value={result.n_guides_scored} />
            <Field label="ВИСОКОЇ ЕФЕКТИВНОСТІ" value={result.high_efficiency_count} />
            <Field label="ДВИГУН" value={result.engine} />
          </div>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>НАПРЯМНІ РНК (ТОП {result.top_guides.length})</div>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['ПОСЛІДОВНІСТЬ (20 НТ)', 'PAM', 'ПОЗ.', 'ON-TARGET', 'OFF-TARGET RISK', 'GC%', 'КЛАС'].map(h => (
                      <SortableTh
                        key={h} label={h} sortKey={h}
                        activeKey={guideSort.sortKey} dir={guideSort.sortDir} onSort={guideSort.toggleSort}
                        style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                      />
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {guideSort.sorted.map((g, i) => (
                    <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)', fontFamily: 'monospace' }}>{g.guide_seq}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{g.pam_site}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{g.position}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{g.on_target_score}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{g.off_target_risk}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{(g.gc_content * 100).toFixed(0)}%</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: EFFICIENCY_COLOR[g.efficiency_class], fontWeight: 700 }}>{g.efficiency_class}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <NextStepsPanel helpAnchor="genomics-crispr" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Tool 4: Universal Sequence Analysis (auto-detect DNA/RNA/protein) ─────────
// 2026-08-11: POST /genomics/analyze existed on the backend (and was the very
// endpoint whose ORF-finder O(n^2) DoS gap got closed the same day) but had no
// UI anywhere — a researcher with an unknown sequence had to already know its
// type before picking one of the 3 tabs above. This tab needs no type input at
// all; the backend detects DNA vs RNA vs protein itself.

const DEFAULT_UNKNOWN_SEQ = 'MADVNKFRTQAELVKHQWEELNADCVVSFEMLKKIAAENGLDPVMHRQFYSKVGL';

function AnalyzeTab() {
  const [sequence, setSequence] = useState(DEFAULT_UNKNOWN_SEQ);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeJob | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const orfAccessors: Record<string, SortAccessor<OrfHit>> = {
    СТАРТ: o => o.start,
    КІНЕЦЬ: o => o.end,
    РАМКА: o => o.frame,
    'ДОВЖИНА (нт)': o => o.length_nt,
    'ДОВЖИНА (аа)': o => o.length_aa,
  };
  const orfSort = useTableSort<OrfHit>(result?.orfs ?? [], orfAccessors);
  const loadJob = useLoadJobById<AnalyzeJob>('sequence_analyze', job => { setResult(job); setError(null); });

  async function run() {
    const seq = sequence.trim();
    if (seq.length < 3) { setError('Введіть послідовність (мінімум 3 символи)'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/genomics/analyze', { sequence: seq });
      setResult(r.data.job);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося проаналізувати послідовність'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <LoadByIdBar {...loadJob} placeholder="gen-an-XXXXXXXX — завантажити попередній результат" />
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОСЛІДОВНІСТЬ (ТИП ВИЗНАЧИТЬСЯ АВТОМАТИЧНО — ДНК / РНК / БІЛОК)</div>
        <textarea value={sequence} onChange={e => setSequence(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical', fontFamily: 'monospace' }} />
        <button onClick={run} disabled={loading} style={{ ...primaryBtnStyle(loading), marginTop: '0.9rem' }}>
          {loading ? <Loader2 size={13} /> : <Search size={13} />} АНАЛІЗУВАТИ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            <Field label="ТИП" value={result.sequence_type === 'unknown' ? 'НЕ РОЗПІЗНАНО' : result.sequence_type} />
            <Field label="ДОВЖИНА" value={result.length} />
            <Field label="М.М. (Da)" value={result.molecular_weight_da} />
            {result.sequence_type !== 'protein' && <Field label="GC-ВМІСТ" value={result.gc_content !== undefined ? `${(result.gc_content * 100).toFixed(1)}%` : undefined} />}
            {result.sequence_type === 'protein' && <Field label="ЗАЛИШКІВ" value={result.n_residues} />}
            <Field label="ДВИГУН" value={result.engine} />
          </div>

          {result.sequence_type === 'DNA' && (
            <div style={panelStyle}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>ORF ТА CAI-АДАПТАЦІЯ</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem', marginBottom: result.orfs?.length ? '0.75rem' : 0 }}>
                <Field label="CpG-ОСТРОВИ" value={result.cpg_islands} />
                <Field label="ORF ЗНАЙДЕНО" value={result.orfs_found} />
                <Field label="НАЙДОВШИЙ ORF (аа)" value={result.longest_orf_aa} />
                {result.codon_adaptation && Object.entries(result.codon_adaptation).map(([org, cai]) => (
                  <Field key={org} label={`CAI · ${org.toUpperCase()}`} value={cai} />
                ))}
              </div>
              {!!result.orfs?.length && (
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['СТАРТ', 'КІНЕЦЬ', 'РАМКА', 'ДОВЖИНА (нт)', 'ДОВЖИНА (аа)'].map(h => (
                          <SortableTh
                            key={h} label={h} sortKey={h}
                            activeKey={orfSort.sortKey} dir={orfSort.sortDir} onSort={orfSort.toggleSort}
                            style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                          />
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {orfSort.sorted.map((o, i) => (
                        <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{o.start}</td>
                          <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{o.end}</td>
                          <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{o.frame}</td>
                          <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{o.length_nt}</td>
                          <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{o.length_aa}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {result.sequence_type === 'RNA' && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
              <Field label="ΔG (ккал/моль)" value={result.delta_g_kcal_mol} />
              <Field label="STEM-LOOPS" value={result.predicted_stem_loops} />
              <Field label="СТАБІЛЬНІСТЬ" value={result.folding_stability} />
            </div>
          )}

          {result.sequence_type === 'protein' && result.aa_composition && (
            <div style={panelStyle}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>СКЛАД АМІНОКИСЛОТ</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                {Object.entries(result.aa_composition).sort((a, b) => b[1] - a[1]).map(([aa, count]) => (
                  <div key={aa} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.3rem 0.55rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                    <span style={{ color: 'var(--cyan)', fontWeight: 700 }}>{aa}</span>
                    <span style={{ color: 'var(--text-dim)' }}> × {count}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <NextStepsPanel helpAnchor="genomics-analyze" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Page ───────────────────────────────────────────────────────────────────────

export default function GenomicsPage() {
  // K-222 (02.09.2026): ?tab= lands the deep-link on the specific sub-tool.
  const searchParamsTop = useSearchParams();
  type GenomicsTabId = 'codon' | 'rnafold' | 'crispr' | 'analyze';
  const genomicsTabParam = searchParamsTop.get('tab') as GenomicsTabId | null;
  const validGenomicsTabs: GenomicsTabId[] = ['codon', 'rnafold', 'crispr', 'analyze'];
  const [tab, setTab] = useState<GenomicsTabId>(genomicsTabParam && validGenomicsTabs.includes(genomicsTabParam) ? genomicsTabParam : 'codon');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Dna size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ГЕНОМІКА</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={`genomics-${tab}`} />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Оптимізація кодонів під організм-хазяїн (CAI), передбачення вторинної структури РНК (ΔG, stem-loops) та скринінг напрямних РНК для CRISPR/Cas редагування генів (Rule Set 2, on-/off-target).
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
        {[
          { id: 'codon' as const, label: 'ОПТИМІЗАЦІЯ КОДОНІВ', icon: RefreshCw },
          { id: 'rnafold' as const, label: 'ЗГОРТАННЯ РНК', icon: Waves },
          { id: 'crispr' as const, label: 'CRISPR-СКРИНІНГ', icon: Scissors },
          { id: 'analyze' as const, label: 'АНАЛІЗ ПОСЛІДОВНОСТІ', icon: Search },
        ].map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setTab(id)} style={{
            padding: '0.55rem 1rem', background: 'transparent',
            border: 'none', borderBottom: tab === id ? '2px solid var(--cyan)' : '2px solid transparent',
            color: tab === id ? 'var(--cyan)' : 'var(--text-dim)',
            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
            letterSpacing: '0.04em', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem',
          }}>
            <Icon size={13} /> {label}
          </button>
        ))}
      </div>

      {tab === 'codon' && <CodonOptTab />}
      {tab === 'rnafold' && <RnaFoldTab />}
      {tab === 'crispr' && <CrisprTab />}
      {tab === 'analyze' && <AnalyzeTab />}
    </div>
  );
}
