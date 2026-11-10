'use client';

/**
 * K-340 (21.09.2026, audit/findings/K.md): перший UI для Об'єднаного
 * 9-етапного конвеєра (K-294/K-304) -- раніше цей ендпоінт мав рівні
 * 1-3 готовності (ядро/API/CLI+MCP, K-336), але 0% UI, той самий клас
 * прогалини, що вже колись закрили для /prefilter (K-254). Партнер
 * прямо попросив: "Зробити повноцінну UI-сторінку для Об'єднаного
 * 9-етапного конвеєра" (після плутанини — опис /prefilter коректно
 * каже "3 етапи", бо це справді окрема, вужча фіча).
 *
 * Патерн повторює /prefilter (K-254) буквально: завантаження CSV разом
 * із запуском -> job_id -> опитування -> воронка + результати. Реальна
 * відмінність -- Stage 3-8 додають повний Discovery-профіль (ADMET/
 * IC50/потенцію/EU AI Act) на вижилих кандидатах, тож результати й
 * форма параметрів багатші, а Target-Aware Tanimoto тут лише
 * куратована мішень (unified-ендпоінт не приймає власний SMILES-
 * список, на відміну від /prefilter).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Clock, Download, Layers, Loader2, Upload } from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { MoleculeStructure } from '@/components/MoleculeStructure';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';
import { PrecognitionDisclosure, type PrecognitionDisclosureData } from '@/components/PrecognitionDisclosure';

const RISK_RANK: Record<string, number> = { LOW: 0, MEDIUM: 1, HIGH: 2 };

// ─── Types (matching api/routes/pharma_unified_pipeline.py + api/utils/unified_pipeline_jobs.py exactly) ───

interface UnifiedResult {
  compound_id: string;
  smiles: string;
  score: number;
  mw: number | null;
  logp: number | null;
  delta_g_kcal_mol: number | null;
  target_similarity: number | null;
  binding_affinity_kcal_mol: number | null;
  ic50_nm: number | null;
  pic50: number | null;
  potency_class: string | null;
  herg_risk: string | null;
  herg_risk_source: string | null;
  cyp3a4_risk: string | null;
  qed_score: number | null;
  sa_score: number | null;
  novelty_score: number | null;
  hepatotoxicity_risk: string | null;
  bbb_class: string | null;
  is_pareto_optimal: boolean | null;
  pains_alert: { type: string; count: number; details: string[] } | null;
}

interface FilterCatalog {
  key: string;
  description: string;
}

interface CuratedTarget {
  key: string;
  target_name: string;
  n_compounds: number | null;
  externally_validated: boolean;
  benchmarks_tested: string[];
  auc_after_fix: number | null;
}

interface RejectionLogEntry {
  compound_id: string;
  smiles: string;
  stage: string;
  reason: string;
}

interface UnifiedJob {
  status: string;
  job_id: string;
  source_filename?: string;
  target?: string | null;
  total_input?: number;
  stage0_survivors?: number | null;
  stage1_survivors?: number | null;
  stage2_survivors?: number | null;
  total_retained?: number;
  mean_score?: number | null;
  p50_score?: number | null;
  p90_score?: number | null;
  p99_score?: number | null;
  holomisha_certainty?: number | null;
  audit_hash?: string | null;
  rejection_log?: RejectionLogEntry[] | null;
  precognition_applied?: boolean;
  precognition_disclosure?: PrecognitionDisclosureData | null;
  pareto_optimal_count?: number | null;
  stage_times_ms?: Record<string, number> | null;
  // K-399 (23.09.2026, audit/findings/K.md): score_and_enrich_compounds()
  // (shared with /discover's Discovery Pipeline) always computes these --
  // this job record previously discarded them, so this pipeline's callers
  // never got the same honest "amplitude term doesn't discriminate
  // between compounds" disclosure /discover already shows.
  amplitude?: number | null;
  amplitude_saturated?: boolean | null;
  amplitude_note?: string | null;
  // K-340: unified pipeline reuses Discovery's own cert shape (api/routes/
  // pharma_discovery.py::cert_dict), NOT prefilter's richer risk_level/
  // overall_score/failed_checks shape -- only ever populated when the
  // Article 9 assessment is compliant; stays null otherwise (no separate
  // "non-compliant" object like prefilter has).
  eu_ai_act_certificate?: {
    certificate_id?: string; compliance_standards?: string[];
    immutable_hash?: string; issued_at?: string; fda_ema_note?: string;
  } | null;
  error?: string | null;
  created_at?: string | null;
  results?: UnifiedResult[];
}

interface UnifiedJobHistoryEntry {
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

const RISK_COLOR: Record<string, string> = { LOW: 'var(--mint)', MEDIUM: 'var(--amber)', HIGH: 'var(--red)' };
const PAINS_COLOR = (type: string) => (type === 'NONE' ? 'var(--mint)' : 'var(--red)');

const STAGE_TIME_LABELS: Record<string, string> = {
  prefilter_cascade_ms: 'STAGE 0-2 (КАСКАД)',
  amplitude_ms: 'STAGE 3 (O(1))',
  target_similarity_ms: 'STAGE 4 (TANIMOTO)',
  scoring_ms: 'STAGE 5 (SCORING)',
  holomisha_ms: 'STAGE 6 (HOLOMISHA)',
  admet_ms: 'STAGE 7 (ADMET)',
  certification_ms: 'STAGE 8 (СЕРТИФІКАЦІЯ)',
};

export default function UnifiedPipelinePage() {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [minScore, setMinScore] = useState('0.85');
  const [topK, setTopK] = useState('100');
  const [dimN, setDimN] = useState('78');
  const [pocketVolume, setPocketVolume] = useState('250');
  const [qubits, setQubits] = useState('1023');

  // K-260 (same curated-target source as /prefilter): unified endpoint
  // only accepts the curated key, no custom SMILES-list mode.
  const [useTarget, setUseTarget] = useState(false);
  const [curatedTargets, setCuratedTargets] = useState<CuratedTarget[] | null>(null);
  const [curatedTargetKey, setCuratedTargetKey] = useState('');
  const [curatedSearch, setCuratedSearch] = useState('');

  const [cascadeDepth, setCascadeDepth] = useState<'stage0_only' | 'stage0_1' | 'full'>('full');
  const [structuralFilter, setStructuralFilter] = useState('PAINS');
  const [gateOnStructuralFilter, setGateOnStructuralFilter] = useState(false);
  const [filterCatalogs, setFilterCatalogs] = useState<FilterCatalog[] | null>(null);

  const [detailedRejectionLog, setDetailedRejectionLog] = useState(false);
  const [showRejectionLog, setShowRejectionLog] = useState(false);
  const [certify, setCertify] = useState(false);
  const [precognitionPresample, setPrecognitionPresample] = useState(false);
  const [paretoSelect, setParetoSelect] = useState(false);
  // K-452 (03.10.2026, site/CLI identical-tools audit): the backend
  // (api/routes/pharma_unified_pipeline.py) and aqoe-cli's `aqoe unified`
  // have had soft-margin Stage 0 gating since K-298/K-384, but this page
  // never exposed it -- defaulting true/0.15 here matches both, so a
  // visitor who never touches this stays on the exact same behavior as
  // before this change.
  const [softMarginGating, setSoftMarginGating] = useState(true);
  const [softMarginThreshold, setSoftMarginThreshold] = useState('0.15');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [pollingJobId, setPollingJobId] = useState<string | null>(null);
  const [pollingStatus, setPollingStatus] = useState<string | null>(null);
  const [job, setJob] = useState<UnifiedJob | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const resultAccessors: Record<string, SortAccessor<UnifiedResult>> = {
    ID: r => r.compound_id,
    SCORE: r => r.score,
    'BINDING (KCAL/MOL)': r => r.binding_affinity_kcal_mol,
    'IC50 (NM)': r => r.ic50_nm,
    PIC50: r => r.pic50,
    'ПОТЕНЦІЯ': r => r.potency_class,
    QED: r => r.qed_score,
    hERG: r => (r.herg_risk ? RISK_RANK[r.herg_risk] ?? -1 : null),
    'ГЕПАТОТОКС.': r => (r.hepatotoxicity_risk ? RISK_RANK[r.hepatotoxicity_risk] ?? -1 : null),
    'ГЕБ': r => r.bbb_class,
    'TARGET SIM': r => r.target_similarity,
    PARETO: r => r.is_pareto_optimal,
  };
  const resultSort = useTableSort<UnifiedResult>(job?.results ?? [], resultAccessors);
  const pollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [history, setHistory] = useState<UnifiedJobHistoryEntry[] | null>(null);
  const [historyLoading, setHistoryLoading] = useState(false);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const r = await apiClient.get('/pharma/discovery/unified/jobs', { params: { limit: 10 } });
      setHistory(r.data.jobs ?? []);
    } catch {
      setHistory(null);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => { loadHistory(); }, [loadHistory]);

  useEffect(() => {
    if (!useTarget || curatedTargets) return;
    apiClient.get('/pharma/prefilter/curated-targets')
      .then(r => setCuratedTargets(r.data.targets ?? []))
      .catch(() => setCuratedTargets([]));
  }, [useTarget, curatedTargets]);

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
      const r = await apiClient.get(`/pharma/discovery/unified/jobs/${jobId}`);
      setPollingStatus(r.data.status);
      if (r.data.status === 'completed' || r.data.status === 'failed') {
        stopPolling();
        setJob(r.data as UnifiedJob);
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
      const r = await apiClient.get(`/pharma/discovery/unified/jobs/${jobId}`);
      if (r.data.status === 'completed' || r.data.status === 'failed') {
        setJob(r.data as UnifiedJob);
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
    formData.append('qubits', qubits);
    if (useTarget && curatedTargetKey) {
      formData.append('target', curatedTargetKey);
    }
    formData.append('cascade_depth', cascadeDepth);
    formData.append('structural_filter', structuralFilter);
    if (gateOnStructuralFilter) formData.append('gate_on_structural_filter', 'true');
    // K-452: unlike the other toggles here, this one has a non-false
    // backend default (True) -- sent explicitly either way so unchecking
    // it on this page can actually turn it off, not just "omit and get
    // the default back".
    formData.append('soft_margin_gating', String(softMarginGating));
    if (softMarginGating) formData.append('soft_margin_threshold', softMarginThreshold);
    if (detailedRejectionLog) formData.append('detailed_rejection_log', 'true');
    if (certify) formData.append('certify', 'true');
    if (precognitionPresample) formData.append('precognition_presample', 'true');
    if (paretoSelect) formData.append('pareto_select', 'true');
    try {
      const r = await apiClient.post('/pharma/discovery/unified/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const jobId = r.data.job_id as string;
      setPollingJobId(jobId);
      setPollingStatus(r.data.job_status ?? 'queued');
      loadHistory();
      stopPolling();
      pollIntervalRef.current = setInterval(() => { pollJob(jobId); }, 2500);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалось запустити конвеєр'));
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
    { label: 'STAGE 2 (ENTROPIC TENSOR)', value: job.stage2_survivors?.toLocaleString() ?? '—' },
    { label: 'STAGE 3-8 (DISCOVERY)', value: job.total_retained?.toLocaleString() ?? '—' },
    { label: 'HOLOMISHA CERTAINTY', value: job.holomisha_certainty != null ? job.holomisha_certainty.toFixed(3) : '—' },
  ] : [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Layers size={16} style={{ color: 'var(--cyan)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            ОБ&apos;ЄДНАНИЙ 9-ЕТАПНИЙ КОНВЕЄР
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="unified-pipeline" />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Той самий каскад, що й <b style={{ color: 'var(--text-secondary)' }}>ПРЕФІЛЬТР</b> (Stage 0-2: Zero-IO → Hilbert-Tree → Entropic Tensor),
          але без ручного перенесення виживших у Discovery — Stage 3-8 запускаються автоматично на кандидатах, що вижили каскад:
          <b style={{ color: 'var(--text-secondary)' }}> Stage 3</b> O(1)-оракул →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 4</b> Target-Aware Tanimoto (опційно) →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 5</b> композитний скор →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 6</b> holomisha Ψ доказ →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 7</b> повний ADMET (IC50/pIC50/QED/potency/hERG/CYP3A4/DILI/BBB) →
          <b style={{ color: 'var(--text-secondary)' }}> Stage 8</b> опційна EU AI Act сертифікація.
          Платите обчислювальний час лише за реально вижилих кандидатів каскаду (K-294/K-304), не за всю вхідну партію.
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

        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.4rem' }}>ГЛИБИНА КАСКАДУ (STAGE 0-2)</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
          {([
            { key: 'stage0_only', title: 'ШВИДКИЙ', desc: 'Лише Stage 0 (структурний гейт). Stage 3-8 усе одно рахуються на виживших, лише без 3D/ΔG-уточнення каскаду.' },
            { key: 'stage0_1', title: 'СТАНДАРТНИЙ', desc: 'Stage 0 → Stage 1 (Hilbert-Tree). Без 3D-уточнення/ΔG у каскаді.' },
            { key: 'full', title: 'ПОВНИЙ', desc: 'Stage 0 → 1 → 2 (Entropic Tensor). Повне ранжування каскаду з ΔG перед Discovery.' },
          ] as const).map(p => (
            <label
              key={p.key}
              title={p.desc}
              style={{
                display: 'block', cursor: 'pointer', padding: '0.6rem 0.75rem',
                border: `1px solid ${cascadeDepth === p.key ? 'var(--cyan)' : 'var(--border)'}`,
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
            title="За замовчуванням фільтр лише інформаційний. Увімкніть, щоб Stage 0 РЕАЛЬНО відсіював сполуки зі збігом у цьому каталозі."
          >
            <input type="checkbox" checked={gateOnStructuralFilter} onChange={e => setGateOnStructuralFilter(e.target.checked)} disabled={submitting || !!pollingJobId} />
            Використати як реальний гейт
          </label>
        </div>

        {/* K-452 (03.10.2026): той самий Stage 0 soft-margin gate, що вже
            є в CLI (aqoe unified --soft-margin-gating) й на бекенді з
            K-298/K-384 -- типово увімкнено, тож нічого не змінюється для
            тих, хто цей блок не торкає. */}
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', paddingBottom: '0.5rem' }}
            title="Stage 0 м'яко пропускає сполуки, що трохи не дотягують до жорсткого порогу Lipinski/score, замість різкого відсікання. Типово увімкнено."
          >
            <input type="checkbox" checked={softMarginGating} onChange={e => setSoftMarginGating(e.target.checked)} disabled={submitting || !!pollingJobId} />
            М&apos;який гейт Stage 0 (soft margin)
          </label>
          {softMarginGating && (
            <div style={{ minWidth: '140px' }}>
              <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ШИРИНА ПОХИБКИ (0-1)</div>
              <input type="number" step="0.01" min="0" max="1" value={softMarginThreshold}
                     onChange={e => setSoftMarginThreshold(e.target.value)} style={inputStyle}
                     disabled={submitting || !!pollingJobId} />
            </div>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>MIN_SCORE (0-1)</div>
            <input type="number" step="0.01" min="0" max="1" value={minScore} onChange={e => setMinScore(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>TOP_K (МАКС. У DISCOVERY)</div>
            <input type="number" min="1" value={topK} onChange={e => setTopK(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId}
                   title="Обмежує кількість Stage-2-виживших, що йдуть у дорожчий Stage 3-8 (ADMET/сертифікація) — не всю вхідну партію." />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>PHARMACOPHORE_DIM_N</div>
            <input type="number" min="1" value={dimN} onChange={e => setDimN(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ОБ&apos;ЄМ КИШЕНІ (Å³)</div>
            <input type="number" min="1" value={pocketVolume} onChange={e => setPocketVolume(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>QUBITS (STAGE 3 ОРАКУЛ)</div>
            <input type="number" min="1" value={qubits} onChange={e => setQubits(e.target.value)} style={inputStyle} disabled={submitting || !!pollingJobId} />
          </div>
        </div>

        {/* K-260: curated target only -- unified endpoint has no custom-SMILES mode */}
        <div style={{ border: '1px solid var(--border)', padding: '0.75rem', marginBottom: '0.75rem' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            <input type="checkbox" checked={useTarget} onChange={e => setUseTarget(e.target.checked)} disabled={submitting || !!pollingJobId} />
            TARGET-AWARE TANIMOTO (опційно, лише куратована мішень)
          </label>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0.5rem 0' }}>
            Stage 4 переранжує виживших Stage 0-2 реальною 2D Tanimoto-подібністю до відомих активних сполук куратованої мішені (K-260).
            На відміну від ПРЕФІЛЬТРУ, тут немає режиму власного списку SMILES — лише куратований каталог.
          </p>
          {useTarget && (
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
            </>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
                 title="Реальна оцінка ризиків за статтею 9 Регламенту ЄС про штучний інтелект і, якщо система відповідає вимогам, реальний сертифікат з незмінним хешем (Stage 8).">
            <input type="checkbox" checked={certify} onChange={e => setCertify(e.target.checked)} disabled={submitting || !!pollingJobId} />
            СЕРТИФІКАЦІЯ EU AI ACT (СТАТТЯ 9)
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
                 title="Stage 5b: багатопараметричний Pareto-відбір (binding/ADMET/synthetic-accessibility/novelty) замість єдиного композитного скору.">
            <input type="checkbox" checked={paretoSelect} onChange={e => setParetoSelect(e.target.checked)} disabled={submitting || !!pollingJobId} />
            PARETO-ВІДБІР (МУЛЬТИПАРАМЕТРИЧНИЙ)
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
                 title="Precognition √N-вибірка перед Stage 0 -- те саме, що й у ПРЕФІЛЬТРІ. Це покриття, не пошук: оцінюється лише √N/N бібліотеки (0,1% при 1 млн), решта не оцінюється зовсім, тож очікувано знаходиться лише така сама частка справжніх активних.">
            <input type="checkbox" checked={precognitionPresample} onChange={e => setPrecognitionPresample(e.target.checked)} disabled={submitting || !!pollingJobId} />
            PRECOGNITION √N-ПРЕ-СЕМПЛІНГ
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}
                 title="Замість лише агрегованої воронки -- конкретна причина відхилення для кожної сполуки на Stage 0-2 (до 500 записів).">
            <input type="checkbox" checked={detailedRejectionLog} onChange={e => setDetailedRejectionLog(e.target.checked)} disabled={submitting || !!pollingJobId} />
            ДЕТАЛЬНИЙ ЖУРНАЛ ВІДХИЛЕНЬ
          </label>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            onClick={handleSubmit}
            disabled={submitting || !!pollingJobId || !selectedFile}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem',
              background: 'var(--mint)', border: 'none', color: '#FFFFFF',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
              cursor: 'pointer', opacity: (submitting || !!pollingJobId || !selectedFile) ? 0.5 : 1,
            }}
          >
            {submitting ? <Loader2 size={13} /> : <Upload size={13} />} ЗАПУСТИТИ КОНВЕЄР
          </button>
          {pollingJobId && (
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
              <Loader2 size={11} /> {pollingStatus ?? 'queued'} — {pollingJobId.slice(0, 8)}…
            </span>
          )}
        </div>
        {error && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{error}</div>}
        <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
          Обов&apos;язкові колонки: smiles. Опційно: id, n/pharmacophore_dim_n. Stage 3-8 рахуються лише на TOP_K-обмеженій підмножині Stage-2-виживших — не на всій вхідній партії.
        </div>
      </div>

      {/* Result */}
      {job && job.status === 'completed' && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>РЕЗУЛЬТАТ КОНВЕЄРА</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
            {funnelStats.map(f => (
              <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{f.value}</div>
              </div>
            ))}
          </div>

          {job.stage_times_ms && (
            <div style={{ marginBottom: '0.9rem' }}>
              <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.4rem' }}>ЧАС ЗА ЕТАПАМИ (МС) — ЖИВО ВИМІРЯНО ЦЬОГО ЗАПУСКУ</div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                {Object.entries(job.stage_times_ms).map(([key, ms]) => (
                  <div key={key} title={STAGE_TIME_LABELS[key] ?? key} style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)',
                    border: '1px solid var(--border-dim)', padding: '0.25rem 0.5rem',
                  }}>
                    {(STAGE_TIME_LABELS[key] ?? key)}: <span style={{ color: 'var(--text-secondary)', fontWeight: 700 }}>{ms.toFixed(1)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {job.audit_hash && (
            <div
              title="Той самий job з тими самими вхідними даними завжди дає той самий хеш — підтвердження відтворюваності ЦЬОГО запуску, НЕ сертифікат."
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
                background: 'var(--bg-void)', border: '1px solid var(--mint)',
                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)',
              }}
            >
              <span style={{ color: 'var(--mint)', fontWeight: 700 }}>EU AI ACT СЕРТИФІКАТ (СТАТТЯ 9)</span>
              {' '}#{job.eu_ai_act_certificate.certificate_id}
              {job.eu_ai_act_certificate.compliance_standards && (
                <> — {job.eu_ai_act_certificate.compliance_standards.join(', ')}</>
              )}
              <div style={{ wordBreak: 'break-all', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                hash: {job.eu_ai_act_certificate.immutable_hash}
              </div>
            </div>
          )}

          <PrecognitionDisclosure disclosure={job.precognition_disclosure} />

          {job.amplitude_note && (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', lineHeight: 1.6, padding: '0.5rem 0.6rem', background: 'var(--bg-void)', border: '1px solid var(--border-dim)' }}>
              ⚠ {job.amplitude_note}
            </div>
          )}

          {job.results && job.results.length > 0 ? (() => {
            const showTargetSim = !!job.target;
            const showPareto = job.pareto_optimal_count != null;
            const headers = ['', 'ID', 'SCORE', 'BINDING (KCAL/MOL)', 'IC50 (NM)', 'PIC50', 'ПОТЕНЦІЯ', 'QED', 'hERG', 'ГЕПАТОТОКС.', 'ГЕБ'];
            if (showTargetSim) headers.push('TARGET SIM');
            if (showPareto) headers.push('PARETO');
            return (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {headers.map(h => (
                      h === '' ? (
                        <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }} />
                      ) : (
                        <SortableTh
                          key={h} label={h} sortKey={h}
                          activeKey={resultSort.sortKey} dir={resultSort.sortDir} onSort={resultSort.toggleSort}
                          style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                        />
                      )
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {resultSort.sorted.map(r => (
                    <tr key={r.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.3rem 0.5rem' }}>
                        <MoleculeStructure smiles={r.smiles} size={36} title={r.compound_id} />
                      </td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)', fontWeight: 600 }}>{r.compound_id}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{r.score.toFixed(4)}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.binding_affinity_kcal_mol ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.ic50_nm ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.pic50 ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.potency_class ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.qed_score ?? '—'}</td>
                      <td
                        title={r.herg_risk_source === 'ml' ? 'Реальна RandomForest-модель (ChEMBL CHEMBL240)' : 'Формула-наближення (MW/LogP/HBD)'}
                        style={{ padding: '0.4rem 0.5rem', color: r.herg_risk ? (RISK_COLOR[r.herg_risk] ?? 'var(--text-dim)') : 'var(--text-dim)' }}
                      >
                        {r.herg_risk ?? '—'}{r.herg_risk_source === 'ml' ? ' (ML)' : ''}
                      </td>
                      <td style={{ padding: '0.4rem 0.5rem', color: r.hepatotoxicity_risk ? (RISK_COLOR[r.hepatotoxicity_risk] ?? 'var(--text-dim)') : 'var(--text-dim)' }}>
                        {r.hepatotoxicity_risk ?? '—'}
                      </td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.bbb_class ?? '—'}</td>
                      {showTargetSim && (
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--cyan)', fontWeight: 600 }}>
                          {r.target_similarity != null ? r.target_similarity.toFixed(4) : '—'}
                        </td>
                      )}
                      {showPareto && (
                        <td style={{ padding: '0.4rem 0.5rem', color: r.is_pareto_optimal ? 'var(--mint)' : 'var(--text-dim)' }}>
                          {r.is_pareto_optimal ? '★' : '—'}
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
              Жодна сполука не пройшла весь конвеєр — див. воронку вище, на якому етапі відсіялось.
            </div>
          )}

          {job.rejection_log && job.rejection_log.length > 0 && (
            <div style={{ marginTop: '0.9rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.5rem' }}>
                <button
                  onClick={() => setShowRejectionLog(v => !v)}
                  style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-secondary)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', padding: '0.3rem 0.6rem' }}
                >
                  {showRejectionLog ? '▾' : '▸'} ЖУРНАЛ ВІДХИЛЕНЬ (Stage 0-2) ({job.rejection_log.length}{job.rejection_log.length >= 500 ? '+, обмежено 500' : ''})
                </button>
                <button
                  onClick={() => {
                    const rows = [['compound_id', 'smiles', 'stage', 'reason'],
                      ...(job.rejection_log ?? []).map(e => [e.compound_id, e.smiles, e.stage, e.reason])];
                    const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
                    const blob = new Blob([csv], { type: 'text/csv' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url; a.download = `unified_rejection_log_${job.job_id.slice(0, 8)}.csv`;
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
            helpAnchor="unified-pipeline"
            items={[
              { text: 'Той самий каскад окремо, без Discovery-профілю (швидше на дуже великих партіях)', href: '/prefilter' },
              { text: 'Сформувати паспорт довіри на конкретну сполуку-лідера', href: '/discover' },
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
