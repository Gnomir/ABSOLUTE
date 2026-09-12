'use client';

/**
 * K-254 (12.09.2026, audit/findings/K.md): перший фронтенд для Batch
 * Grover Pre-Filter (K-249/K-253) -- ендпоінт мав нуль UI-присутності,
 * доступний лише через curl/SDK. Партнер прямо попросив пріоритет:
 * спершу сайт, потім MCP/CLI.
 *
 * Патерн повторює вже усталений на /library: завантаження файлу ->
 * асинхронне завдання (job_id) -> опитування статусу -> історія
 * запусків -> результат. Відмінність від /library/СКРИНІНГ БІБЛІОТЕКИ:
 * тут файл завантажується РАЗОМ із запуском (нема окремого кроку
 * "зберегти в бібліотеку"), і результат показує 3-етапну воронку
 * (Stage 0 Zero-IO / Stage 1 Hilbert-Tree / Stage 2 Entropic Tensor),
 * а не єдиний "hit rate".
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Clock, Download, Filter, Loader2, Upload } from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { MoleculeStructure } from '@/components/MoleculeStructure';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';

// ─── Types (matching api/routes/pharma_prefilter.py + api/utils/prefilter_jobs.py exactly) ───

interface PrefilterResult {
  compound_id: string;
  smiles: string;
  score_p: number;
  mw: number | null;
  logp: number | null;
  hbd: number | null;
  hba: number | null;
  rotatable_bonds: number | null;
  pains_alert: { type: string; count: number; details: string[] } | null;
  delta_g_kcal_mol: number | null;
  target_similarity: number | null;
}

interface PrefilterJob {
  status: string;
  job_id: string;
  account_id?: string;
  source_filename?: string;
  min_score?: number;
  top_k?: number | null;
  pharmacophore_dim_n?: number;
  total_input?: number;
  total_retained?: number;
  stage0_survivors?: number | null;
  stage1_survivors?: number | null;
  mean_score?: number | null;
  p50_score?: number | null;
  p90_score?: number | null;
  p99_score?: number | null;
  error?: string | null;
  created_at?: string | null;
  request_params?: { reference_active_count?: number; target_similarity_weight?: number | null } | null;
  results?: PrefilterResult[];
}

interface PrefilterJobHistoryEntry {
  job_id: string;
  status: string;
  source_filename?: string | null;
  total_input?: number | null;
  total_retained?: number | null;
  created_at: string | null;
  error: string | null;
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

const PAINS_COLOR = (type: string) => (type === 'NONE' ? 'var(--mint)' : 'var(--red)');

export default function PrefilterPage() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [minScore, setMinScore] = useState('0.85');
  const [topK, setTopK] = useState('100');
  const [dimN, setDimN] = useState('78');
  const [pocketVolume, setPocketVolume] = useState('250');

  // K-257: Target-Aware Tanimoto boost -- OFF by default, researcher opts
  // in explicitly by supplying their own known reference actives.
  const [useTargetAware, setUseTargetAware] = useState(false);
  const [refActiveSmiles, setRefActiveSmiles] = useState('');
  const [targetWeight, setTargetWeight] = useState('0.5');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [pollingJobId, setPollingJobId] = useState<string | null>(null);
  const [pollingStatus, setPollingStatus] = useState<string | null>(null);
  const [job, setJob] = useState<PrefilterJob | null>(null);
  const pollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [history, setHistory] = useState<PrefilterJobHistoryEntry[] | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const r = await apiClient.get('/pharma/prefilter/jobs', { params: { limit: 10 } });
      setHistory(r.data.jobs ?? []);
    } catch {
      setHistory(null);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => { loadHistory(); }, [loadHistory]);

  function stopPolling() {
    if (pollIntervalRef.current) { clearInterval(pollIntervalRef.current); pollIntervalRef.current = null; }
  }
  useEffect(() => () => stopPolling(), []);

  async function pollJob(jobId: string) {
    try {
      const r = await apiClient.get(`/pharma/prefilter/jobs/${jobId}`);
      setPollingStatus(r.data.status);
      if (r.data.status === 'completed' || r.data.status === 'failed') {
        stopPolling();
        setJob(r.data as PrefilterJob);
        setPollingJobId(null);
        loadHistory();
      }
    } catch (err: unknown) {
      stopPolling();
      setError(extractApiError(err, 'Не вдалось перевірити статус завдання'));
      setPollingJobId(null);
    }
  }

  async function loadJob(jobId: string) {
    setError(null);
    try {
      const r = await apiClient.get(`/pharma/prefilter/jobs/${jobId}`);
      if (r.data.status === 'completed' || r.data.status === 'failed') {
        setJob(r.data as PrefilterJob);
      } else {
        setPollingJobId(jobId);
        setPollingStatus(r.data.status);
        stopPolling();
        pollIntervalRef.current = setInterval(() => { pollJob(jobId); }, 2500);
      }
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалось завантажити завдання'));
    }
  }

  async function handleSubmit() {
    if (!selectedFile) { setError('Оберіть CSV/CSV.gz файл'); return; }
    setSubmitting(true);
    setError(null);
    setJob(null);
    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('min_score', minScore);
    formData.append('top_k', topK);
    formData.append('pharmacophore_dim_n', dimN);
    formData.append('target_pocket_volume_angstrom3', pocketVolume);
    if (useTargetAware && refActiveSmiles.trim()) {
      formData.append('reference_active_smiles', refActiveSmiles);
      formData.append('target_similarity_weight', targetWeight);
    }
    try {
      const r = await apiClient.post('/pharma/prefilter/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const jobId = r.data.job_id as string;
      setPollingJobId(jobId);
      setPollingStatus(r.data.job_status ?? 'queued');
      loadHistory();
      stopPolling();
      pollIntervalRef.current = setInterval(() => { pollJob(jobId); }, 2500);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалось запустити пре-фільтр'));
    } finally {
      setSubmitting(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
      setSelectedFile(null);
    }
  }

  const funnelStats = job && job.status === 'completed' ? [
    { label: 'ВХІДНИХ СПОЛУК', value: job.total_input?.toLocaleString() ?? '—' },
    { label: 'STAGE 0 (ZERO-IO)', value: job.stage0_survivors?.toLocaleString() ?? '—' },
    { label: 'STAGE 1 (HILBERT-TREE)', value: job.stage1_survivors?.toLocaleString() ?? '—' },
    { label: 'STAGE 2 (ENTROPIC TENSOR)', value: job.total_retained?.toLocaleString() ?? '—' },
    { label: 'СЕРЕДНІЙ SCORE', value: job.mean_score != null ? job.mean_score.toFixed(4) : '—' },
    { label: 'P90 SCORE', value: job.p90_score != null ? job.p90_score.toFixed(4) : '—' },
  ] : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Filter size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            ПРЕФІЛЬТР (BATCH GROVER PRE-FILTER)
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="prefilter-cascade" />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Масовий CSV/CSV.gz-скринінг через реальний 3-етапний каскад:
          <b style={{ color: 'var(--text-secondary)' }}> Stage 0 (Zero-IO)</b> — структурний гейт (Lipinski + PAINS) →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 1 (Hilbert-Tree)</b> — O(log N) відсів за амплітудним score →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 2 (Entropic Tensor)</b> — 3D конформаційне уточнення + ΔG.
          Кожен етап незалежно виміряний живо (K-250/К-251/К-252) — результати зберігаються між сесіями.
        </p>
      </div>

      {/* Upload + parameters */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.6rem' }}>ЗАВАНТАЖИТИ БІБЛІОТЕКУ</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem' }}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.csv.gz,.gz,.txt"
            onChange={e => setSelectedFile(e.target.files?.[0] ?? null)}
            disabled={submitting || !!pollingJobId}
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-secondary)' }}
          />
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>MIN_SCORE (0-1)</div>
            <input type="number" step="0.01" min="0" max="1" value={minScore} onChange={e => setMinScore(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>TOP_K (МАКС. ВИЖИВШИХ)</div>
            <input type="number" min="1" value={topK} onChange={e => setTopK(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>PHARMACOPHORE_DIM_N</div>
            <input type="number" min="1" value={dimN} onChange={e => setDimN(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ОБ&apos;ЄМ КИШЕНІ (Å³)</div>
            <input type="number" min="1" value={pocketVolume} onChange={e => setPocketVolume(e.target.value)} style={inputStyle} />
          </div>
        </div>

        {/* K-257: Target-Aware Tanimoto -- opt-in, researcher's own decision */}
        <div style={{ border: '1px solid var(--border)', padding: '0.75rem', marginBottom: '0.75rem' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            <input type="checkbox" checked={useTargetAware} onChange={e => setUseTargetAware(e.target.checked)} disabled={submitting || !!pollingJobId} />
            TARGET-AWARE TANIMOTO (опційно)
          </label>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0.5rem 0' }}>
            Якщо ви вже знаєте реальні активні сполуки для ВАШОЇ мішені (не обов&apos;язково з нашого куратованого списку — будь-яка мішень), вкажіть їхні SMILES нижче.
            Після Stage 2 кожен виживший кандидат порівнюється реальною 2D Tanimoto-подібністю (RDKit Morgan fingerprints) з найближчою референсною сполукою,
            і фінальний бал змішується: <code>score = вага·similarity + (1-вага)·score_stage2</code>. Кандидат може бути відхилений і на цьому кроці, якщо після змішування впаде нижче MIN_SCORE.
          </p>
          <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'flex-start', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', background: 'var(--bg-void)', border: '1px solid var(--amber)', padding: '0.5rem' }}>
            <span>⚠</span>
            <span>
              Платформа НЕ перевіряє, чи ваші референсні сполуки справді активні проти вашої мішені — якість результату повністю залежить від якості вашого вибору.
              Висока вага (&gt;0.7) може суттєво переупорядкувати результати на користь структурної схожості з вашими референсами, аж до придушення сигналу Stage 0-2.
              Рішення про застосування і вагу приймаєте ви самі.
            </span>
          </div>
          {useTargetAware && (
            <>
              <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>SMILES ВІДОМИХ АКТИВНИХ СПОЛУК (по одному в рядку або через кому)</div>
              <textarea
                value={refActiveSmiles}
                onChange={e => setRefActiveSmiles(e.target.value)}
                placeholder={'CC(=O)Oc1ccccc1C(=O)O\nOC(=O)c1ccccc1O'}
                rows={3}
                disabled={submitting || !!pollingJobId}
                style={{ ...inputStyle, fontFamily: 'var(--font-mono)', resize: 'vertical', marginBottom: '0.6rem' }}
              />
              <div style={{ maxWidth: '220px' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ВАГА СХОЖОСТІ (0-1, за замовч. 0.5)</div>
                <input type="number" step="0.05" min="0" max="1" value={targetWeight} onChange={e => setTargetWeight(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
              </div>
              <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                Приклад: якщо ви досліджуєте аналоги саліцилової кислоти, вкажіть саліцилову кислоту (<code>OC(=O)c1ccccc1O</code>) як референс — сполуки, структурно
                близькі до неї (напр. аспірин), отримають вищий бал, ніж структурно непов&apos;язані (напр. кофеїн).
              </div>
            </>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            onClick={handleSubmit}
            disabled={submitting || !!pollingJobId || !selectedFile}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem',
              background: 'var(--mint)', border: 'none', color: 'var(--bg-void)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
              cursor: 'pointer', opacity: (submitting || !!pollingJobId || !selectedFile) ? 0.5 : 1,
            }}
          >
            {submitting ? <Loader2 size={13} /> : <Upload size={13} />} ЗАПУСТИТИ ПРЕФІЛЬТР
          </button>
          {pollingJobId && (
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
              <Loader2 size={11} /> {pollingStatus ?? 'queued'} — {pollingJobId.slice(0, 8)}…
            </span>
          )}
        </div>
        {error && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{error}</div>}
        <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
          Обов&apos;язкові колонки: smiles. Опційно: id (інакше автогенерується), n/pharmacophore_dim_n (перевизначає PHARMACOPHORE_DIM_N для конкретного рядка). До 10 000 рядків, ≤10 МБ.
        </div>
        <a
          href="/prefilter_template.csv"
          download
          style={{
            marginTop: '0.5rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
            fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', textDecoration: 'none',
          }}
        >
          <Download size={11} /> Завантажити приклад CSV-шаблону
        </a>
      </div>

      {/* Result */}
      {job && job.status === 'completed' && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>РЕЗУЛЬТАТ КАСКАДУ</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
            {funnelStats.map(f => (
              <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{f.value}</div>
              </div>
            ))}
          </div>

          {job.results && job.results.length > 0 ? (() => {
            const showTargetSim = !!job.request_params?.reference_active_count;
            const headers = ['', 'ID', 'SCORE_P', 'MW', 'LOGP', 'ROT.BONDS', 'ΔG (KCAL/MOL)', 'PAINS'];
            if (showTargetSim) headers.push('TARGET SIM');
            return (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {headers.map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {job.results.map(r => (
                    <tr key={r.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.3rem 0.5rem' }}><MoleculeStructure smiles={r.smiles} size={36} title={r.compound_id} /></td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)', fontWeight: 600 }}>{r.compound_id}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{r.score_p.toFixed(4)}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.mw ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.logp ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.rotatable_bonds ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.delta_g_kcal_mol != null ? r.delta_g_kcal_mol.toFixed(4) : '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: r.pains_alert ? PAINS_COLOR(r.pains_alert.type) : 'var(--text-dim)' }}>
                        {r.pains_alert?.type ?? '—'}
                      </td>
                      {showTargetSim && (
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--cyan)', fontWeight: 600 }}>
                          {r.target_similarity != null ? r.target_similarity.toFixed(4) : '—'}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            );
          })() : (
            <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
              Жодна сполука не пройшла весь каскад — див. воронку вище, на якому етапі відсіялось (спробуйте підняти PHARMACOPHORE_DIM_N або знизити MIN_SCORE).
            </div>
          )}

          <NextStepsPanel
            helpAnchor="prefilter-cascade"
            items={[
              { text: 'Зберегти виживших у постійну бібліотеку для подальшого скринінгу проти мішені', href: '/library' },
              { text: 'Перевірити конкретний хіт проти реальної білка-мішені', href: '/screen' },
            ]}
          />
        </div>
      )}

      {job && job.status === 'failed' && (
        <div style={{ ...panelStyle, borderLeft: '3px solid var(--red)' }}>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--red)' }}>
            Завдання завершилось помилкою: {job.error ?? 'невідома помилка'}
          </div>
        </div>
      )}

      {/* Job history */}
      {history && history.length > 0 && (
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
            <Clock size={13} style={{ color: 'var(--text-dim)' }} />
            <span className="section-label">ІСТОРІЯ ЗАПУСКІВ</span>
            {historyLoading && <Loader2 size={11} style={{ color: 'var(--text-dim)' }} />}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
            {history.map(j => (
              <div
                key={j.job_id}
                onClick={() => (j.status === 'completed' || j.status === 'failed') && loadJob(j.job_id)}
                title={j.status === 'completed' ? 'Показати результат цього завдання' : undefined}
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                  cursor: (j.status === 'completed' || j.status === 'failed') ? 'pointer' : 'default',
                }}
              >
                <span style={{
                  color: j.status === 'completed' ? 'var(--mint)' : j.status === 'failed' ? 'var(--red)' : 'var(--amber)',
                  border: `1px solid ${j.status === 'completed' ? 'var(--mint)' : j.status === 'failed' ? 'var(--red)' : 'var(--amber)'}`,
                  padding: '0.1rem 0.35rem', minWidth: '70px', textAlign: 'center',
                }}>
                  {j.status}
                </span>
                <span style={{ color: 'var(--text-dim)' }}>{j.source_filename ?? j.job_id}</span>
                {j.total_input != null && <span style={{ color: 'var(--text-dim)' }}>{j.total_retained ?? 0}/{j.total_input} виживших</span>}
                <span style={{ color: 'var(--text-dim)' }}>{j.created_at ?? '—'}</span>
                {j.error && <span style={{ color: 'var(--red)' }}>{j.error}</span>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
