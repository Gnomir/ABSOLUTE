'use client';

import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Award, Beaker, CheckCircle2, Gauge, Loader2, Target, Zap,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { ComplianceEvidencePanel } from '@/components/ComplianceEvidencePanel';
import { PublicationPackButtons } from '@/components/PublicationPackButtons';
import { CompoundPassportButton } from '@/components/CompoundPassportButton';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

// Ordinal rank so HERG risk / potency class sort clinically (HIGH > MEDIUM
// > LOW), not alphabetically (which would put "HIGH" before "LOW" before
// "MEDIUM" -- meaningless for these fields).
const HERG_RISK_RANK: Record<string, number> = { LOW: 0, MEDIUM: 1, HIGH: 2 };
const POTENCY_RANK: Record<string, number> = {
  INACTIVE: 0, WEAK: 1, MODERATE: 2, POTENT: 3, VERY_POTENT: 4, ULTRA_POTENT: 5,
};

// ─── Types (matching api/routes/pharma_discovery.py exactly) ───

interface TargetsResponse {
  oncology: Array<{ target: string; disease: string; n_known_inhibitors: number }>;
  infectious: Array<{ target: string; disease: string; n_known_inhibitors: number }>;
}

interface LeadCompound {
  compound_id: string;
  smiles?: string;
  mw: number;
  logp: number;
  score: number;
  binding_affinity_kcal_mol: number;
  lipinski_compliant: boolean;
  admet: { absorption: number; distribution: number; metabolism: number; excretion: number; toxicity: number; overall: number };
  // core/pareto_hit_selector.py::pareto_front_discovery — only present when
  // the request opted into pareto_select. null for synthetic-demo compounds
  // (no smiles), a real number (1=easy, 10=hard) for use_real_library leads.
  sa_score?: number | null;
  is_pareto_optimal?: boolean;
  // 2026-08-20: same medicinal-chemistry fields /pharma/screen has always
  // returned (api/routes/pharma.py), wired into this pipeline's leads too.
  ic50_nm: number;
  pic50: number;
  potency_class: 'ULTRA_POTENT' | 'VERY_POTENT' | 'POTENT' | 'MODERATE' | 'WEAK' | 'INACTIVE';
  qed_score: number;
  herg_risk: 'LOW' | 'MEDIUM' | 'HIGH';
  cyp3a4_risk: 'LOW' | 'MEDIUM' | 'HIGH';
  size_class: string;
  oral_bioavailability_class: string;
  pains_alert: { type: string; count: number; details: string[] };
}

interface DiscoveryResponse {
  pipeline_id: string;
  target: string;
  status: string;
  data_source: 'real_compound_library' | 'synthetic_demonstration';
  n_screened: number;
  n_evaluated: number;
  savings_pct: number;
  lead_compounds: LeadCompound[];
  best_compound: LeadCompound;
  admet_best: LeadCompound['admet'];
  holomisha_certainty: number;
  certificate: { certificate_id: string; compliance_standards: string[]; immutable_hash: string; issued_at: string } | null;
  stage_times_ms: Record<string, number>;
  total_time_ms: number;
  breakthrough_note: string;
  amplitude_saturated: boolean;
  amplitude_note?: string | null;
  reproducibility_receipt: ReproducibilityReceipt | null;
  // core/pareto_hit_selector.py::pareto_front_discovery, opt-in via
  // pareto_select. null when not requested.
  pareto_optimal_count: number | null;
  // api/routes/pharma_discovery.py::_try_anchor_receipt — opt-in real
  // on-chain anchor of reproducibility_receipt on Polygon Amoy. Never
  // fails the request: every outcome (anchored, not configured, contract
  // reverted, unexpected error) comes back as this disclosed shape.
  blockchain_anchor: { anchored: true; tx_hash: string; contract_address: string } | { anchored: false; reason: string } | null;
  // api/utils/eu_ai_act.py -- opt-in via include_evidence_package/
  // include_gap_analysis/include_declaration_template. All three are
  // built from the SAME certificate/assessment above, not a separate
  // call -- null unless requested (or certify=False / not compliant).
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
  // api/routes/pharma_discovery.py::_METHODOLOGY_DISCLOSURE (K-169,
  // 29.08.2026) -- always present, not opt-in. Live-measured recall/
  // domain-limit bounds from audit/findings/K.md K-151..169.
  methodology_disclosure: {
    method: string;
    measured_recall_at_default_settings: {
      curated_targets_pct: number;
      random_targets_pct: number;
      combined_pct: number;
      measured_on: string;
      note: string;
    };
    domain_limit: string;
    disclaimer: string;
    reference: string;
  } | null;
  // core/target_reference_screening.py::controlled_substance_notice (K-185
  // follow-up, 30.08.2026) -- populated only when `target` resolves to a
  // curated reference target whose ligand set is a controlled-substance
  // class (see PAPER_TARGET_TRIAGE_DOSSIER_2026.md §8.3 for the legal
  // basis). null for every other target -- flags, never excludes/degrades.
  controlled_substance_notice: {
    flagged: boolean;
    target_class: string;
    legal_basis: string;
    explanation: string;
    reference: string;
  } | null;
}

interface BenchmarkResponse {
  benchmark_results: Array<{ library_size: number; sqrt_n_evaluated: number; savings_pct: number; amplitude_ms: number; total_ms: number; best_binding_kcal: number }>;
  real_library_comparison: { data_source: string; library_size: number; sqrt_n_evaluated: number; total_ms: number; note: string } | { error: string } | null;
  o1_proof: {
    amplitude_scan_10k: string;
    amplitude_scan_100M: string;
    // K-321 (19.09.2026): largest point actually measured in this deployment's sweep.
    amplitude_scan_max?: { library_size: number; amplitude_ms: string; total_ms: string };
    ratio: number;
    verdict: string;
  };
  breakthrough_comparison: { traditional: Record<string, string>; realityforge: Record<string, string> };
}

// POST /pharma/discovery/plate-layout (core/plate_layout_qap.py)
interface PlateAssignment {
  smiles: string;
  well: string;
  well_index: number;
}

interface ReproducibilityReceipt {
  method: string;
  seed: number | null;
  code_version: string;
  input_hash: string;
  output_hash: string;
  receipt_hash: string;
  issued_at: string;
}

interface PlateLayoutResponse {
  plate_format: string;
  n_compounds: number;
  n_wells: number;
  assignments: PlateAssignment[];
  optimized_similarity_weighted_distance_mm: number;
  random_baseline_similarity_weighted_distance_mm: number;
  improvement_pct: number | null;
  solver: string;
  solve_time_ms: number;
  methodology_note: string;
  reproducibility_receipt: ReproducibilityReceipt;
}

// POST /reproducibility/verify-plate-layout (api/routes/reproducibility.py)
interface VerifyReproducibilityResponse {
  reproducible: boolean;
  recomputed_output_hash: string;
  claimed_output_hash: string;
  code_version: string;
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
  fontSize: '0.75rem',
  padding: '0.45rem 0.6rem',
  outline: 'none',
  boxSizing: 'border-box',
};

type Tab = 'screen' | 'benchmark' | 'plate';

const DEFAULT_PLATE_SMILES = [
  'COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1', // Gefitinib
  'COCCOc1cc2ncnc(Nc3cccc(C#C)c3)c2cc1OCCOC',         // Erlotinib
  'CC(=O)Oc1ccccc1C(=O)O',                             // Aspirin
  'CN(C)C(=N)N=C(N)N',                                 // Metformin
  'Cn1cnc2c1c(=O)n(C)c(=O)n2C',                         // Caffeine
].join('\n');

export default function DiscoverPage() {
  // K-222 (02.09.2026): ?tab=screen|benchmark|plate and ?target= let
  // /help's "СПРОБУВАТИ" deep-link land on the right sub-tool pre-filled.
  const searchParams = useSearchParams();
  const tabParam = searchParams.get('tab') as Tab | null;
  const [tab, setTab] = useState<Tab>(tabParam && ['screen', 'benchmark', 'plate'].includes(tabParam) ? tabParam : 'screen');
  const [targets, setTargets] = useState<TargetsResponse | null>(null);

  // Screen form state
  const [target, setTarget] = useState(searchParams.get('target') ?? 'EGFR');
  const [useRealLibrary, setUseRealLibrary] = useState(false);
  const [nCompounds, setNCompounds] = useState(1_000_000);
  // K-178 (29.08.2026): was a fixed 30 (K-169's fix), before that 10 --
  // both silently re-truncated Stage 2's own target-similarity ranking
  // (live-measured: fixed top_k=30 -> 30.9% combined recall vs the new
  // null/"auto" default's 51.3%, same latency). null = auto: omit top_k
  // from the request entirely so the backend's own default applies
  // (every candidate Stage 2 judged relevant, capped at 100) -- a
  // number here is now an explicit override, not silently always sent.
  const [topK, setTopK] = useState<number | null>(null);
  const [certify, setCertify] = useState(true);
  const [anchorOnChain, setAnchorOnChain] = useState(false);
  const [paretoSelect, setParetoSelect] = useState(false);
  const [complianceArtifacts, setComplianceArtifacts] = useState(false);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<DiscoveryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Partner, 23.09.2026: click-to-sort on the ТОП-N КАНДИДАТІВ table
  // (screenshot on /discover, missing on every results table across
  // app/(dashboard) -- see hooks/useTableSort.ts for the shared logic).
  const leadCompoundAccessors: Record<string, SortAccessor<LeadCompound>> = {
    ID: c => c.compound_id,
    MW: c => c.mw,
    LOGP: c => c.logp,
    'BINDING (KCAL/MOL)': c => c.binding_affinity_kcal_mol,
    LIPINSKI: c => c.lipinski_compliant,
    ADMET: c => c.admet.overall,
    PIC50: c => c.pic50,
    POTENCY: c => POTENCY_RANK[c.potency_class] ?? -1,
    QED: c => c.qed_score,
    HERG: c => HERG_RISK_RANK[c.herg_risk] ?? -1,
    SA: c => c.sa_score,
    PARETO: c => c.is_pareto_optimal,
  };
  const leadSort = useTableSort<LeadCompound>(result?.lead_compounds ?? [], leadCompoundAccessors);

  // Benchmark state
  const [benchRunning, setBenchRunning] = useState(false);
  const [bench, setBench] = useState<BenchmarkResponse | null>(null);
  const [benchError, setBenchError] = useState<string | null>(null);

  // Plate-layout state
  const [plateSmilesText, setPlateSmilesText] = useState(DEFAULT_PLATE_SMILES);
  const [plateFormat, setPlateFormat] = useState<'96' | '384'>('96');
  const [plateRunning, setPlateRunning] = useState(false);
  const [plateResult, setPlateResult] = useState<PlateLayoutResponse | null>(null);
  const [plateError, setPlateError] = useState<string | null>(null);
  // Exact inputs used for the last successful run -- kept separate from
  // plateSmilesText/plateFormat so editing the form afterward can't make
  // "verify reproducibility" silently check against different inputs than
  // what actually produced plateResult.
  const [plateRunInputs, setPlateRunInputs] = useState<{ smilesList: string[]; plateFormat: '96' | '384' } | null>(null);
  const [verifyRunning, setVerifyRunning] = useState(false);
  const [verifyResult, setVerifyResult] = useState<VerifyReproducibilityResponse | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  const loadTargets = useCallback(async () => {
    try {
      const r = await apiClient.get('/pharma/discovery/targets');
      setTargets(r.data);
    } catch { setTargets(null); }
  }, []);

  useEffect(() => { loadTargets(); }, [loadTargets]);

  async function runScreen() {
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const r = await apiClient.post('/pharma/discovery/screen', {
        target,
        n_compounds: nCompounds,
        qubits: 1023,
        certify,
        system_id: `discover-${target.toLowerCase().replace(/[^a-z0-9]/g, '-')}`,
        ...(topK !== null ? { top_k: topK } : {}),
        use_real_library: useRealLibrary,
        anchor_on_chain: anchorOnChain,
        pareto_select: paretoSelect,
        include_evidence_package: complianceArtifacts,
        include_ai_components: complianceArtifacts,
        include_gap_analysis: complianceArtifacts,
        include_declaration_template: complianceArtifacts,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'не вдалось запустити пайплайн'));
    } finally {
      setRunning(false);
    }
  }

  async function runPlateLayout() {
    setPlateRunning(true);
    setPlateError(null);
    setPlateResult(null);
    setPlateRunInputs(null);
    setVerifyResult(null);
    setVerifyError(null);
    const smilesList = plateSmilesText.split('\n').map(s => s.trim()).filter(Boolean);
    try {
      const r = await apiClient.post('/pharma/discovery/plate-layout', {
        smiles_list: smilesList,
        plate_format: plateFormat,
      });
      setPlateResult(r.data);
      setPlateRunInputs({ smilesList, plateFormat });
    } catch (err: unknown) {
      setPlateError(extractApiError(err, 'не вдалось розрахувати розміщення на планшеті'));
    } finally {
      setPlateRunning(false);
    }
  }

  async function verifyPlateLayout() {
    if (!plateResult || !plateRunInputs) return;
    setVerifyRunning(true);
    setVerifyError(null);
    setVerifyResult(null);
    try {
      const r = await apiClient.post('/reproducibility/verify-plate-layout', {
        smiles_list: plateRunInputs.smilesList,
        plate_format: plateRunInputs.plateFormat,
        seed: plateResult.reproducibility_receipt.seed ?? 42,
        claimed_output_hash: plateResult.reproducibility_receipt.output_hash,
      });
      setVerifyResult(r.data);
    } catch (err: unknown) {
      setVerifyError(extractApiError(err, 'не вдалось перевірити відтворюваність'));
    } finally {
      setVerifyRunning(false);
    }
  }

  async function runBenchmark() {
    setBenchRunning(true);
    setBenchError(null);
    setBench(null);
    try {
      const r = await apiClient.post('/pharma/discovery/benchmark', null, {
        params: { use_real_library: useRealLibrary },
      });
      setBench(r.data);
    } catch (err: unknown) {
      setBenchError(extractApiError(err, 'не вдалось запустити бенчмарк'));
    } finally {
      setBenchRunning(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            DISCOVERY PIPELINE
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={`discover-${tab}`} />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Оберіть мішень (напр. EGFR) — пайплайн запускає O(1) амплітудний оракул, Precognition-семплінг √N кандидатів,
          скоринг (Lipinski/Veber/binding), ADMET на топ-K та автоматичну EU AI Act сертифікацію.
          Перемикач нижче чесно розділяє <b>реальні сполуки з вашої бібліотеки</b> та <b>синтетичну демонстрацію</b> тієї ж математики.
        </p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: '0.4rem' }}>
        {([['screen', 'СКРИНІНГ ЗА МІШЕННЮ', Target], ['benchmark', 'O(1) БЕНЧМАРК', Gauge], ['plate', 'РОЗМІЩЕННЯ НА ПЛАНШЕТІ', Beaker]] as const).map(([id, label, Icon]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem',
              background: tab === id ? 'var(--mint)' : 'var(--bg-panel)',
              color: tab === id ? 'var(--bg-void)' : 'var(--text-dim)',
              border: `1px solid ${tab === id ? 'var(--mint)' : 'var(--border)'}`,
              fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer',
            }}
          >
            <Icon size={13} /> {label}
          </button>
        ))}
      </div>

      {/* Shared data-source toggle (screen/benchmark only — plate-layout takes explicit SMILES) */}
      {tab !== 'plate' && (
        <div style={panelStyle}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
            <input type="checkbox" checked={useRealLibrary} onChange={e => setUseRealLibrary(e.target.checked)} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-primary)', fontWeight: 600 }}>
              Використати мою реальну бібліотеку (замість синтетичної демонстрації)
            </span>
          </label>
          <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
            {useRealLibrary
              ? 'Семпл √N буде взято з реальних сполук, завантажених на сторінці «БІБЛІОТЕКА». Потрібна хоча б 1 завантажена сполука.'
              : 'Без цього — сполуки генеруються аналітично як чесно позначена демонстрація тієї ж O(√M)-математики, не реальний скринінг.'}
          </div>
        </div>
      )}

      {tab === 'plate' ? (
        <>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>СПОЛУКИ (SMILES, по одній на рядок)</div>
            <textarea
              value={plateSmilesText}
              onChange={e => setPlateSmilesText(e.target.value)}
              rows={6}
              style={{ ...inputStyle, marginBottom: '0.6rem', fontFamily: 'var(--font-mono)', resize: 'vertical' }}
            />
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ФОРМАТ ПЛАНШЕТА</span>
                <select value={plateFormat} onChange={e => setPlateFormat(e.target.value as '96' | '384')} style={{ ...inputStyle, width: 'auto' }}>
                  <option value="96">96-лунковий (8×12)</option>
                  <option value="384">384-лунковий (16×24)</option>
                </select>
              </label>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                {plateSmilesText.split('\n').map(s => s.trim()).filter(Boolean).length} сполук (макс. 40)
              </span>
            </div>
            <button
              onClick={runPlateLayout}
              disabled={plateRunning}
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem', background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, cursor: 'pointer', opacity: plateRunning ? 0.5 : 1 }}
            >
              {plateRunning ? <Loader2 size={13} /> : <Beaker size={13} />}
              РОЗРАХУВАТИ РОЗМІЩЕННЯ
            </button>
            {plateError && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{plateError}</div>}
          </div>

          {plateResult && (
            <>
              <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>РЕЗУЛЬТАТ</div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
                  {[
                    ['ПЛАНШЕТ', `${plateResult.plate_format}-лунковий`],
                    ['СПОЛУК', String(plateResult.n_compounds)],
                    ['ПОКРАЩЕННЯ', plateResult.improvement_pct != null ? `+${plateResult.improvement_pct}%` : '—'],
                    ['ЧАС РОЗРАХУНКУ', `${plateResult.solve_time_ms} мс`],
                  ].map(([label, value]) => (
                    <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                      <div className="section-label" style={{ marginBottom: '0.25rem', fontSize: '0.5rem' }}>{label}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                    </div>
                  ))}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
                  <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                    <div className="section-label" style={{ marginBottom: '0.25rem', fontSize: '0.5rem' }}>ОПТИМІЗОВАНА ВІДСТАНЬ</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--mint)' }}>{plateResult.optimized_similarity_weighted_distance_mm} мм</div>
                  </div>
                  <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                    <div className="section-label" style={{ marginBottom: '0.25rem', fontSize: '0.5rem' }}>ВИПАДКОВЕ РОЗМІЩЕННЯ</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-dim)' }}>{plateResult.random_baseline_similarity_weighted_distance_mm} мм</div>
                  </div>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0, padding: '0.6rem', background: 'var(--bg-void)', border: '1px solid var(--border-dim)' }}>
                  {plateResult.methodology_note}
                </p>
              </div>

              <div style={panelStyle}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>СЕРТИФІКАТ ВІДТВОРЮВАНОСТІ</div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.6rem 0' }}>
                  Доводить, що обчислення детерміноване (той самий вхід → бітово ідентичний вихід,
                  перевірювано незалежним перерахунком на сервері) — НЕ наукову правильність моделі подібності.
                </p>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap', marginBottom: '0.6rem' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>HASH:</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                    {plateResult.reproducibility_receipt.receipt_hash.slice(0, 16)}…
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                    code={plateResult.reproducibility_receipt.code_version}
                  </span>
                </div>
                <button
                  onClick={verifyPlateLayout}
                  disabled={verifyRunning}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: 'pointer', opacity: verifyRunning ? 0.5 : 1 }}
                >
                  {verifyRunning ? <Loader2 size={12} /> : <CheckCircle2 size={12} />}
                  ПЕРЕВІРИТИ ВІДТВОРЮВАНІСТЬ
                </button>
                {verifyError && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{verifyError}</div>}
                {verifyResult && (
                  <div style={{
                    marginTop: '0.6rem', padding: '0.5rem 0.75rem',
                    background: 'var(--bg-void)',
                    border: `1px solid ${verifyResult.reproducible ? 'var(--mint)' : 'var(--red)'}`,
                    color: verifyResult.reproducible ? 'var(--mint)' : 'var(--red)',
                    fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                  }}>
                    {verifyResult.reproducible
                      ? '✓ ВІДТВОРЕНО — сервер перерахував наживо, hash збігається'
                      : '✗ НЕ ВІДТВОРЕНО — перерахований hash відрізняється'}
                  </div>
                )}
              </div>

              <div style={panelStyle}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>ПРИЗНАЧЕННЯ ЛУНОК</div>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['ЛУНКА', 'SMILES'].map(h => (
                          <th key={h} style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {plateResult.assignments.map((a, i) => (
                        <tr key={a.well} style={{ borderBottom: '1px solid var(--border-dim)', background: i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--mint)', fontWeight: 700 }}>{a.well}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', wordBreak: 'break-all' }}>{a.smiles}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <NextStepsPanel helpAnchor="discover-plate" items={[]} />
            </>
          )}
        </>
      ) : tab === 'screen' ? (
        <>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>МІШЕНЬ</div>
            <input value={target} onChange={e => setTarget(e.target.value)} placeholder="EGFR, BCL-2, SARS-CoV-2 Mpro…" style={{ ...inputStyle, marginBottom: '0.6rem' }} />

            {targets && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '0.75rem' }}>
                {[['ОНКОЛОГІЯ', targets.oncology], ['ІНФЕКЦІЙНІ', targets.infectious]].map(([label, list]) => (
                  <div key={label as string}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{label as string}</div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                      {(list as TargetsResponse['oncology']).map(t => (
                        <button
                          key={t.target}
                          onClick={() => setTarget(t.target)}
                          title={`${t.disease} · ${t.n_known_inhibitors.toLocaleString()} відомих інгібіторів`}
                          style={{
                            padding: '0.3rem 0.55rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                            background: target === t.target ? 'var(--cyan)' : 'transparent',
                            color: target === t.target ? 'var(--bg-void)' : 'var(--text-secondary)',
                            border: `1px solid ${target === t.target ? 'var(--cyan)' : 'var(--border)'}`, cursor: 'pointer',
                          }}
                        >
                          {t.target}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
              {!useRealLibrary && (
                <div>
                  <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }} title="Максимум живо перевірено на 10 млрд (K-321, 19.09.2026) — amplitude_ms лишався 0.05-0.19мс (O(1)), повний прогін 194мс.">РОЗМІР БІБЛІОТЕКИ (СИНТЕТ., МАКС. 10 МЛРД)</label>
                  <input type="number" min={100} max={10_000_000_000} value={nCompounds} onChange={e => setNCompounds(Number(e.target.value))} style={inputStyle} />
                </div>
              )}
              <div>
                <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }} title="Порожньо = автоматично: усі кандидати, які етап цільової схожості визнав релевантними (типово ~88 для бібліотеки ~7800 сполук), максимум 100. Live-виміряно: це вдвічі підвищує recall проти фіксованого числа, без додаткової затримки (K-178).">TOP-K ЛІДЕРІВ (ПОРОЖНЬО = АВТО)</label>
                <input type="number" min={1} max={100} placeholder="авто" value={topK ?? ''} onChange={e => setTopK(e.target.value === '' ? null : Number(e.target.value))} style={inputStyle} />
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer', alignSelf: 'end', paddingBottom: '0.3rem' }}>
                <input type="checkbox" checked={certify} onChange={e => setCertify(e.target.checked)} />
                EU AI ACT СЕРТИФІКАТ
              </label>
              <label
                title="Анкорує SHA-256 ресіпт відтворюваності реальною транзакцією в блокчейні Polygon Amoy — незалежний, публічно перевірний доказ для регулятора (не потребує довіри до нас)"
                style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer', alignSelf: 'end', paddingBottom: '0.3rem' }}
              >
                <input type="checkbox" checked={anchorOnChain} onChange={e => setAnchorOnChain(e.target.checked)} />
                АНКОРУВАТИ В BLOCKCHAIN
              </label>
              <label
                title="Позначає ліди, яких не перевершує жоден інший лід одразу за зв'язуванням, ADMET і синтетичною доступністю — справжній Pareto-фронт, не єдина зважена оцінка"
                style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer', alignSelf: 'end', paddingBottom: '0.3rem' }}
              >
                <input type="checkbox" checked={paretoSelect} onChange={e => setParetoSelect(e.target.checked)} />
                MPO PARETO-ВІДБІР
              </label>
              <label
                title={certify
                  ? "Артефакти доказовості відповідності (НЕ офіційний сертифікат — його видає лише Notified Body): AI-компоненти з реальними held-out метриками, покриття Annex IV (технічна документація), шаблон Декларації відповідності Annex V"
                  : "Потребує увімкненого EU AI ACT СЕРТИФІКАТ"}
                style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: certify ? 'var(--text-secondary)' : 'var(--text-dim)', cursor: certify ? 'pointer' : 'not-allowed', alignSelf: 'end', paddingBottom: '0.3rem' }}
              >
                <input type="checkbox" checked={complianceArtifacts} disabled={!certify} onChange={e => setComplianceArtifacts(e.target.checked)} />
                ПАКЕТ ДОКАЗОВОСТІ (ANNEX IV/V)
              </label>
            </div>

            <button
              onClick={runScreen}
              disabled={running || target.length < 2}
              style={{ marginTop: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem', background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, cursor: 'pointer', opacity: (running || target.length < 2) ? 0.5 : 1 }}
            >
              {running ? <Loader2 size={13} /> : <Target size={13} />}
              ЗАПУСТИТИ СКРИНІНГ
            </button>
            {error && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{error}</div>}
          </div>

          {result && (
            <>
              <div style={{ ...panelStyle, borderLeft: `3px solid ${result.data_source === 'real_compound_library' ? 'var(--mint)' : 'var(--amber)'}` }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
                  <span style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, padding: '0.15rem 0.5rem',
                    color: result.data_source === 'real_compound_library' ? 'var(--mint)' : 'var(--amber)',
                    border: `1px solid ${result.data_source === 'real_compound_library' ? 'var(--mint)' : 'var(--amber)'}`,
                  }}>
                    {result.data_source === 'real_compound_library' ? 'РЕАЛЬНІ ДАНІ' : 'СИНТЕТИЧНА ДЕМОНСТРАЦІЯ'}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {result.target} · {result.status}
                  </span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                    {result.pipeline_id}
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
                  {[
                    ['ПРОСКАНОВАНО', result.n_screened.toLocaleString()],
                    ['ОЦІНЕНО (√N)', result.n_evaluated.toLocaleString()],
                    ['ЕКОНОМІЯ', `${result.savings_pct}%`],
                    ['ЧАС', `${result.total_time_ms.toFixed(1)} мс`],
                    ['ВПЕВНЕНІСТЬ', `${(result.holomisha_certainty * 100).toFixed(2)}%`],
                    ...(result.pareto_optimal_count !== null
                      ? [['PARETO-ОПТИМАЛЬНІ', `${result.pareto_optimal_count} / ${result.lead_compounds.length}`]]
                      : []),
                  ].map(([label, value]) => (
                    <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                      <div className="section-label" style={{ marginBottom: '0.25rem', fontSize: '0.5rem' }}>{label}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                    </div>
                  ))}
                </div>

                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0, padding: '0.6rem', background: 'var(--bg-void)', border: '1px solid var(--border-dim)' }}>
                  {result.breakthrough_note}
                </p>
                {result.amplitude_note && (
                  <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', lineHeight: 1.6 }}>
                    ⚠ {result.amplitude_note}
                  </div>
                )}
              </div>

              {result.controlled_substance_notice?.flagged && (
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
                  <div className="section-label" style={{ marginBottom: '0.6rem' }}>
                    ⚠ ДОВІДКОВІ СПОЛУКИ — КЛАС КОНТРОЛЬОВАНИХ РЕЧОВИН
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-primary)', lineHeight: 1.6, margin: '0 0 0.5rem', fontWeight: 600 }}>
                    {result.controlled_substance_notice.target_class}
                  </p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: '0 0 0.5rem' }}>
                    {result.controlled_substance_notice.explanation}
                  </p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
                    {result.controlled_substance_notice.legal_basis} · {result.controlled_substance_notice.reference}
                  </p>
                </div>
              )}

              {result.methodology_disclosure && (
                <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
                  <div className="section-label" style={{ marginBottom: '0.6rem' }}>МЕЖІ МЕТОДУ — ЖИВО ВИМІРЯНО</div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: '0 0 0.6rem' }}>
                    {result.methodology_disclosure.method}
                  </p>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(110px, 1fr))', gap: '0.5rem', marginBottom: '0.6rem' }}>
                    {[
                      ['КУРОВАНІ ЦІЛІ', `${result.methodology_disclosure.measured_recall_at_default_settings.curated_targets_pct}%`],
                      ['ВИПАДКОВІ ЦІЛІ', `${result.methodology_disclosure.measured_recall_at_default_settings.random_targets_pct}%`],
                      ['РАЗОМ', `${result.methodology_disclosure.measured_recall_at_default_settings.combined_pct}%`],
                    ].map(([label, value]) => (
                      <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.6rem' }}>
                        <div className="section-label" style={{ marginBottom: '0.2rem', fontSize: '0.48rem' }}>{label}</div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: 'var(--amber)' }}>{value}</div>
                      </div>
                    ))}
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.5rem' }}>
                    {result.methodology_disclosure.measured_recall_at_default_settings.measured_on}. {result.methodology_disclosure.measured_recall_at_default_settings.note}
                  </p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: '0 0 0.5rem' }}>
                    {result.methodology_disclosure.domain_limit}
                  </p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', lineHeight: 1.6, margin: 0, fontStyle: 'italic' }}>
                    {result.methodology_disclosure.disclaimer}
                  </p>
                </div>
              )}

              {/* K-341 (21.09.2026): moved above the (potentially 1000-row,
                  see TOP-K default "auto") candidate table below -- was
                  previously rendered AFTER that table, so the Паспорт/PDF/
                  BibTeX buttons were unreachable without scrolling through
                  the entire candidate list first. Partner reported not
                  being able to find the "Паспорт" button at all. */}
              {result.certificate && (
                <div style={{ ...panelStyle, display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <Award size={16} style={{ color: 'var(--mint)', flexShrink: 0 }} />
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>
                    Сертифікат <b>{result.certificate.certificate_id}</b> видано ({result.certificate.compliance_standards.join(', ')})
                  </div>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.certificate.immutable_hash.slice(0, 24)}…</span>
                  <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                    <PublicationPackButtons
                      certificateHash={result.certificate.immutable_hash}
                      computationType="virtual_screening"
                      resultSummary={result.lead_compounds[0] ? `Top hit: ${result.lead_compounds[0].compound_id}, binding=${result.lead_compounds[0].binding_affinity_kcal_mol} kcal/mol` : undefined}
                    />
                    <CompoundPassportButton
                      pipelineId={result.pipeline_id}
                      target={result.target}
                      dataSource={result.data_source}
                      bestCompound={result.best_compound}
                      admetBest={result.admet_best}
                      certificate={result.certificate}
                      evidencePackage={result.evidence_package}
                      annexIvGapAnalysis={result.annex_iv_gap_analysis}
                      methodologyDisclosure={result.methodology_disclosure}
                      controlledSubstanceNotice={result.controlled_substance_notice}
                      blockchainAnchor={result.blockchain_anchor}
                      reproducibilityReceipt={result.reproducibility_receipt}
                    />
                  </div>
                </div>
              )}

              <div style={panelStyle}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>ТОП-{result.lead_compounds.length} КАНДИДАТІВ</div>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {[
                          'ID', 'MW', 'LOGP', 'BINDING (KCAL/MOL)', 'LIPINSKI', 'ADMET',
                          'PIC50', 'POTENCY', 'QED', 'HERG',
                          ...(result.lead_compounds.some(c => c.sa_score != null) ? ['SA'] : []),
                          ...(paretoSelect ? ['PARETO'] : []),
                        ].map(h => (
                          <SortableTh
                            key={h} label={h} sortKey={h}
                            activeKey={leadSort.sortKey} dir={leadSort.sortDir} onSort={leadSort.toggleSort}
                            style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}
                          />
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {leadSort.sorted.map((c, i) => (
                        <tr key={c.compound_id} style={{ borderBottom: '1px solid var(--border-dim)', background: i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                            {c.compound_id}
                            {c.pains_alert?.type !== 'NONE' && (
                              <span title={`PAINS-застереження: ${c.pains_alert.details.join(', ')} (наближення за властивостями — перевірте SMARTS/RDKit)`} style={{ marginLeft: '0.3rem', color: 'var(--amber)' }}>⚠</span>
                            )}
                          </td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{c.mw}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{c.logp}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', fontWeight: 700 }}>{c.binding_affinity_kcal_mol}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: c.lipinski_compliant ? 'var(--mint)' : 'var(--red)' }}>{c.lipinski_compliant ? '✓' : '✗'}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{(c.admet.overall * 100).toFixed(1)}%</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }} title={`IC50 = ${c.ic50_nm.toFixed(1)} nM`}>{c.pic50.toFixed(2)}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{c.potency_class.replace('_', ' ')}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{c.qed_score.toFixed(2)}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: c.herg_risk === 'HIGH' ? 'var(--red)' : c.herg_risk === 'MEDIUM' ? 'var(--amber)' : 'var(--mint)' }}>{c.herg_risk}</td>
                          {result.lead_compounds.some(lc => lc.sa_score != null) && (
                            <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                              {c.sa_score != null ? c.sa_score.toFixed(1) : '—'}
                            </td>
                          )}
                          {paretoSelect && (
                            <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: c.is_pareto_optimal ? 'var(--mint)' : 'var(--text-dim)', fontWeight: c.is_pareto_optimal ? 700 : 400 }}>
                              {c.is_pareto_optimal ? '★ optimal' : '—'}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <ComplianceEvidencePanel
                evidencePackage={result.evidence_package}
                gapAnalysis={result.annex_iv_gap_analysis}
                declarationTemplate={result.declaration_of_conformity_template}
              />

              {result.reproducibility_receipt && (
                <div style={{ ...panelStyle, display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                    SHA-256 РЕСІПТ ВІДТВОРЮВАНОСТІ:
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                    {result.reproducibility_receipt.receipt_hash.slice(0, 16)}…
                  </span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                    code={result.reproducibility_receipt.code_version}
                  </span>
                </div>
              )}

              {result.blockchain_anchor && (
                <div style={{ ...panelStyle, borderLeft: `3px solid ${result.blockchain_anchor.anchored ? 'var(--mint)' : 'var(--amber)'}`, display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
                    POLYGON AMOY АНКОР:
                  </span>
                  {result.blockchain_anchor.anchored ? (
                    <>
                      <a
                        href={`https://amoy.polygonscan.com/tx/${result.blockchain_anchor.tx_hash}`}
                        target="_blank" rel="noopener noreferrer"
                        style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', fontWeight: 600, textDecoration: 'underline' }}
                      >
                        {result.blockchain_anchor.tx_hash.slice(0, 18)}… ↗
                      </a>
                      <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                        contract={result.blockchain_anchor.contract_address.slice(0, 10)}…
                      </span>
                    </>
                  ) : (
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                      не заанкоровано — {result.blockchain_anchor.reason}
                    </span>
                  )}
                </div>
              )}

              <NextStepsPanel
                helpAnchor="discover-screen"
                items={[
                  { text: 'Зберегти найкращі сполуки у бібліотеку', href: '/library' },
                  { text: 'Перевірити один із кандидатів окремо, з повним скринінгом', href: '/screen' },
                ]}
              />
            </>
          )}
        </>
      ) : (
        <>
          <div style={panelStyle}>
            <button
              onClick={runBenchmark}
              disabled={benchRunning}
              style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.55rem 1rem', background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, cursor: 'pointer', opacity: benchRunning ? 0.5 : 1 }}
            >
              {benchRunning ? <Loader2 size={13} /> : <Zap size={13} />}
              ЗАПУСТИТИ БЕНЧМАРК (10К → 10 МЛРД)
            </button>
            {benchError && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{benchError}</div>}
          </div>

          {bench && (
            <>
              <div style={{ ...panelStyle, borderLeft: `3px solid ${bench.o1_proof.verdict.includes('CONFIRMED') ? 'var(--mint)' : 'var(--amber)'}` }}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>ДОКАЗ O(1)</div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
                  {[
                    ['СКАН 10К', bench.o1_proof.amplitude_scan_10k],
                    ['СКАН 100М', bench.o1_proof.amplitude_scan_100M],
                    ...(bench.o1_proof.amplitude_scan_max
                      ? [[`МАКС. БАЗА (${bench.o1_proof.amplitude_scan_max.library_size.toLocaleString('uk-UA')})`, bench.o1_proof.amplitude_scan_max.amplitude_ms]] as [string, string][]
                      : []),
                    ['СПІВВІДНОШЕННЯ', `${bench.o1_proof.ratio}×`],
                    ['ВЕРДИКТ', bench.o1_proof.verdict],
                  ].map(([label, value]) => (
                    <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                      <div className="section-label" style={{ marginBottom: '0.25rem', fontSize: '0.5rem' }}>{label}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div style={panelStyle}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>МАСШТАБУВАННЯ (СИНТЕТИЧНЕ)</div>
                <div style={{ overflowX: 'auto' }}>
                  <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                    <thead>
                      <tr style={{ borderBottom: '1px solid var(--border)' }}>
                        {['РОЗМІР БІБЛІОТЕКИ', '√N ОЦІНЕНО', 'ЕКОНОМІЯ', 'ЧАС ОРАКУЛА', 'ЗАГАЛЬНИЙ ЧАС'].map(h => (
                          <th key={h} style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {bench.benchmark_results.map((r, i) => (
                        <tr key={r.library_size} style={{ borderBottom: '1px solid var(--border-dim)', background: i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', fontWeight: 600 }}>{r.library_size.toLocaleString()}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{r.sqrt_n_evaluated.toLocaleString()}</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{r.savings_pct}%</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--cyan)' }}>{r.amplitude_ms.toFixed(3)} мс</td>
                          <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', fontWeight: 700 }}>{r.total_ms.toFixed(1)} мс</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {bench.real_library_comparison && (
                  <div style={{ marginTop: '0.75rem', padding: '0.6rem', background: 'var(--bg-void)', border: '1px solid var(--mint)' }}>
                    {'error' in bench.real_library_comparison ? (
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{bench.real_library_comparison.error}</div>
                    ) : (
                      <>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--mint)', marginBottom: '0.3rem' }}>
                          РЕАЛЬНА БІБЛІОТЕКА: {bench.real_library_comparison.library_size.toLocaleString()} сполук, оцінено {bench.real_library_comparison.sqrt_n_evaluated.toLocaleString()}, {bench.real_library_comparison.total_ms.toFixed(1)} мс
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{bench.real_library_comparison.note}</div>
                      </>
                    )}
                  </div>
                )}
              </div>

              <div style={panelStyle}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>ТРАДИЦІЙНИЙ ПІДХІД VS REALITYFORGE</div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.6rem' }}>
                  {Object.entries(bench.breakthrough_comparison.traditional).map(([key, trad]) => (
                    <div key={key} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                      <div className="section-label" style={{ marginBottom: '0.3rem', fontSize: '0.5rem' }}>{key.replace('library_', '').toUpperCase()}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)', marginBottom: '0.2rem' }}>Традиційно: {trad}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)' }}>RealityForge: {bench.breakthrough_comparison.realityforge[key]}</div>
                    </div>
                  ))}
                </div>
              </div>

              <NextStepsPanel helpAnchor="discover-benchmark" items={[]} />
            </>
          )}
        </>
      )}

      <div style={{ ...panelStyle, display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
        <Beaker size={14} style={{ color: 'var(--text-dim)', flexShrink: 0 }} />
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          O(1) стосується лише кроку амплітудного оракула (один виклик, незалежний від розміру бібліотеки).
          Повний пайплайн — O(√M·D): Precognition скорочує кількість оцінюваних сполук з M до √M, а не виконує весь скринінг за O(1).
        </p>
      </div>
    </div>
  );
}
