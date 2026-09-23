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
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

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
  pains_smarts_alert: {
    available: boolean; type: string | null; description: string | null; error: string | null;
    matched_atom_indices?: number[];
  } | null;
  structural_filter_alert: {
    available: boolean; type: string | null; description: string | null; error: string | null;
    matched_atom_indices?: number[];
  } | null;
  delta_g_kcal_mol: number | null;
  target_similarity: number | null;
}

interface FilterCatalog {
  key: string;
  description: string;
}

interface RejectionLogEntry {
  compound_id: string;
  smiles: string;
  stage: string;
  reason: string;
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
  audit_hash?: string | null;
  rejection_log?: RejectionLogEntry[] | null;
  eu_ai_act_certificate?: {
    certificate_id?: string; risk_level?: string; overall_score?: number;
    immutable_hash?: string; compliant?: boolean; failed_checks?: string[];
  } | null;
  error?: string | null;
  created_at?: string | null;
  request_params?: {
    reference_active_count?: number; target_similarity_weight?: number | null;
    curated_target?: string | null;
  } | null;
  results?: PrefilterResult[];
}

interface CuratedTarget {
  key: string;
  target_name: string;
  chembl_target_id: string | null;
  n_compounds: number | null;
  externally_validated: boolean;
  benchmarks_tested: string[];
  auc_after_fix: number | null;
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

  // K-260: choice between a curated (already-real) reference target and a
  // researcher's own reference SMILES list -- mutually exclusive.
  const [targetMode, setTargetMode] = useState<'curated' | 'custom'>('curated');
  const [curatedTargets, setCuratedTargets] = useState<CuratedTarget[] | null>(null);
  const [curatedTargetKey, setCuratedTargetKey] = useState('');
  const [curatedSearch, setCuratedSearch] = useState('');

  // K-262: detailed per-compound rejection log -- opt-in, off by default.
  const [detailedRejectionLog, setDetailedRejectionLog] = useState(false);
  const [showRejectionLog, setShowRejectionLog] = useState(false);

  // K-276: opt-in EU AI Act Article 9 assessment/certificate -- same
  // real infrastructure already used by /pharma/screen, /pharma/
  // cascade-screen, /pharma-chem/analyze, /pharma/discovery/screen.
  const [certify, setCertify] = useState(false);

  // K-270: docking-ready 3D export (real RDKit ETKDG+MMFF94/UFF conformers,
  // NOT AutoDock-ready PDBQT -- see core/prefilter_docking_bridge.py).
  const [dockingExporting, setDockingExporting] = useState(false);
  const [dockingExportError, setDockingExportError] = useState<string | null>(null);

  // K-265: screening profile (which cascade stages run) + structural
  // filter catalog choice (real RDKit FilterCatalogs, PAINS/BRENK/NIH/
  // ZINC/ChEMBL-*).
  const [cascadeDepth, setCascadeDepth] = useState<'stage0_only' | 'stage0_1' | 'full'>('full');
  const [structuralFilter, setStructuralFilter] = useState('PAINS');
  const [gateOnStructuralFilter, setGateOnStructuralFilter] = useState(false);
  const [filterCatalogs, setFilterCatalogs] = useState<FilterCatalog[] | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [pollingJobId, setPollingJobId] = useState<string | null>(null);
  const [pollingStatus, setPollingStatus] = useState<string | null>(null);
  const [job, setJob] = useState<PrefilterJob | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const prefilterResultAccessors: Record<string, SortAccessor<PrefilterResult>> = {
    ID: r => r.compound_id,
    SCORE_P: r => r.score_p,
    MW: r => r.mw,
    LOGP: r => r.logp,
    'ROT.BONDS': r => r.rotatable_bonds,
    'ΔG (KCAL/MOL)': r => r.delta_g_kcal_mol,
    'PAINS (ВЛАСТИВОСТІ)': r => r.pains_alert?.type ?? null,
    'PAINS (SMARTS)': r => r.pains_smarts_alert?.type ?? null,
    'TARGET SIM': r => r.target_similarity,
  };
  const prefilterResultSort = useTableSort<PrefilterResult>(job?.results ?? [], prefilterResultAccessors);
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

  useEffect(() => {
    if (!useTargetAware || targetMode !== 'curated' || curatedTargets) return;
    apiClient.get('/pharma/prefilter/curated-targets')
      .then(r => setCuratedTargets(r.data.targets ?? []))
      .catch(() => setCuratedTargets([]));
  }, [useTargetAware, targetMode, curatedTargets]);

  useEffect(() => {
    apiClient.get('/pharma/prefilter/filter-catalogs')
      .then(r => setFilterCatalogs(r.data.catalogs ?? []))
      .catch(() => setFilterCatalogs([]));
  }, []);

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
    setShowRejectionLog(false);
    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('min_score', minScore);
    formData.append('top_k', topK);
    formData.append('pharmacophore_dim_n', dimN);
    formData.append('target_pocket_volume_angstrom3', pocketVolume);
    if (useTargetAware && targetMode === 'curated' && curatedTargetKey) {
      formData.append('curated_target', curatedTargetKey);
      formData.append('target_similarity_weight', targetWeight);
    } else if (useTargetAware && targetMode === 'custom' && refActiveSmiles.trim()) {
      formData.append('reference_active_smiles', refActiveSmiles);
      formData.append('target_similarity_weight', targetWeight);
    }
    if (detailedRejectionLog) {
      formData.append('detailed_rejection_log', 'true');
    }
    formData.append('cascade_depth', cascadeDepth);
    formData.append('structural_filter', structuralFilter);
    if (gateOnStructuralFilter) {
      formData.append('gate_on_structural_filter', 'true');
    }
    if (certify) {
      formData.append('certify', 'true');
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

  // K-270: real RDKit 3D-conformer export for docking hand-off (Vina/Gnina/
  // Glide) -- see core/prefilter_docking_bridge.py for the honest scope
  // boundary (3D geometry, NOT AutoDock-ready PDBQT).
  async function handleDockingExport() {
    if (!job) return;
    setDockingExporting(true);
    setDockingExportError(null);
    try {
      const r = await apiClient.get(`/pharma/prefilter/jobs/${job.job_id}/docking-export`, {
        responseType: 'blob',
      });
      const attempted = r.headers['x-docking-attempted'];
      const succeeded = r.headers['x-docking-succeeded'];
      const failed = r.headers['x-docking-failed'];
      const blob = new Blob([r.data], { type: 'chemical/x-mdl-sdfile' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `prefilter_${job.job_id.slice(0, 8)}_docking.sdf`;
      a.click();
      URL.revokeObjectURL(url);
      if (failed && failed !== '0') {
        setDockingExportError(
          `Експортовано ${succeeded}/${attempted} -- ${failed} сполук(и) RDKit не зміг тривимірно вбудувати (не відкинуто мовчки, лише пропущено у файлі).`
        );
      }
    } catch (err: unknown) {
      setDockingExportError(extractApiError(err, 'Не вдалось експортувати структури для докінгу'));
    } finally {
      setDockingExporting(false);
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
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,.csv.gz,.gz,.txt"
            onChange={e => setSelectedFile(e.target.files?.[0] ?? null)}
            disabled={submitting || !!pollingJobId}
            style={{ display: 'none' }}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={submitting || !!pollingJobId}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem',
              background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600,
              cursor: (submitting || !!pollingJobId) ? 'default' : 'pointer',
              opacity: (submitting || !!pollingJobId) ? 0.5 : 1,
            }}
          >
            <Upload size={13} /> ОБРАТИ ФАЙЛ
          </button>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: selectedFile ? 'var(--text-secondary)' : 'var(--text-dim)' }}>
            {selectedFile ? `${selectedFile.name} · ${(selectedFile.size / 1024).toFixed(1)} КБ` : 'Файл не обрано'}
          </span>
        </div>

        {/* K-265: screening profile -- researcher chooses which cascade
            stages to run (speed vs ranking granularity trade-off, always
            explicit, never silently applied). */}
        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.4rem' }}>
          ПРОФІЛЬ СКРИНІНГУ
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
          {([
            { key: 'stage0_only', title: 'ШВИДКИЙ', desc: 'Лише Stage 0 (структурний гейт). Без числового ранжування — score_p=1.0 для всіх виживших. Найшвидший, для дуже великих бібліотек.' },
            { key: 'stage0_1', title: 'СТАНДАРТНИЙ', desc: 'Stage 0 → Stage 1 (Hilbert-Tree). Реальний амплітудний score, без 3D-уточнення/ΔG.' },
            { key: 'full', title: 'ПОВНИЙ', desc: 'Stage 0 → 1 → 2 (Entropic Tensor) (+ Stage 3, якщо увімкнено Target-Aware). Повне ранжування з ΔG.' },
          ] as const).map(p => (
            <label
              key={p.key}
              title={p.desc}
              style={{
                display: 'block', cursor: 'pointer', padding: '0.6rem 0.75rem',
                border: `1px solid ${cascadeDepth === p.key ? 'var(--mint)' : 'var(--border)'}`,
                background: cascadeDepth === p.key ? 'var(--bg-void)' : 'transparent',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.3rem' }}>
                <input type="radio" name="cascade-depth" checked={cascadeDepth === p.key}
                       onChange={() => setCascadeDepth(p.key)} disabled={submitting || !!pollingJobId} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>{p.title}</span>
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.5 }}>{p.desc}</div>
            </label>
          ))}
        </div>

        {/* K-265: structural filter catalog choice -- real, named RDKit
            FilterCatalogs, informational by default. */}
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
          <div style={{ minWidth: '260px' }}>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>СТРУКТУРНИЙ ФІЛЬТР</div>
            <select
              value={structuralFilter}
              onChange={e => setStructuralFilter(e.target.value)}
              disabled={submitting || !!pollingJobId || !filterCatalogs}
              style={inputStyle}
              title={filterCatalogs?.find(c => c.key === structuralFilter)?.description}
            >
              {(filterCatalogs ?? [{ key: 'PAINS', description: '' }]).map(c => (
                <option key={c.key} value={c.key}>{c.key}</option>
              ))}
            </select>
          </div>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}
            title="За замовчуванням фільтр лише інформаційний (показується для кожної виживши сполуки). Увімкніть, щоб Stage 0 РЕАЛЬНО відсіював сполуки зі збігом у цьому каталозі."
          >
            <input type="checkbox" checked={gateOnStructuralFilter} onChange={e => setGateOnStructuralFilter(e.target.checked)} disabled={submitting || !!pollingJobId} />
            Використати як реальний гейт (не лише інформаційно)
          </label>
        </div>
        {filterCatalogs && (
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', marginBottom: '0.9rem', marginTop: '-0.5rem' }}>
            {filterCatalogs.find(c => c.key === structuralFilter)?.description}
          </div>
        )}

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
            Оберіть реальні активні сполуки для ВАШОЇ мішені — або зі списку вже курованих мішеней (K-260), або власним списком SMILES.
            Після Stage 2 кожен виживший кандидат порівнюється реальною 2D Tanimoto-подібністю (RDKit Morgan fingerprints) з найближчою референсною сполукою,
            і фінальний бал змішується: <code>score = вага·similarity + (1-вага)·score_stage2</code>. Кандидат може бути відхилений і на цьому кроці, якщо після змішування впаде нижче MIN_SCORE.
          </p>
          <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'flex-start', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', background: 'var(--bg-void)', border: '1px solid var(--amber)', padding: '0.5rem' }}>
            <span>⚠</span>
            <span>
              Навіть для курованих мішеней платформа не гарантує ранжування — лише 32/137 незалежно перевірені на DUD-E/LIT-PCBA (бейдж нижче).
              Для власного списку платформа НЕ перевіряє, чи ваші референсні сполуки справді активні — якість результату повністю залежить від вашого вибору.
              Висока вага (&gt;0.7) може суттєво переупорядкувати результати на користь структурної схожості з референсами, аж до придушення сигналу Stage 0-2.
              Рішення про застосування і вагу приймаєте ви самі.
            </span>
          </div>
          {useTargetAware && (
            <>
              <div style={{ display: 'flex', gap: '1rem', marginBottom: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer' }}>
                  <input type="radio" name="target-mode" checked={targetMode === 'curated'} onChange={() => setTargetMode('curated')} disabled={submitting || !!pollingJobId} />
                  КУРИОВАНА МІШЕНЬ
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer' }}>
                  <input type="radio" name="target-mode" checked={targetMode === 'custom'} onChange={() => setTargetMode('custom')} disabled={submitting || !!pollingJobId} />
                  ВЛАСНИЙ СПИСОК
                </label>
              </div>

              {targetMode === 'curated' ? (
                <>
                  <input
                    type="text"
                    placeholder="Пошук мішені (напр. egfr, kinase, receptor)…"
                    value={curatedSearch}
                    onChange={e => setCuratedSearch(e.target.value)}
                    disabled={submitting || !!pollingJobId}
                    style={{ ...inputStyle, marginBottom: '0.4rem' }}
                  />
                  <select
                    value={curatedTargetKey}
                    onChange={e => setCuratedTargetKey(e.target.value)}
                    disabled={submitting || !!pollingJobId || !curatedTargets}
                    style={{ ...inputStyle, marginBottom: '0.5rem' }}
                    size={6}
                  >
                    <option value="">{curatedTargets ? '— оберіть мішень —' : 'Завантаження списку…'}</option>
                    {(curatedTargets ?? [])
                      .filter(t => !curatedSearch.trim()
                        || t.key.includes(curatedSearch.trim().toLowerCase())
                        || t.target_name.toLowerCase().includes(curatedSearch.trim().toLowerCase()))
                      .map(t => (
                        <option key={t.key} value={t.key}>
                          {t.externally_validated ? '✓' : '○'} {t.key.toUpperCase()} — {t.target_name} ({t.n_compounds} реф. сполук)
                        </option>
                      ))}
                  </select>
                  {curatedTargetKey && curatedTargets && (() => {
                    const t = curatedTargets.find(x => x.key === curatedTargetKey);
                    if (!t) return null;
                    const litpcba = t.benchmarks_tested.includes('LIT-PCBA');
                    const color = litpcba ? 'var(--mint)' : t.externally_validated ? 'var(--amber)' : 'var(--text-dim)';
                    const label = litpcba
                      ? `✓ Зовнішньо перевірено на DUD-E + LIT-PCBA (AUC=${t.auc_after_fix?.toFixed(3)})`
                      : t.externally_validated
                        ? `⚠ Перевірено лише на DUD-E (AUC=${t.auc_after_fix?.toFixed(3)}) — не перехресно перевірено на менш упередженому бенчмарку`
                        : '○ Ця мішень НЕ перевірена зовнішньо — сирий сигнал подібності, якість ранжування не підтверджена';
                    return (
                      <div style={{ background: 'var(--bg-void)', border: `1px solid ${color}`, padding: '0.5rem 0.75rem', marginBottom: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color }}>
                        {label}
                      </div>
                    );
                  })()}
                </>
              ) : (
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
                  <div style={{ marginBottom: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                    Приклад: якщо ви досліджуєте аналоги саліцилової кислоти, вкажіть саліцилову кислоту (<code>OC(=O)c1ccccc1O</code>) як референс — сполуки, структурно
                    близькі до неї (напр. аспірин), отримають вищий бал, ніж структурно непов&apos;язані (напр. кофеїн).
                  </div>
                </>
              )}

              <div style={{ maxWidth: '220px' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ВАГА СХОЖОСТІ (0-1, за замовч. 0.5)</div>
                <input type="number" step="0.05" min="0" max="1" value={targetWeight} onChange={e => setTargetWeight(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
              </div>
            </>
          )}
        </div>

        {/* K-262: opt-in detailed rejection log */}
        <label
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
          title="Замість лише агрегованої воронки — конкретна причина відхилення для кожної сполуки (до 500 записів). Сповільнює обробку."
        >
          <input type="checkbox" checked={detailedRejectionLog} onChange={e => setDetailedRejectionLog(e.target.checked)} disabled={submitting || !!pollingJobId} />
          ДЕТАЛЬНИЙ ЖУРНАЛ ВІДХИЛЕНЬ (сповільнює обробку)
        </label>

        {/* K-276: opt-in EU AI Act Article 9 assessment/certificate */}
        <label
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
          title="Реальна оцінка ризиків за статтею 9 Регламенту ЄС про штучний інтелект і, якщо система відповідає вимогам, реальний сертифікат з незмінним хешем. Ніколи не впливає на воронку відсіву чи результати каскаду."
        >
          <input type="checkbox" checked={certify} onChange={e => setCertify(e.target.checked)} disabled={submitting || !!pollingJobId} />
          СЕРТИФІКАЦІЯ EU AI ACT (СТАТТЯ 9)
        </label>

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
          Обов&apos;язкові колонки: smiles. Опційно: id (інакше автогенерується), n/pharmacophore_dim_n (перевизначає PHARMACOPHORE_DIM_N для конкретного рядка). До 5 000 000 рядків, ≤500 МБ — обробка потокова (K-264), пам&apos;ять не залежить від розміру файлу.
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

          {job.audit_hash && (
            <div
              title="Той самий job з тими самими вхідними даними завжди дає той самий хеш — це підтвердження відтворюваності ЦЬОГО запуску, НЕ сертифікат і не гарантія регуляторної відповідності."
              style={{
                display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem',
                background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem',
                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', cursor: 'help',
              }}
            >
              <span style={{ color: 'var(--text-secondary)', fontWeight: 700 }}>ХЕШ АУДИТУ</span>
              <span style={{ wordBreak: 'break-all' }}>{job.audit_hash}</span>
              <button
                onClick={() => navigator.clipboard?.writeText(job.audit_hash ?? '')}
                style={{ marginLeft: 'auto', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', padding: '0.2rem 0.4rem' }}
              >
                КОПІЮВАТИ
              </button>
            </div>
          )}

          {job.eu_ai_act_certificate && (
            <div
              style={{
                marginBottom: '0.75rem', padding: '0.6rem 0.75rem',
                background: 'var(--bg-void)',
                border: `1px solid ${job.eu_ai_act_certificate.compliant === false ? 'var(--amber)' : 'var(--mint)'}`,
                fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                color: job.eu_ai_act_certificate.compliant === false ? 'var(--amber)' : 'var(--text-secondary)',
              }}
            >
              {job.eu_ai_act_certificate.compliant === false ? (
                <>
                  <span style={{ fontWeight: 700 }}>EU AI ACT — НЕ ВІДПОВІДАЄ</span>{' '}
                  (score={job.eu_ai_act_certificate.overall_score}, провалені перевірки:{' '}
                  {(job.eu_ai_act_certificate.failed_checks ?? []).join(', ')})
                </>
              ) : (
                <>
                  <span style={{ color: 'var(--mint)', fontWeight: 700 }}>EU AI ACT СЕРТИФІКАТ (СТАТТЯ 9)</span>
                  {' '}#{job.eu_ai_act_certificate.certificate_id} — ризик: {job.eu_ai_act_certificate.risk_level},
                  {' '}score={job.eu_ai_act_certificate.overall_score}
                  <div style={{ wordBreak: 'break-all', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                    hash: {job.eu_ai_act_certificate.immutable_hash}
                  </div>
                </>
              )}
            </div>
          )}

          {job.results && job.results.length > 0 && (
            <div style={{ marginBottom: '0.75rem' }}>
              <button
                onClick={handleDockingExport}
                disabled={dockingExporting}
                title="Реальна 3D-конформація (RDKit ETKDG + MMFF94/UFF) для топ-50 виживших -- НЕ готовий до AutoDock PDBQT-файл. Доконвертуйте: obabel out.sdf -O out.pdbqt -m (OpenBabel) або AutoDockTools перед Vina/Gnina/Glide."
                style={{
                  display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem',
                  background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--cyan)',
                  fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 600,
                  cursor: dockingExporting ? 'default' : 'pointer', opacity: dockingExporting ? 0.6 : 1,
                }}
              >
                {dockingExporting ? <Loader2 size={13} /> : <Download size={13} />} ЕКСПОРТ ДЛЯ ДОКІНГУ (3D SDF)
              </button>
              <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                Реальна 3D-конформація (RDKit), не готовий PDBQT-файл — доконвертуйте власним OpenBabel/AutoDockTools перед Vina/Gnina/Glide.
              </div>
              {dockingExportError && (
                <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
                  {dockingExportError}
                </div>
              )}
            </div>
          )}

          {job.results && job.results.length > 0 ? (() => {
            const showTargetSim = !!job.request_params?.reference_active_count || !!job.request_params?.curated_target;
            const chosenFilter = (job.request_params as { structural_filter?: string } | null)?.structural_filter;
            const showStructuralFilterCol = !!chosenFilter && chosenFilter !== 'PAINS';
            const headers = ['', 'ID', 'SCORE_P', 'MW', 'LOGP', 'ROT.BONDS', 'ΔG (KCAL/MOL)', 'PAINS (ВЛАСТИВОСТІ)', 'PAINS (SMARTS)'];
            if (showStructuralFilterCol) headers.push(chosenFilter!.toUpperCase());
            if (showTargetSim) headers.push('TARGET SIM');
            return (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {headers.map(h => (
                      h === '' || !prefilterResultAccessors[h] ? (
                        <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                      ) : (
                        <SortableTh
                          key={h} label={h} sortKey={h}
                          activeKey={prefilterResultSort.sortKey} dir={prefilterResultSort.sortDir} onSort={prefilterResultSort.toggleSort}
                          style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                        />
                      )
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {prefilterResultSort.sorted.map(r => (
                    <tr key={r.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.3rem 0.5rem' }}>
                        <MoleculeStructure
                          smiles={r.smiles}
                          size={36}
                          title={r.compound_id}
                          highlightAtoms={
                            r.pains_smarts_alert?.type === 'PAINS_SMARTS_MATCH'
                              ? r.pains_smarts_alert.matched_atom_indices
                              : r.structural_filter_alert?.type?.endsWith('_MATCH')
                                ? r.structural_filter_alert.matched_atom_indices
                                : undefined
                          }
                        />
                      </td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)', fontWeight: 600 }}>{r.compound_id}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{r.score_p.toFixed(4)}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.mw ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.logp ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.rotatable_bonds ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.delta_g_kcal_mol != null ? r.delta_g_kcal_mol.toFixed(4) : '—'}</td>
                      <td
                        title="Наближення за фізичними властивостями (MW/LogP/HBD/HBA/rot.bonds) — ~30-50% хибно-позитивних (K-254)"
                        style={{ padding: '0.4rem 0.5rem', color: r.pains_alert ? PAINS_COLOR(r.pains_alert.type) : 'var(--text-dim)' }}
                      >
                        {r.pains_alert?.type ?? '—'}
                      </td>
                      <td
                        title={
                          r.pains_smarts_alert?.description
                            ? `Реальний SMARTS-збіг (RDKit FilterCatalog, 480 патернів Baell & Holloway 2010): ${r.pains_smarts_alert.description}`
                            : r.pains_smarts_alert?.available === false
                              ? 'RDKit недоступний — перевірку не виконано'
                              : 'Реальна підструктурна перевірка (RDKit FilterCatalog) — жодного збігу'
                        }
                        style={{
                          padding: '0.4rem 0.5rem',
                          color: !r.pains_smarts_alert || r.pains_smarts_alert.available === false
                            ? 'var(--text-dim)'
                            : PAINS_COLOR(r.pains_smarts_alert.type === 'PAINS_SMARTS_MATCH' ? 'MATCH' : 'NONE'),
                        }}
                      >
                        {!r.pains_smarts_alert
                          ? '—'
                          : r.pains_smarts_alert.available === false
                            ? 'н/д'
                            : r.pains_smarts_alert.type === 'PAINS_SMARTS_MATCH'
                              ? 'MATCH'
                              : 'NONE'}
                      </td>
                      {showStructuralFilterCol && (
                        <td
                          title={
                            r.structural_filter_alert?.description
                              ? `Реальний SMARTS-збіг (RDKit FilterCatalog "${chosenFilter}"): ${r.structural_filter_alert.description}`
                              : r.structural_filter_alert?.available === false
                                ? 'RDKit недоступний — перевірку не виконано'
                                : `Реальна підструктурна перевірка (RDKit FilterCatalog "${chosenFilter}") — жодного збігу`
                          }
                          style={{
                            padding: '0.4rem 0.5rem',
                            color: !r.structural_filter_alert || r.structural_filter_alert.available === false
                              ? 'var(--text-dim)'
                              : PAINS_COLOR(r.structural_filter_alert.type?.endsWith('_MATCH') ? 'MATCH' : 'NONE'),
                          }}
                        >
                          {!r.structural_filter_alert
                            ? '—'
                            : r.structural_filter_alert.available === false
                              ? 'н/д'
                              : r.structural_filter_alert.type?.endsWith('_MATCH')
                                ? 'MATCH'
                                : 'NONE'}
                        </td>
                      )}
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

          {job.rejection_log && job.rejection_log.length > 0 && (
            <div style={{ marginTop: '0.9rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.5rem' }}>
                <button
                  onClick={() => setShowRejectionLog(v => !v)}
                  style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-secondary)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', padding: '0.3rem 0.6rem' }}
                >
                  {showRejectionLog ? '▾' : '▸'} ЖУРНАЛ ВІДХИЛЕНЬ ({job.rejection_log.length}{job.rejection_log.length >= 500 ? '+, обмежено 500' : ''})
                </button>
                <button
                  onClick={() => {
                    const rows = [['compound_id', 'smiles', 'stage', 'reason'],
                      ...(job.rejection_log ?? []).map(e => [e.compound_id, e.smiles, e.stage, e.reason])];
                    const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
                    const blob = new Blob([csv], { type: 'text/csv' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url; a.download = `rejection_log_${job.job_id.slice(0, 8)}.csv`;
                    a.click();
                    URL.revokeObjectURL(url);
                  }}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'none', border: '1px solid var(--border)', color: 'var(--cyan)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.3rem 0.6rem' }}
                >
                  <Download size={11} /> ЗАВАНТАЖИТИ CSV
                </button>
              </div>
              {showRejectionLog && (
                <div style={{ overflowX: 'auto', maxHeight: '360px', overflowY: 'auto', border: '1px solid var(--border)' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)', position: 'sticky', top: 0, background: 'var(--bg-panel)' }}>
                        <th style={{ textAlign: 'left', padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>ID</th>
                        <th style={{ textAlign: 'left', padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>STAGE</th>
                        <th style={{ textAlign: 'left', padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>ПРИЧИНА</th>
                      </tr>
                    </thead>
                    <tbody>
                      {job.rejection_log.map((e, i) => (
                        <tr key={`${e.compound_id}-${e.stage}-${i}`} style={{ borderBottom: '1px solid var(--border)' }}>
                          <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-primary)' }}>{e.compound_id}</td>
                          <td style={{ padding: '0.3rem 0.5rem', color: 'var(--amber)' }}>{e.stage}</td>
                          <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-secondary)' }}>{e.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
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
