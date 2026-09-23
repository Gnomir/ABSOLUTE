'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Award, CheckCircle2, Clock, Columns3, Download, FlaskConical, ImageDown, Loader2, Search, Sparkles, Trash2, Upload, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { MoleculeStructure } from '@/components/MoleculeStructure';
import { ComplianceEvidencePanel } from '@/components/ComplianceEvidencePanel';
import { PublicationPackButtons } from '@/components/PublicationPackButtons';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

const HERG_RISK_RANK: Record<string, number> = { LOW: 0, MEDIUM: 1, HIGH: 2 };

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
  avg_mw: number | null;
  avg_logp: number | null;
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

// POST /pharma/library/screen (api/utils/screening_jobs.py::execute_
// library_screen) -- bulk Lipinski/binding filter over the account's
// REAL uploaded compounds. Had zero frontend presence before this
// (grep-confirmed, K-20/K-21) despite being covered by tests since K-01.
interface LibraryHit {
  id: string;
  compound_id: number;
  smiles: string | null;
  binding_energy_kcal_mol: number;
  drug_likeness_score: number;
  lipinski_compliant: boolean;
  mw: number;
  logp: number;
  hbd: number;
  hba: number;
  rot_bonds: number;
  ic50_nm: number;
  pic50: number;
  potency_class: string;
  qed_score: number;
  herg_risk: 'LOW' | 'MEDIUM' | 'HIGH';
  cyp3a4_risk: 'LOW' | 'MEDIUM' | 'HIGH';
  is_anomalous?: boolean;
  anomaly_score?: number;
}

interface LibraryScreenResponse {
  status: string;
  quantum_engine: string;
  qubits_used: number;
  library_size: number;
  after_lipinski_filter: number;
  hits: LibraryHit[];
  best_binding_energy: number;
  hit_rate_pct: number;
  computation_time_ms: number;
  reproducibility_receipt: { receipt_hash: string; code_version: string } | null;
  certificate: EuAiActCert | null;
  compound_anomalies: { n_checked: number; n_anomalous: number; anomalous_compound_ids: number[] } | null;
  blockchain_anchor: { anchored: true; tx_hash: string; contract_address: string } | { anchored: false; reason: string } | null;
  evidence_package: {
    legalStatus: { isOfficialCertificate: false; note: string };
    aiComponents: Array<{ componentId: string; heldOutAccuracy: number | null; heldOutRocAuc: number | null }>;
  } | null;
  annex_iv_gap_analysis: {
    annexReference: string;
    sections: Array<{ section: string; title: string; status: 'covered' | 'partial' | 'requires_manufacturer_input'; evidence: string; gap: string | null }>;
    summary: { total: number; covered: number; partial: number; requires_manufacturer_input: number };
  } | null;
  declaration_of_conformity_template: {
    annexReference: string;
    items: Record<string, { value: unknown; source: string }>;
  } | null;
}

// GET /pharma/library/screen/jobs (K-01) -- account's run history.
// Excludes request_params/result (list is intentionally cheap); this UI
// only shows what's actually returned, not a fabricated hit-rate column.
interface ScreenJobHistoryEntry {
  job_id: string;
  status: string;
  created_at: string | null;
  started_at: string | null;
  completed_at: string | null;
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

  // Library screen (POST /pharma/library/screen) — bulk filter over the
  // account's real uploaded compounds. Separate from the search/browse
  // list above: this runs the actual vectorized MW/LogP/binding scan, not
  // a text/Lipinski-only client-side filter.
  const [screenMaxMw, setScreenMaxMw] = useState('500');
  const [screenMaxLogp, setScreenMaxLogp] = useState('5');
  const [screenMaxHbd, setScreenMaxHbd] = useState('5');
  const [screenMaxHba, setScreenMaxHba] = useState('10');
  const [screenLipinskiOnly, setScreenLipinskiOnly] = useState(false);
  const [screenBindingThreshold, setScreenBindingThreshold] = useState('-7');
  const [screenLibraryId, setScreenLibraryId] = useState('');
  const [screenCertify, setScreenCertify] = useState(false);
  const [screenComplianceArtifacts, setScreenComplianceArtifacts] = useState(false);
  const [screenLoading, setScreenLoading] = useState(false);
  const [screenError, setScreenError] = useState<string | null>(null);
  const [screenResult, setScreenResult] = useState<LibraryScreenResponse | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const hitAccessors: Record<string, SortAccessor<LibraryHit>> = {
    НАЗВА: h => h.id,
    BINDING: h => h.binding_energy_kcal_mol,
    MW: h => h.mw,
    LOGP: h => h.logp,
    PIC50: h => h.pic50,
    POTENCY: h => h.potency_class,
    QED: h => h.qed_score,
    HERG: h => HERG_RISK_RANK[h.herg_risk] ?? -1,
  };
  const hitSort = useTableSort<LibraryHit>(screenResult?.hits.slice(0, 50) ?? [], hitAccessors);

  const [jobHistory, setJobHistory] = useState<ScreenJobHistoryEntry[] | null>(null);
  const [jobHistoryLoading, setJobHistoryLoading] = useState(false);

  // Background (async) screening -- POST /pharma/library/screen/jobs +
  // GET .../jobs/{job_id} polling. Built on the backend specifically for
  // libraries too large for a single synchronous request/response round
  // trip (see api/utils/screening_jobs.py), but had zero frontend caller:
  // this page only ever used the synchronous /pharma/library/screen, so an
  // account with an enterprise-size library had no working path to screen
  // it at all (audit/findings/K.md K-238).
  const [screenAsyncSubmitting, setScreenAsyncSubmitting] = useState(false);
  const [screenPollingJobId, setScreenPollingJobId] = useState<string | null>(null);
  const [screenPollingStatus, setScreenPollingStatus] = useState<string | null>(null);
  const pollIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function buildScreenPayload() {
    return {
      library_id: screenLibraryId || undefined,
      qubits: 512,
      max_mw: Number(screenMaxMw),
      max_logp: Number(screenMaxLogp),
      max_hbd: Number(screenMaxHbd),
      max_hba: Number(screenMaxHba),
      lipinski_only: screenLipinskiOnly,
      binding_threshold_kcal: Number(screenBindingThreshold),
      certify: screenCertify,
      include_evidence_package: screenComplianceArtifacts,
      include_ai_components: screenComplianceArtifacts,
      include_gap_analysis: screenComplianceArtifacts,
      include_declaration_template: screenComplianceArtifacts,
    };
  }

  async function runLibraryScreen() {
    setScreenLoading(true); setScreenError(null); setScreenResult(null);
    try {
      const r = await apiClient.post<LibraryScreenResponse>('/pharma/library/screen', buildScreenPayload());
      setScreenResult(r.data);
      loadJobHistory();
    } catch (err: unknown) {
      setScreenError(extractApiError(err, 'Не вдалось виконати скринінг бібліотеки'));
    } finally {
      setScreenLoading(false);
    }
  }

  function stopPolling() {
    if (pollIntervalRef.current) { clearInterval(pollIntervalRef.current); pollIntervalRef.current = null; }
  }

  async function pollScreenJob(jobId: string) {
    try {
      const r = await apiClient.get(`/pharma/library/screen/jobs/${jobId}`);
      setScreenPollingStatus(r.data.status);
      if (r.data.status === 'completed') {
        stopPolling();
        setScreenResult(r.data.result as LibraryScreenResponse);
        setScreenPollingJobId(null);
        loadJobHistory();
      } else if (r.data.status === 'failed') {
        stopPolling();
        setScreenError(r.data.error ? String(r.data.error) : 'Фоновий скринінг завершився помилкою');
        setScreenPollingJobId(null);
        loadJobHistory();
      }
    } catch (err: unknown) {
      stopPolling();
      setScreenError(extractApiError(err, 'Не вдалось перевірити статус фонового завдання'));
      setScreenPollingJobId(null);
    }
  }

  async function runLibraryScreenInBackground() {
    setScreenAsyncSubmitting(true); setScreenError(null); setScreenResult(null);
    try {
      const r = await apiClient.post('/pharma/library/screen/jobs', buildScreenPayload());
      const jobId = r.data.job_id as string;
      setScreenPollingJobId(jobId);
      setScreenPollingStatus(r.data.job_status ?? 'queued');
      loadJobHistory();
      stopPolling();
      pollIntervalRef.current = setInterval(() => { pollScreenJob(jobId); }, 2500);
    } catch (err: unknown) {
      setScreenError(extractApiError(err, 'Не вдалось запустити фоновий скринінг'));
    } finally {
      setScreenAsyncSubmitting(false);
    }
  }

  useEffect(() => () => stopPolling(), []);

  const loadJobHistory = useCallback(async () => {
    setJobHistoryLoading(true);
    try {
      const r = await apiClient.get('/pharma/library/screen/jobs', { params: { limit: 10 } });
      setJobHistory(r.data.jobs ?? []);
    } catch {
      setJobHistory(null);
    } finally {
      setJobHistoryLoading(false);
    }
  }, []);

  async function loadJobResult(jobId: string) {
    setScreenError(null);
    try {
      const r = await apiClient.get(`/pharma/library/screen/jobs/${jobId}`);
      if (r.data.status === 'completed' && r.data.result) {
        setScreenResult(r.data.result as LibraryScreenResponse);
      } else if (r.data.status === 'failed') {
        setScreenError(r.data.error ? String(r.data.error) : 'Це завдання завершилось помилкою');
      } else {
        setScreenPollingJobId(jobId);
        setScreenPollingStatus(r.data.status);
        stopPolling();
        pollIntervalRef.current = setInterval(() => { pollScreenJob(jobId); }, 2500);
      }
    } catch (err: unknown) {
      setScreenError(extractApiError(err, 'Не вдалось завантажити результат завдання'));
    }
  }

  useEffect(() => { loadJobHistory(); }, [loadJobHistory]);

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

  // GET /pharma/library/export -- real, tested, had no download button
  // anywhere: a scientist who uploaded compounds had no way to get them
  // back out. Same blob+ObjectURL pattern MoleculeStructure.tsx already
  // uses for authenticated binary downloads through apiClient (cookies +
  // CSRF header), not a bare <a href> that would skip both.
  const [exportingLibraryId, setExportingLibraryId] = useState<string | null>(null);

  async function handleExport(libraryId?: string) {
    setExportingLibraryId(libraryId ?? '__all__');
    try {
      const r = await apiClient.get('/pharma/library/export', {
        params: libraryId ? { library_id: libraryId } : undefined,
        responseType: 'blob',
      });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `library_${libraryId ?? 'all'}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setUploadMsg(`Помилка: ${extractApiError(err, 'не вдалось експортувати бібліотеку')}`);
    } finally {
      setExportingLibraryId(null);
    }
  }

  // GET /pharma/library/{compound_id}/structure -- real, tested, PNG/SVG up
  // to 1000x1000, owner-only. Existed alongside the generic SMILES-only
  // /structure/preview (which MoleculeStructure.tsx already uses for the
  // small inline thumbnails), but nothing ever called the per-compound
  // endpoint -- there was no way to get a publication-quality vector image
  // of a specific stored compound, only the ~200px thumbnail.
  const [downloadingStructureId, setDownloadingStructureId] = useState<number | null>(null);

  async function handleDownloadStructure(c: LibraryCompound) {
    if (!c.smiles) return;
    setDownloadingStructureId(c.id);
    try {
      const r = await apiClient.get(`/pharma/library/${c.id}/structure`, {
        params: { format: 'svg', width: 800, height: 800 },
        responseType: 'blob',
      });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${c.name.replace(/[^a-zA-Z0-9_-]/g, '_')}.svg`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setUploadMsg(`Помилка: ${extractApiError(err, 'не вдалось завантажити структуру')}`);
    } finally {
      setDownloadingStructureId(null);
    }
  }

  // DELETE /pharma/library/batch/{library_id} -- real, tested bulk-delete;
  // previously only per-compound handleDelete existed, so removing a bad
  // upload of thousands of rows meant clicking delete thousands of times.
  const [deletingLibraryId, setDeletingLibraryId] = useState<string | null>(null);

  async function handleDeleteLibrary(libraryId: string) {
    if (!window.confirm(`Видалити всю бібліотеку "${libraryId}" (усі сполуки в ній) незворотно?`)) return;
    setDeletingLibraryId(libraryId);
    try {
      await apiClient.delete(`/pharma/library/batch/${libraryId}`);
      if (screenLibraryId === libraryId) setScreenLibraryId('');
      loadStats();
      loadList();
    } catch (err: unknown) {
      setUploadMsg(`Помилка: ${extractApiError(err, 'не вдалось видалити бібліотеку')}`);
    } finally {
      setDeletingLibraryId(null);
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
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            МОЯ БІБЛІОТЕКА
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="library-screen" />
          </span>
        </div>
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
          { label: 'СЕРЕДНЯ МАСА', value: loadingStats ? '…' : (stats?.avg_mw != null ? `${stats.avg_mw} г/моль` : '—') },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>{s.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
          </div>
        ))}
      </div>

      {/* Libraries — export/delete per library_id. LibraryStats.libraries
          was already fetched (used only as a hidden datalist above) but
          never actually shown to the user. */}
      {stats && stats.libraries.length > 0 && (
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem' }}>
            <div className="section-label">МОЇ БІБЛІОТЕКИ</div>
            <button
              onClick={() => handleExport()}
              disabled={exportingLibraryId !== null}
              style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.3rem 0.6rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer', opacity: exportingLibraryId !== null ? 0.5 : 1 }}
            >
              {exportingLibraryId === '__all__' ? <Loader2 size={12} /> : <Download size={12} />} ЕКСПОРТУВАТИ ВСЕ (CSV)
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {stats.libraries.map(l => (
              <div key={l.library_id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', borderBottom: '1px solid var(--border)', paddingBottom: '0.4rem' }}>
                <span style={{ color: 'var(--text-primary)', fontWeight: 600 }}>{l.library_id}</span>
                <span style={{ color: 'var(--text-dim)' }}>{l.count} сполук</span>
                <span style={{ color: 'var(--text-dim)' }}>{l.created_at ?? '—'}</span>
                <button
                  onClick={() => handleExport(l.library_id)}
                  disabled={exportingLibraryId !== null}
                  title="Експортувати цю бібліотеку в CSV"
                  style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.25rem', padding: '0.2rem 0.5rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer' }}
                >
                  {exportingLibraryId === l.library_id ? <Loader2 size={11} /> : <Download size={11} />} CSV
                </button>
                <button
                  onClick={() => handleDeleteLibrary(l.library_id)}
                  disabled={deletingLibraryId !== null}
                  title="Видалити всю цю бібліотеку незворотно"
                  style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', padding: '0.2rem 0.5rem', background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', cursor: 'pointer' }}
                >
                  {deletingLibraryId === l.library_id ? <Loader2 size={11} /> : <Trash2 size={11} />}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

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
            style={{ display: 'none' }}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem',
              background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600,
              cursor: uploading ? 'default' : 'pointer', opacity: uploading ? 0.5 : 1,
            }}
          >
            <Upload size={13} /> ОБРАТИ ФАЙЛ
          </button>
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
        <a
          href="/compound_library_template.csv"
          download
          style={{
            marginTop: '0.5rem', display: 'inline-flex', alignItems: 'center', gap: '0.3rem',
            fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--cyan)', textDecoration: 'none',
          }}
        >
          <Download size={11} /> Завантажити приклад CSV-шаблону
        </a>
      </div>

      {/* Library screen — bulk filter over real uploaded compounds */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.6rem' }}>СКРИНІНГ БІБЛІОТЕКИ</div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', lineHeight: 1.5, margin: '0 0 0.9rem' }}>
          Векторизований фільтр MW/LogP/HBD/HBA + пороговий binding-скор проти реальних завантажених сполук — не текстовий пошук вище, а справжній прогін.
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(110px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МАКС. MW</div>
            <input type="number" value={screenMaxMw} onChange={e => setScreenMaxMw(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МАКС. LOGP</div>
            <input type="number" value={screenMaxLogp} onChange={e => setScreenMaxLogp(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МАКС. HBD</div>
            <input type="number" value={screenMaxHbd} onChange={e => setScreenMaxHbd(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МАКС. HBA</div>
            <input type="number" value={screenMaxHba} onChange={e => setScreenMaxHba(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>BINDING ПОРІГ (KCAL/MOL)</div>
            <input type="number" value={screenBindingThreshold} onChange={e => setScreenBindingThreshold(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>LIBRARY_ID (ОПЦІЙНО)</div>
            <input
              value={screenLibraryId}
              onChange={e => setScreenLibraryId(e.target.value)}
              placeholder="усі бібліотеки"
              list="library-id-options"
              style={inputStyle}
            />
            <datalist id="library-id-options">
              {stats?.libraries.map(l => <option key={l.library_id} value={l.library_id} />)}
            </datalist>
          </div>
        </div>
        <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
          <input type="checkbox" checked={screenLipinskiOnly} onChange={e => setScreenLipinskiOnly(e.target.checked)} />
          ЛИШЕ LIPINSKI-СУМІСНІ
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
          <input type="checkbox" checked={screenCertify} onChange={e => setScreenCertify(e.target.checked)} />
          EU AI ACT СЕРТИФІКАТ
        </label>
        <label
          title={screenCertify
            ? "Артефакти доказовості відповідності (НЕ офіційний сертифікат): AI-компоненти з реальними метриками, покриття Annex IV, шаблон Декларації Annex V"
            : "Потребує увімкненого сертифіката EU AI Act Article 9"}
          style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.9rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: screenCertify ? 'var(--text-secondary)' : 'var(--text-dim)', cursor: screenCertify ? 'pointer' : 'not-allowed' }}
        >
          <input type="checkbox" checked={screenComplianceArtifacts} disabled={!screenCertify} onChange={e => setScreenComplianceArtifacts(e.target.checked)} />
          ПАКЕТ ДОКАЗОВОСТІ (ANNEX IV/V)
        </label>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            onClick={runLibraryScreen}
            disabled={screenLoading || !!screenPollingJobId}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem',
              background: 'var(--mint)', border: 'none', color: 'var(--bg-void)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
              cursor: 'pointer', opacity: (screenLoading || !!screenPollingJobId) ? 0.5 : 1,
            }}
          >
            {screenLoading ? <Loader2 size={13} /> : <FlaskConical size={13} />} ЗАПУСТИТИ СКРИНІНГ
          </button>
          <button
            onClick={runLibraryScreenInBackground}
            disabled={screenAsyncSubmitting || screenLoading || !!screenPollingJobId}
            title="Для великих бібліотек: завдання ставиться в чергу й виконується у фоні — не обмежене одним HTTP-запитом"
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem',
              background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
              cursor: 'pointer', opacity: (screenAsyncSubmitting || screenLoading || !!screenPollingJobId) ? 0.5 : 1,
            }}
          >
            {screenAsyncSubmitting ? <Loader2 size={13} /> : <Clock size={13} />} У ФОНОВОМУ РЕЖИМІ
          </button>
          {screenPollingJobId && (
            <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
              <Loader2 size={11} /> {screenPollingStatus ?? 'queued'} — {screenPollingJobId.slice(0, 8)}…
            </span>
          )}
        </div>
        {screenError && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{screenError}</div>}

        {screenResult && (
          <div style={{ marginTop: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.6rem' }}>
              {[
                { label: 'ПРОСКАНОВАНО', value: screenResult.library_size.toLocaleString() },
                { label: 'ПРОЙШЛИ LIPINSKI', value: screenResult.after_lipinski_filter.toLocaleString() },
                { label: 'ХІТІВ', value: screenResult.hits.length.toLocaleString() },
                { label: 'HIT RATE', value: `${screenResult.hit_rate_pct}%` },
                { label: 'НАЙКРАЩИЙ BINDING', value: `${screenResult.best_binding_energy} kcal/mol` },
                { label: 'ЧАС', value: `${screenResult.computation_time_ms.toFixed(1)} мс` },
              ].map(f => (
                <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                  <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
                </div>
              ))}
            </div>

            {screenResult.hits.length > 0 && (
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                      {['НАЗВА', 'BINDING', 'MW', 'LOGP', 'PIC50', 'POTENCY', 'QED', 'HERG'].map(h => (
                        <SortableTh
                          key={h} label={h} sortKey={h}
                          activeKey={hitSort.sortKey} dir={hitSort.sortDir} onSort={hitSort.toggleSort}
                          style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                        />
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {hitSort.sorted.map(h => (
                      <tr key={h.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>
                          {h.id}
                          {h.is_anomalous && <span title="Isolation Forest: статистичний викид у цій бібліотеці" style={{ marginLeft: '0.3rem', color: 'var(--amber)' }}>⚠</span>}
                        </td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{h.binding_energy_kcal_mol}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{h.mw}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{h.logp}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{h.pic50.toFixed(2)}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)', fontSize: '0.56rem' }}>{h.potency_class.replace('_', ' ')}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{h.qed_score.toFixed(2)}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: h.herg_risk === 'HIGH' ? 'var(--red)' : h.herg_risk === 'MEDIUM' ? 'var(--amber)' : 'var(--mint)' }}>{h.herg_risk}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {screenResult.certificate && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                <Award size={13} style={{ color: 'var(--mint)' }} /> EU AI Act — {screenResult.certificate.certificate_id}
                <div style={{ marginLeft: 'auto' }}>
                  <PublicationPackButtons certificateHash={screenResult.certificate.immutable_hash} computationType="virtual_screening" />
                </div>
              </div>
            )}

            <ComplianceEvidencePanel
              evidencePackage={screenResult.evidence_package}
              gapAnalysis={screenResult.annex_iv_gap_analysis}
              declarationTemplate={screenResult.declaration_of_conformity_template}
            />

            {screenResult.reproducibility_receipt && (
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                SHA-256: {screenResult.reproducibility_receipt.receipt_hash.slice(0, 24)}…
              </div>
            )}

            <NextStepsPanel
              helpAnchor="library-screen"
              items={[
                { text: 'Перевірити хіт проти конкретної білка-мішені (справжній target-скринінг)', href: '/screen' },
              ]}
            />
          </div>
        )}

        {jobHistory && jobHistory.length > 0 && (
          <div style={{ marginTop: '1.25rem', borderTop: '1px solid var(--border)', paddingTop: '0.9rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem' }}>
              <Clock size={13} style={{ color: 'var(--text-dim)' }} />
              <span className="section-label">ІСТОРІЯ ЗАПУСКІВ</span>
              {jobHistoryLoading && <Loader2 size={11} style={{ color: 'var(--text-dim)' }} />}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {jobHistory.map(j => (
                <div
                  key={j.job_id}
                  onClick={() => (j.status === 'completed' || j.status === 'failed') && loadJobResult(j.job_id)}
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
                  <span style={{ color: 'var(--text-dim)' }}>{j.job_id}</span>
                  <span style={{ color: 'var(--text-dim)' }}>{j.created_at ?? '—'}</span>
                  {j.error && <span style={{ color: 'var(--red)' }}>{j.error}</span>}
                </div>
              ))}
            </div>
          </div>
        )}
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
                        onClick={() => handleDownloadStructure(c)}
                        title="Завантажити структуру (SVG, публікаційна якість)"
                        disabled={!c.smiles || downloadingStructureId === c.id}
                        style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', padding: '0.25rem 0.4rem', cursor: c.smiles ? 'pointer' : 'not-allowed', marginRight: '0.3rem', opacity: !c.smiles ? 0.4 : 1 }}
                      >
                        {downloadingStructureId === c.id ? <Loader2 size={11} /> : <ImageDown size={11} />}
                      </button>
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
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{compareCert.immutable_hash.slice(0, 24)}…</span>
                <div style={{ marginLeft: 'auto' }}>
                  <PublicationPackButtons certificateHash={compareCert.immutable_hash} computationType="custom" />
                </div>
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
