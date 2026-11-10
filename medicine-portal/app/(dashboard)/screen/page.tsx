'use client';

import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  AlertCircle, AlertTriangle, Award, Beaker, CheckCircle2, ChevronDown, ChevronUp,
  Coins, Crosshair, Download, Droplets, Eye, FlaskConical, Gauge, Layers, Loader2, Search, Shield, ShieldCheck, Sparkles, Target, Upload, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { MoleculeStructure } from '@/components/MoleculeStructure';
import { ComplianceEvidencePanel } from '@/components/ComplianceEvidencePanel';
import { PublicationPackButtons } from '@/components/PublicationPackButtons';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import { PrecognitionDisclosure, type PrecognitionDisclosureData } from '@/components/PrecognitionDisclosure';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

// Partner, 23.09.2026: click-to-sort ordinal ranks, shared across every
// results table in this file (same pattern as /discover, /library, /unified).
const RISK_RANK: Record<string, number> = { LOW: 0, MEDIUM: 1, HIGH: 2 };
const POTENCY_RANK: Record<string, number> = {
  INACTIVE: 0, WEAK: 1, MODERATE: 2, POTENT: 3, VERY_POTENT: 4, ULTRA_POTENT: 5,
};

// ─── Types (matching api/routes/pharma.py response shapes exactly) ───────────

interface PainsAlert {
  type: string;
  count: number;
  details: string[];
}

interface ScreenHit {
  id: string;
  smiles: string | null;
  binding_energy_kcal_mol: number;
  ic50_nm: number;
  pic50: number;
  drug_potency_class: string;
  qed_score: number;
  sa_score: number | null; // 1 (easy) - 10 (hard) synthetic accessibility, RDKit SA_Score
  lipinski_compliant: boolean;
  herg_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  cyp3a4_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  pains_alert: PainsAlert;
  is_anomalous?: boolean;
  anomaly_score?: number;
  anomaly_contributing_features?: string[] | null;
  is_pareto_optimal?: boolean;
  drug_size_class: string;
  target_similarity: number | null; // set only when this compound matched a curated target (see ScreenResult.target_match)
  candidate_score: number; // H_candidate — always present, only the sort order changes with rank_by
  // Set only when binding_model='hamiltonian_v1' (K-238 audit finding).
  hamiltonian_breakdown: { core_kcal: number; entropy_kcal: number; env_correction_kcal: number; ph: number } | null;
  // K-456 (03.10.2026, lab-standards research pass, audit/findings/K.md):
  // standard medicinal-chemistry hit-triage metrics (DataWarrior/QikProp/
  // Hopkins 2004/Leeson & Springthorpe 2007), previously entirely absent.
  // null on ligand_efficiency/lelp/heavy_atom_count/fsp3_estimate when
  // the hit had no `smiles`; percent_human_oral_absorption/
  // lipophilic_efficiency never need it and are always populated.
  percent_human_oral_absorption: number;
  lipophilic_efficiency: number;
  ligand_efficiency: number | null;
  lelp: number | null;
  heavy_atom_count: number | null;
  fsp3_estimate: number | null;
}

interface TargetMatch {
  similarity: number;
  target_key: string;
  target_name: string;
  chembl_target_id: string;
  n_reference_compounds: number;
  // K-206 (01.09.2026): honest external-validation status —
  // core/target_prefilter_validation.py, docs/papers/
  // PAPER_PREFILTER_INVENTION_2026.md.
  validation: {
    externally_validated: boolean;
    benchmarks_tested: string[];
    note: string;
  };
}

interface ScreenResult {
  status: string;
  quantum_engine: string;
  compounds_screened: number;
  hits: ScreenHit[];
  hit_rate_pct: number;
  best_binding_energy: number;
  best_ic50_nm: number;
  best_pic50: number;
  potent_hits_count: number;
  anomalous_hits_count: number | null;
  pareto_optimal_hits_count: number | null;
  computation_time_ms: number;
  target_match: TargetMatch | null;
  methodology_notes: string[];
  // K-238 audit finding: always computed, never rendered.
  entanglement_analysis: { eni: number; domain: string; feynman_boundary_crossed: boolean; recommendation: string; source: string } | null;
  precision_proof: { decimal_value: string; proof_hash: string; precision: string; deterministic: boolean } | null;
  eu_ai_act_cert: { certificate_id: string; issued_at: string; risk_level: string; overall_score: number; immutable_hash: string } | null;
  reproducibility_receipt: ReproducibilityReceipt | null;
}

// Proof-by-recomputation: same (method, inputs) -> bit-identical receipt_hash.
// See core/reproducibility_receipt.py — recompute_fn(**inputs) and compare
// output_hash, not a lookup against a stored record.
interface ReproducibilityReceipt {
  method: string;
  seed: number | null;
  code_version: string;
  input_hash: string;
  output_hash: string;
  receipt_hash: string;
  issued_at: string;
}

interface TokenImportance {
  position: number;
  token: string;
  attention_weight: number;
  relative_importance: number;
}

interface ToxicityResult {
  status: string;
  smiles: string;
  predictions: Record<string, number>;
  model_info: { held_out_roc_auc?: number; macro_roc_auc?: number; [k: string]: unknown };
  computation_time_ms: number;
  token_importance?: TokenImportance[] | null;
  explanation_method?: string | null;
  explanation_note?: string | null;
}

interface BudgetSelectResult {
  status: string;
  k_select: number;
  compounds_considered: number;
  selected_ids: string[];
  energy: number;
  is_feasible: boolean;
  mean_pairwise_similarity: number;
  elapsed_ms: number;
}

interface AdmetResult {
  id: string;
  caco2_class: string;
  estimated_bioavailability_pct: number;
  bcs_class: string;
  bbb_class: string;
  bbb_class_source: 'ml' | 'rule';
  p_bbb_plus: number | null;
  p_bbb_plus_uncertainty: number | null;   // RandomForest tree-vote std, 2026-08-11
  p_pgp_substrate: number | null;
  p_pgp_substrate_uncertainty: number | null;
  plasma_protein_binding_pct: number;
  vd_l_kg: number;
  cyp3a4_risk: string;
  metabolic_stability: string;
  estimated_half_life_h: number;
  // K-456 (03.10.2026, lab-standards research pass, audit/findings/
  // K.md): already computed server-side to derive estimated_half_life_h
  // (t½=0.693×Vd/CL), never returned until now -- clearance is a
  // standard, independently-reported PK parameter in its own right.
  clearance_l_h_kg: number;
  excretion_route: string;
  herg_risk: string;
  herg_risk_source: 'ml' | 'rule';
  p_herg_blocker: number | null;
  p_herg_blocker_uncertainty: number | null;
  ames_mutagenicity_risk: string;
  hepatotoxicity_risk: string;
  hepatotoxicity_risk_source: 'ml' | 'rule';
  p_dili: number | null;
  p_dili_uncertainty: number | null;
  overall_drug_likeness: number;
  verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
  improvement_suggestions: string[];
  methodology_notes: string[];
  reproducibility_receipt: ReproducibilityReceipt | null;
}

// Off-target selectivity comparison (POST /pharma/screen/selectivity-smiles)
interface SelectivityPerTarget {
  binding_energy_kcal_mol: number;
  ic50_nm: number;
  pic50: number;
  is_hit: boolean;
  lipophilic_efficiency: number;
}

interface SelectivityResultRow {
  id: string;
  smiles: string;
  per_target: Record<string, SelectivityPerTarget>;
  most_selective_for: string;
  selectivity_index: number;
  selectivity_class: 'highly_selective' | 'selective' | 'non_selective';
}

interface SelectivityResponse {
  status: string;
  quantum_engine: string;
  targets: string[];
  compounds_screened: number;
  results: SelectivityResultRow[];
  computation_time_ms: number;
}

// Physicochemistry / ADME profiling (POST /pharma/physicochemistry-smiles)
interface PhysChemResultRow {
  id: string;
  smiles: string;
  pka_acid: number | null;
  pka_base: number | null;
  ionization_type: string;
  pka_confidence: number;
  ph_target: number;
  fraction_ionized_pct: number;
  ionization_state: string;
  // K-456 (03.10.2026, lab-standards research pass, audit/findings/
  // K.md): logP alone is the wrong lipophilicity figure for any
  // ionizable compound at physiological pH -- derived from pKa/
  // ionization_type already above, equals logp exactly when neutral.
  logd: number;
  logs_mol_l: number;
  solubility_mol_l: number;
  solubility_mg_ml: number;
  solubility_class: string;
  bcs_solubility_flag: string;
  bcs_class: string;
  lipinski_violations: string[];
  lipinski_pass: boolean;
  formulation_recommendation: string[];
}

interface PhysChemResponse {
  status: string;
  quantum_engine: string;
  compounds_analyzed: number;
  qubits_used: number;
  ph_target: number;
  results: PhysChemResultRow[];
  computation_time_ms: number;
}

// SDF upload (multipart) — JSON-mode response shape
interface SdfJsonResult {
  molecules_processed: number;
  elapsed_ms: number;
  results: Array<Record<string, unknown>>;
}

// Cascade multi-stage screening — matches api/routes/pharma_cascade.py exactly
interface CascadeStageResult {
  stage_index: number;
  stage_type: string;
  min_score_threshold: number;
  top_k_pct_target: number;
  input_count: number;
  passed_count: number;
  rejected_count: number;
  actual_retention_pct: number;
  mean_score_of_input: number;
  top_score: number;
  rejection_reasons: Record<string, number>;
  processing_ms: number;
}

interface CascadeCandidate {
  rank: number;
  compound_id: string;
  cascade_score: number;
  stage_scores: Record<string, number>;
  mw: number | null;
  logp: number | null;
  hbd: number | null;
  hba: number | null;
  rot_bonds: number | null;
  tpsa: number | null;
  // 2026-08-20: same medicinal-chemistry fields /pharma/screen has always
  // returned, wired into the cascade pipeline too. No sa_score here --
  // this endpoint is always synthetic_demonstration (no SMILES, ever).
  binding_affinity_kcal_mol: number;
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

interface CascadeResponse {
  cascade_id: string;
  target: string;
  total_input: number;
  precognition_sample: number;
  stage_results: CascadeStageResult[];
  top_candidates: CascadeCandidate[];
  cascade_efficiency: {
    total_screened: number;
    final_candidates: number;
    final_pct_of_library: number;
    reduction_factor: string;
    stage_retention_chain: string;
    precognition_savings_pct: number;
    precognition_disclosure?: PrecognitionDisclosureData | null;
    engine_used: string;
    amplitude: number;
  };
  processing_ms: number;
  eu_ai_act_cert: { certificate_id: string; risk_level: string; overall_score: number; immutable_hash: string } | null;
  integrity_hash: string;
  data_source: string;
  data_source_note: string;
  reproducibility_receipt: ReproducibilityReceipt | null;
  // api/utils/eu_ai_act.py -- opt-in via include_evidence_package/
  // include_gap_analysis/include_declaration_template (same shape as
  // discover/page.tsx's DiscoveryResponse). null unless requested.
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

// POST /universal-cascade/screen (api/routes/universal_cascade.py) --
// generalized cascade_screen across 5 domain templates + 5 modes. Shares
// _cascade_pipeline with cascade_screen, so stage_results/top_candidates/
// evidence artifacts are the identical shapes as CascadeResponse above.
interface UniversalCascadeRound {
  round: number;
  min_score_delta: number;
  top_k_factor: number;
  n_survivors: number;
  survival_pct: number;
  top_candidates: CascadeCandidate[];
  stage_results: CascadeStageResult[];
  processing_ms: number;
}

interface UniversalCascadeJob {
  job_id: string;
  mode: string;
  template: string;
  template_name: string;
  target: string;
  total_input: number;
  precognition_sample: number;
  precognition_disclosure?: PrecognitionDisclosureData | null;
  amplitude: number;
  engine_used: string;
  stage_results?: CascadeStageResult[];
  top_candidates?: CascadeCandidate[];
  n_survivors?: number;
  cascade_efficiency?: {
    total_screened: number;
    final_candidates: number;
    final_pct_of_library: number;
    reduction_factor: string;
    stage_retention_chain: string;
    target_hit_pct: number | null;
    engine_used: string;
  };
  // ITERATIVE mode only
  n_rounds?: number;
  rounds?: UniversalCascadeRound[];
  iterative_summary?: { progressive_tightening: number[] };
  // CALIBRATE and VALIDATE modes -- present in the API response since this
  // endpoint's introduction, but never rendered here until this fix: a
  // researcher who picked VALIDATE specifically for its promised "вердикт"
  // (per this tab's own description text) got the exact same result view
  // as STANDARD, with pipeline_verdict/consistency_score silently dropped.
  calibration?: {
    n_rejectees: number;
    n_escaped: number;
    escape_rate: number;
    tune_needed: boolean;
    interpretation: string;
    tuned_stages?: Array<{ stage_type: string; min_score: number; top_k_pct: number }>;
  };
  validation_summary?: {
    consistency_score: number;
    escape_rate: number;
    pipeline_verdict: 'PRODUCTION_READY' | 'DEPLOY_WITH_MONITORING' | 'TUNE_BEFORE_DEPLOY';
    stage_count: number;
    n_rejectees_tested: number;
  };
  processing_ms: number;
  integrity_hash: string;
  reproducibility_receipt: ReproducibilityReceipt | null;
  eu_ai_act_cert: { certificate_id: string; risk_level: string; immutable_hash: string } | null;
  evidence_package: CascadeResponse['evidence_package'];
  annex_iv_gap_analysis: CascadeResponse['annex_iv_gap_analysis'];
  declaration_of_conformity_template: CascadeResponse['declaration_of_conformity_template'];
}

interface UniversalCascadeResponse {
  status: string;
  job: UniversalCascadeJob;
}

const UCF_TEMPLATES: Array<{ id: string; name: string; description: string }> = [
  { id: 'pharma', name: 'Фармацевтика', description: 'Стандартний каскад для пероральних лікоподібних молекул' },
  { id: 'antibiotic', name: 'Антибіотики', description: "Послаблений Lipinski (більші/полярні сполуки), жорсткіший ADMET" },
  { id: 'antiviral', name: 'Противірусні', description: 'Пріоритет зв\'язування, строгий VQE-поріг' },
  { id: 'materials', name: 'Матеріалознавство', description: '2-етапний фільтр (Lipinski+ADMET), без VQE — для не-лікарських сполук' },
  { id: 'genomics', name: 'Геноміка', description: 'Нуклеозидні/нуклеотидні аналоги' },
];

// 2026-08-24: was missing VALIDATE entirely (real backend mode, needs no
// extra request fields -- CALIBRATE + consistency_score/pipeline_verdict
// in the response) -- users had no way to select it through this UI.
// CUSTOM deliberately excluded: it requires a caller-supplied
// custom_stages list (api/routes/universal_cascade.py line ~304) that
// this form has no editor for -- selecting it here would just 400.
const UCF_MODES: Array<{ id: string; label: string }> = [
  { id: 'STANDARD', label: 'STANDARD' },
  { id: 'ITERATIVE', label: 'ITERATIVE (3 раунди)' },
  { id: 'CALIBRATE', label: 'CALIBRATE' },
  { id: 'VALIDATE', label: 'VALIDATE (+ verdict)' },
];

// GET /universal-cascade/templates -- live source of truth for which
// templates/modes actually exist server-side. UCF_TEMPLATES/UCF_MODES
// above carry the Ukrainian labels (kept, since the API only returns
// English name/description) but were never cross-checked against the
// live endpoint -- found auditing this page (0 calls to /templates
// anywhere in the file). Any template/mode the backend adds later that
// isn't in the static Ukrainian list still appears (English label,
// better than invisible).
interface LiveTemplatesResponse {
  total: number;
  templates: Record<string, { name: string; description: string; n_stages: number; target_hit_pct: number }>;
  modes: string[];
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

const RISK_COLOR: Record<string, string> = {
  HIGH: 'var(--red)', LOW: 'var(--mint)', MEDIUM: 'var(--amber)',
};

const VERDICT_COLOR: Record<string, string> = {
  PROMISING: 'var(--mint)', BORDERLINE: 'var(--amber)', POOR: 'var(--red)',
};

const SELECTIVITY_COLOR: Record<string, string> = {
  highly_selective: 'var(--mint)', selective: 'var(--cyan)', non_selective: 'var(--text-dim)',
};

const SOLUBILITY_COLOR: Record<string, string> = {
  HIGHLY_SOLUBLE: 'var(--mint)', SOLUBLE: 'var(--mint)', MODERATELY_SOLUBLE: 'var(--cyan)',
  SLIGHTLY_SOLUBLE: 'var(--amber)', POORLY_SOLUBLE: 'var(--amber)', INSOLUBLE: 'var(--red)',
};

const DEFAULT_COMPOUNDS = `Ibuprofen
Aspirin
Paracetamol
Caffeine
Naproxen`;

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.7rem 0.9rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
      <AlertCircle size={15} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function apiErrMsg(err: unknown, fallback: string): string {
  return extractApiError(err, fallback);
}

async function resolveSmiles(names: string[]): Promise<{ resolved: Array<{ query: string; smiles: string }>; notFound: string[] }> {
  const lookupResp = await apiClient.post('/pharma-chem/batch-lookup', { molecules: names, top_n: names.length });
  const allResults: Array<{ query: string; smiles: string | null; found: boolean }> = lookupResp.data?.all_results ?? [];
  const resolved = allResults.filter(r => r.found && r.smiles).map(r => ({ query: r.query, smiles: r.smiles as string }));
  const notFound = allResults.filter(r => !r.found).map(r => r.query);
  return { resolved, notFound };
}

// Compact, honest proof-of-reproducibility badge — no "verify" button here
// (unlike /discover's plate-layout receipt) since there's no server-side
// re-verify endpoint for ADMET/screen results yet; showing the hash without
// a working verify action would overclaim, so this stays read-only.
function ReceiptBadge({ receipt }: { receipt: ReproducibilityReceipt | null }) {
  if (!receipt) return null;
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap',
      borderTop: '1px solid var(--border)', paddingTop: '0.5rem', marginTop: '0.5rem',
    }}>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
        SHA-256 РЕСІПТ ВІДТВОРЮВАНОСТІ:
      </span>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', fontWeight: 600 }}>
        {receipt.receipt_hash.slice(0, 16)}…
      </span>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)' }}>
        code={receipt.code_version}
      </span>
    </div>
  );
}

function AdmetPanel({ admet }: { admet: AdmetResult }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.9rem', marginTop: '0.4rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.7rem' }}>
        <Shield size={13} style={{ color: VERDICT_COLOR[admet.verdict] }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: VERDICT_COLOR[admet.verdict] }}>
          {admet.verdict === 'PROMISING' ? 'ПЕРСПЕКТИВНО' : admet.verdict === 'BORDERLINE' ? 'НА МЕЖІ' : 'СЛАБКО'}
        </span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
          (лікоподібність {(admet.overall_drug_likeness * 100).toFixed(0)}%)
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem', marginBottom: '0.7rem' }}>
        {[
          { label: 'CACO-2', value: admet.caco2_class },
          { label: 'БІОДОСТУПНІСТЬ', value: `${admet.estimated_bioavailability_pct}%` },
          { label: 'BCS КЛАС', value: admet.bcs_class },
          { label: "ЗВ'ЯЗУВАННЯ З БІЛКАМИ ПЛАЗМИ", value: `${admet.plasma_protein_binding_pct}%` },
          { label: 'ПЕРІОД НАПІВВИВЕДЕННЯ', value: `${admet.estimated_half_life_h} год` },
          { label: 'КЛІРЕНС (CL)', value: `${admet.clearance_l_h_kg} л/год/кг` },
          { label: 'ШЛЯХ ВИВЕДЕННЯ', value: admet.excretion_route },
          { label: 'МЕТАБОЛІЧНА СТАБІЛЬНІСТЬ', value: admet.metabolic_stability },
        ].map(f => (
          <div key={f.label}>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.15rem' }}>{f.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
          </div>
        ))}
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.15rem' }}>ГЕМАТОЕНЦЕФАЛІЧНИЙ БАР&#39;ЄР</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)' }}>{admet.bbb_class}</span>
            <span
              title={admet.bbb_class_source === 'ml'
                ? `ML-модель (RandomForest, BBB+P-gp), p(BBB+)=${admet.p_bbb_plus ?? '—'} (±${admet.p_bbb_plus_uncertainty ?? '—'}), p(P-gp субстрат)=${admet.p_pgp_substrate ?? '—'} (±${admet.p_pgp_substrate_uncertainty ?? '—'}) — ± це розкид голосів дерев лісу, реальна невизначеність, не декор`
                : 'Правило пасивної дифузії (Pajouhesh-Lenz) — не бачить активний транспорт'}
              style={{
                fontFamily: 'var(--font-mono)', fontSize: '0.5rem', fontWeight: 700,
                padding: '0.05rem 0.3rem', borderRadius: '3px', cursor: 'help',
                ...(admet.bbb_class_source === 'ml'
                  ? { background: 'var(--mint-dim)', color: 'var(--mint)', border: '1px solid var(--mint)' }
                  : { background: 'var(--amber-dim)', color: 'var(--amber)', border: '1px solid var(--amber)' }),
              }}
            >
              {admet.bbb_class_source === 'ml' ? 'ML' : 'ПРАВИЛО'}
            </span>
          </div>
        </div>
      </div>
      <div style={{ display: 'flex', gap: '0.6rem', marginBottom: '0.7rem', flexWrap: 'wrap' }}>
        {[
          {
            label: 'hERG', value: admet.herg_risk, source: admet.herg_risk_source,
            title: admet.herg_risk_source === 'ml'
              ? `ML-модель (RandomForest), p(блокатор)=${admet.p_herg_blocker ?? '—'} (±${admet.p_herg_blocker_uncertainty ?? '—'})`
              : 'Правило logP/MW (Redfern 2003) — не навчена модель',
          },
          { label: 'AMES (МУТАГЕННІСТЬ)', value: admet.ames_mutagenicity_risk, source: null, title: 'Правило (структурний проксі) — навченої моделі немає' },
          {
            label: 'ГЕПАТОТОКСИЧНІСТЬ', value: admet.hepatotoxicity_risk, source: admet.hepatotoxicity_risk_source,
            title: admet.hepatotoxicity_risk_source === 'ml'
              ? `ML-модель (RandomForest, DILIrank), p(DILI)=${admet.p_dili ?? '—'} (±${admet.p_dili_uncertainty ?? '—'})`
              : 'Правило logP/MW/CYP3A4 (Mulliner 2016) — не навчена модель',
          },
        ].map(f => (
          <div key={f.label} title={f.title} style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', border: `1px solid ${RISK_COLOR[f.value] ?? 'var(--border)'}`, padding: '0.2rem 0.5rem', cursor: 'help' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{f.label}</span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: RISK_COLOR[f.value] ?? 'var(--text-primary)' }}>{f.value}</span>
            {f.source && (
              <span style={{
                fontFamily: 'var(--font-mono)', fontSize: '0.42rem', fontWeight: 700,
                padding: '0.02rem 0.25rem', borderRadius: '3px',
                ...(f.source === 'ml'
                  ? { background: 'var(--mint-dim)', color: 'var(--mint)', border: '1px solid var(--mint)' }
                  : { background: 'var(--amber-dim)', color: 'var(--amber)', border: '1px solid var(--amber)' }),
              }}>{f.source === 'ml' ? 'ML' : 'ПРАВИЛО'}</span>
            )}
          </div>
        ))}
      </div>
      {admet.improvement_suggestions.length > 0 && (
        <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.6rem' }}>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.3rem' }}>РЕКОМЕНДАЦІЇ</div>
          {admet.improvement_suggestions.map((s, i) => (
            <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>· {s}</div>
          ))}
        </div>
      )}
      {admet.methodology_notes?.length > 0 && (
        <details style={{ borderTop: '1px solid var(--border)', paddingTop: '0.6rem', marginTop: admet.improvement_suggestions.length > 0 ? '0.6rem' : 0 }}>
          <summary style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', letterSpacing: '0.06em', cursor: 'pointer' }}>
            МЕТОДОЛОГІЯ ТА МЕЖІ ТОЧНОСТІ
          </summary>
          {admet.methodology_notes.map((n, i) => (
            <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.5, marginTop: '0.4rem' }}>{n}</div>
          ))}
        </details>
      )}
      <ReceiptBadge receipt={admet.reproducibility_receipt} />
    </div>
  );
}

const TOX21_LABELS: Record<string, string> = {
  'NR-AR': 'Андрогеновий рец.', 'NR-AR-LBD': 'AR (LBD)', 'NR-AhR': 'Ah рецептор',
  'NR-Aromatase': 'Ароматаза', 'NR-ER': 'Естрогеновий рец.', 'NR-ER-LBD': 'ER (LBD)',
  'NR-PPAR-gamma': 'PPAR-γ', 'SR-ARE': 'Окисний стрес (ARE)', 'SR-ATAD5': 'ДНК-репарація',
  'SR-HSE': 'Тепловий шок', 'SR-MMP': 'Мітохондрії (MMP)', 'SR-p53': 'p53 (пошкодження ДНК)',
};

function TokenImportanceStrip({ tox }: { tox: ToxicityResult }) {
  const tokens = tox.token_importance;
  if (!tokens || tokens.length === 0) return null;
  return (
    <div style={{ marginTop: '0.7rem', paddingTop: '0.7rem', borderTop: '1px solid var(--border-dim)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.4rem' }}>
        <Eye size={12} style={{ color: 'var(--cyan)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          НА ЩО МОДЕЛЬ ЗВЕРНУЛА УВАГУ
        </span>
      </div>
      <div
        style={{
          fontFamily: 'var(--font-mono)', fontSize: '0.78rem', lineHeight: 1.9,
          padding: '0.5rem 0.6rem', background: 'var(--bg-panel)', border: '1px solid var(--border-dim)',
          wordBreak: 'break-all',
        }}
      >
        {tokens.map((t) => (
          <span
            key={t.position}
            title={`${t.token} · вага уваги ${t.attention_weight.toFixed(4)} · відносна ${(t.relative_importance * 100).toFixed(0)}%`}
            style={{
              background: `rgba(255, 140, 60, ${t.relative_importance * 0.75})`,
              padding: '0.05rem 0.02rem',
              borderRadius: '2px',
            }}
          >
            {t.token}
          </span>
        ))}
      </div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.54rem', color: 'var(--text-dim)', marginTop: '0.4rem', lineHeight: 1.5 }}>
        {tox.explanation_note ?? 'Реальна вага уваги останнього шару моделі на кожен токен SMILES — не формальна причинна атрибуція (не SHAP/Integrated Gradients).'}
      </div>
    </div>
  );
}

function Tox21Panel({ tox }: { tox: ToxicityResult }) {
  const auc = tox.model_info?.held_out_roc_auc ?? tox.model_info?.macro_roc_auc;
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.9rem', marginTop: '0.4rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.7rem' }}>
        <FlaskConical size={13} style={{ color: 'var(--cyan)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          AQUA — ПРОГНОЗУВАННЯ ТОКСИЧНОСТІ
        </span>
        {typeof auc === 'number' && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
            (навчена модель, held-out ROC-AUC {auc.toFixed(3)})
          </span>
        )}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.4rem' }}>
        {Object.entries(tox.predictions).map(([task, prob]) => {
          const color = prob >= 0.66 ? 'var(--red)' : prob >= 0.33 ? 'var(--amber)' : 'var(--mint)';
          return (
            <div key={task} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', minWidth: '110px' }} title={task}>
                {TOX21_LABELS[task] ?? task}
              </span>
              <div style={{ flex: 1, height: '5px', background: 'var(--bg-panel)', border: '1px solid var(--border-dim)' }}>
                <div style={{ width: `${Math.round(prob * 100)}%`, height: '100%', background: color }} />
              </div>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: 700, color, minWidth: '32px', textAlign: 'right' }}>
                {(prob * 100).toFixed(0)}%
              </span>
            </div>
          );
        })}
      </div>
      <TokenImportanceStrip tox={tox} />
    </div>
  );
}

function HitRow({ hit, budgetSelected }: { hit: ScreenHit; budgetSelected: boolean }) {
  const [expanded, setExpanded] = useState(false);
  const [admet, setAdmet] = useState<AdmetResult | null>(null);
  const [admetLoading, setAdmetLoading] = useState(false);
  const [admetError, setAdmetError] = useState<string | null>(null);

  const [toxExpanded, setToxExpanded] = useState(false);
  const [tox, setTox] = useState<ToxicityResult | null>(null);
  const [toxLoading, setToxLoading] = useState(false);
  const [toxError, setToxError] = useState<string | null>(null);

  async function toggleAdmet() {
    if (expanded) { setExpanded(false); return; }
    setExpanded(true);
    if (admet || admetLoading) return;
    setAdmetLoading(true);
    setAdmetError(null);
    try {
      const r = await apiClient.post('/pharma/admet-smiles', { smiles: hit.smiles, name: hit.id });
      setAdmet(r.data);
    } catch (err: unknown) {
      setAdmetError(apiErrMsg(err, 'Не вдалося отримати ADMET'));
    } finally {
      setAdmetLoading(false);
    }
  }

  async function toggleTox() {
    if (toxExpanded) { setToxExpanded(false); return; }
    setToxExpanded(true);
    if (tox || toxLoading) return;
    setToxLoading(true);
    setToxError(null);
    try {
      const r = await apiClient.post('/pharma/toxicity-predict', { smiles: hit.smiles, explain: true });
      setTox(r.data);
    } catch (err: unknown) {
      setToxError(apiErrMsg(err, 'Не вдалося отримати прогноз токсичності'));
    } finally {
      setToxLoading(false);
    }
  }

  return (
    <div style={{ borderBottom: '1px solid var(--border-dim)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', padding: '0.55rem 0.3rem', flexWrap: 'wrap' }}>
        <MoleculeStructure smiles={hit.smiles} size={48} title={hit.id} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)', minWidth: '55px' }}>{hit.id}</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', fontWeight: 700 }}>{hit.binding_energy_kcal_mol.toFixed(2)} ккал/моль</span>
        {hit.hamiltonian_breakdown && (
          <span
            title={`H_bind (hamiltonian_v1): core ${hit.hamiltonian_breakdown.core_kcal.toFixed(2)} + ентропія ${hit.hamiltonian_breakdown.entropy_kcal.toFixed(2)} + pH-корекція (${hit.hamiltonian_breakdown.ph}) ${hit.hamiltonian_breakdown.env_correction_kcal.toFixed(2)} ккал/моль`}
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.05rem 0.3rem', cursor: 'help' }}
          >
            H_bind
          </span>
        )}
        <span
          title="H_candidate: багатоцільовий бал (ефективність+QED+селективність−токсичність), рахується завжди незалежно від того, чи сортування ним керується"
          style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', cursor: 'help' }}
        >
          H_cand {hit.candidate_score.toFixed(2)}
        </span>
        {hit.target_similarity != null && (
          <span
            title="Структурна (Tanimoto) подібність до реальних активних сполук цієї мішені — не докінг"
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--mint)', border: '1px solid var(--mint)', borderRadius: '3px', padding: '0.05rem 0.3rem', cursor: 'help' }}
          >
            similarity {(hit.target_similarity * 100).toFixed(0)}%
          </span>
        )}
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>IC50 {hit.ic50_nm.toFixed(1)} нМ · pIC50 {hit.pic50}</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>QED {hit.qed_score}</span>
        {hit.ligand_efficiency != null && (
          <span
            title="Ligand Efficiency = pIC50×1.37/важкі атоми (Hopkins et al. 2004). Drug-like лід: LE ≥ 0.3"
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: hit.ligand_efficiency >= 0.3 ? 'var(--mint)' : 'var(--text-dim)' }}
          >
            LE {hit.ligand_efficiency.toFixed(2)}
          </span>
        )}
        <span
          title="Lipophilic Ligand Efficiency = pIC50 − logP (Leeson & Springthorpe 2007). Лід: LLE ≥ 3, клінічний кандидат: LLE ≥ 5"
          style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: hit.lipophilic_efficiency >= 5 ? 'var(--mint)' : hit.lipophilic_efficiency >= 3 ? 'var(--amber)' : 'var(--text-dim)' }}
        >
          LLE {hit.lipophilic_efficiency.toFixed(2)}
        </span>
        <span
          title="Percent Human Oral Absorption = 109 − 0.345×TPSA (Zhao et al. 2001, J.Pharm.Sci. 90:749). >80% висока, <25% погана"
          style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: hit.percent_human_oral_absorption >= 80 ? 'var(--mint)' : hit.percent_human_oral_absorption >= 25 ? 'var(--amber)' : 'var(--red)' }}
        >
          %HOA {hit.percent_human_oral_absorption.toFixed(0)}
        </span>
        {hit.fsp3_estimate != null && (
          <span
            title="Fsp3 (частка sp3-вуглеців) — 'Escape from Flatland' (Lovering et al. 2009). Корелює з розчинністю й клінічним успіхом. Евристична оцінка з SMILES, не точний аналіз гібридизації"
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}
          >
            Fsp3 {hit.fsp3_estimate.toFixed(2)}
          </span>
        )}
        {hit.sa_score != null && (
          <span
            title="Synthetic Accessibility (Ertl & Schuffenhauer 2009): 1=легко синтезувати, 10=дуже важко"
            style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: hit.sa_score <= 4 ? 'var(--mint)' : hit.sa_score <= 6 ? 'var(--amber)' : 'var(--red)' }}
          >
            SA {hit.sa_score}
          </span>
        )}
        {hit.lipinski_compliant
          ? <CheckCircle2 size={13} style={{ color: 'var(--mint)' }} />
          : <X size={13} style={{ color: 'var(--red)' }} />}
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: RISK_COLOR[hit.herg_risk] }}>hERG:{hit.herg_risk}</span>
        {hit.pains_alert.type !== 'NONE' && (
          <span title={hit.pains_alert.details.join(', ')} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <AlertTriangle size={11} /> PAINS
          </span>
        )}
        {hit.is_pareto_optimal && (
          <span title="Парето-оптимальний хіт" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <Award size={11} /> ПАРЕТО
          </span>
        )}
        {hit.is_anomalous && (
          <span
            title={hit.anomaly_contributing_features?.length
              ? `Статистичний викид у цій партії — причина:\n${hit.anomaly_contributing_features.join('\n')}`
              : 'Статистичний викид у цій партії'}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', cursor: 'help' }}
          >
            <Sparkles size={11} /> АНОМАЛІЯ
          </span>
        )}
        <span
          title="Клас розміру за молекулярною масою (Congreve 2003 / Oprea 2001 / Lipinski 1997)"
          style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', cursor: 'help' }}
        >
          {hit.drug_size_class.replace('_', ' ')}
        </span>
        {budgetSelected && (
          <span title="Обрано в бюджетний набір" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <Coins size={11} /> БЮДЖЕТ
          </span>
        )}
        <button
          onClick={toggleTox}
          style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.25rem 0.5rem', cursor: 'pointer' }}
        >
          <FlaskConical size={11} /> AQUA {toxExpanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        </button>
        <button
          onClick={toggleAdmet}
          style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.25rem 0.5rem', cursor: 'pointer' }}
        >
          <Beaker size={11} /> БЕЗПЕКА {expanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        </button>
      </div>
      {toxExpanded && (
        toxLoading ? (
          <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
            <Loader2 size={12} /> ЗАВАНТАЖЕННЯ ПРОГНОЗУ AQUA…
          </div>
        ) : toxError ? (
          <div style={{ padding: '0.5rem 0' }}><ErrBox msg={toxError} /></div>
        ) : tox ? (
          <Tox21Panel tox={tox} />
        ) : null
      )}
      {expanded && (
        admetLoading ? (
          <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
            <Loader2 size={12} /> ЗАВАНТАЖЕННЯ ADMET…
          </div>
        ) : admetError ? (
          <div style={{ padding: '0.5rem 0' }}><ErrBox msg={admetError} /></div>
        ) : admet ? (
          <AdmetPanel admet={admet} />
        ) : null
      )}
    </div>
  );
}

// ─── Tab 1: Screening (SMILES/name-based, single target) ─────────────────────

function ScreeningTab() {
  // K-222 (02.09.2026): deep-link from /help "СПРОБУВАТИ З ЦИМ ПРИКЛАДОМ" --
  // ?target=&compounds=&threshold= pre-fill this tab instead of always
  // landing on a demo default.
  // Live-audit finding (06.09.2026): the demo default used to be 'ACE2',
  // which is NOT in core/target_reference_screening.py's 133 curated
  // targets -- every fresh visitor to this page's primary tool immediately
  // hit the "did not match any curated target" warning banner with zero
  // real target-specific signal. IDH1 is curated AND one of only 3 targets
  // cross-validated on LIT-PCBA (see mcp_server/AGENT_GUIDE.md) with a real,
  // if modest, positive signal (AUC=0.606) -- a fresh visitor's first result
  // now demonstrates the honest validation-tier system instead of its
  // absence.
  const searchParams = useSearchParams();
  const [target, setTarget] = useState(searchParams.get('target') ?? 'IDH1');
  const [compoundsText, setCompoundsText] = useState(
    searchParams.get('compounds') ?? DEFAULT_COMPOUNDS
  );
  // Kept as a raw string (not number) -- a controlled number input whose value is
  // force-parsed through Number() on every keystroke snaps back to "0" the instant
  // the user types a lone "-" (Chrome reports e.target.value="" for that invalid
  // intermediate state), permanently losing the minus sign mid-type. Parse only at
  // submit time in runScreen() instead. Found 2026-08-04 via live browser testing:
  // triple-click-select + type "-3" silently produced threshold=+3, not -3.
  const [threshold, setThreshold] = useState(searchParams.get('threshold') ?? '-3');
  const [paretoSelect, setParetoSelect] = useState(false);
  const [detectAnomalies, setDetectAnomalies] = useState(false);
  const [beyondRo5Mode, setBeyondRo5Mode] = useState(false);
  const [screenCertify, setScreenCertify] = useState(false);
  // K-238 audit finding: two alternative, formally-validated scoring
  // models exist on the backend (core/pharma_formula_invariant_sentinel.py,
  // probes P6-P13) but had no UI path at all -- reachable only via direct
  // API/SDK calls.
  const [rankByComposite, setRankByComposite] = useState(false);
  const [bindingModel, setBindingModel] = useState<'legacy' | 'hamiltonian_v1'>('legacy');
  const [bindingPh, setBindingPh] = useState('7.4');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScreenResult | null>(null);

  // Partner, 23.09.2026: this tab's hit list is cards (HitRow), not a
  // <table>, so it never matched the grep that found the other 9
  // SortableTh tables (K-398) -- reported directly, fixed here with a
  // dropdown instead of clickable column headers since there are no
  // columns to click. Same shared useTableSort hook underneath.
  const hitSortOptions: { key: string; label: string }[] = [
    { key: 'binding', label: "зв'язування (ккал/моль)" },
    { key: 'candidate', label: 'H_candidate' },
    { key: 'ic50', label: 'IC50 (нМ)' },
    { key: 'pic50', label: 'pIC50' },
    { key: 'qed', label: 'QED' },
    { key: 'sa', label: 'SA score' },
    { key: 'herg', label: 'hERG ризик' },
    { key: 'similarity', label: 'схожість до мішені' },
  ];
  const hitAccessors: Record<string, SortAccessor<ScreenHit>> = {
    binding: h => h.binding_energy_kcal_mol,
    candidate: h => h.candidate_score,
    ic50: h => h.ic50_nm,
    pic50: h => h.pic50,
    qed: h => h.qed_score,
    sa: h => h.sa_score,
    herg: h => RISK_RANK[h.herg_risk] ?? -1,
    similarity: h => h.target_similarity,
  };
  const hitSort = useTableSort<ScreenHit>(result?.hits ?? [], hitAccessors);
  const [notFound, setNotFound] = useState<string[]>([]);

  const [exportFormat, setExportFormat] = useState<'csv' | 'tsv'>('csv');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const [kSelect, setKSelect] = useState(3);
  const [diversityWeight, setDiversityWeight] = useState(1.0);
  const [budgetRunning, setBudgetRunning] = useState(false);
  const [budgetResult, setBudgetResult] = useState<BudgetSelectResult | null>(null);
  const [budgetError, setBudgetError] = useState<string | null>(null);

  async function runScreen() {
    const names = compoundsText.split('\n').map(s => s.trim()).filter(Boolean);
    if (names.length === 0) { setError('Введіть хоча б одну сполуку'); return; }

    const parsedThreshold = Number(threshold);
    if (threshold.trim() === '' || !Number.isFinite(parsedThreshold)) {
      setError('Поріг зв\'язування має бути дійсним числом');
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);
    setNotFound([]);
    setBudgetResult(null);
    setBudgetError(null);
    try {
      const { resolved, notFound: nf } = await resolveSmiles(names);
      setNotFound(nf);

      if (resolved.length === 0) {
        setError('Жодну зі сполук не вдалося знайти в PubChem');
        return;
      }

      const screenResp = await apiClient.post('/pharma/screen-smiles', {
        compounds: resolved.map(r => r.smiles),
        target_protein: target.trim() || 'unknown',
        binding_threshold_kcal: parsedThreshold,
        apply_lipinski_filter: true,
        detect_anomalies: detectAnomalies,
        pareto_select: paretoSelect,
        certify: screenCertify,
        beyond_ro5_mode: beyondRo5Mode,
        rank_by: rankByComposite ? 'composite' : 'affinity',
        binding_model: bindingModel,
        ph: Number(bindingPh),
      });
      setResult(screenResp.data);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Скринінг не вдався'));
    } finally {
      setLoading(false);
    }
  }

  async function runExport() {
    if (!result || result.hits.length === 0) return;
    setExporting(true);
    setExportError(null);
    try {
      const r = await apiClient.post('/pharma/export',
        { hits: result.hits, format: exportFormat, filename: 'aqoe_screening_hits' },
        { responseType: 'blob' },
      );
      const blob = new Blob([r.data], { type: exportFormat === 'csv' ? 'text/csv' : 'text/tab-separated-values' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aqoe_screening_hits.${exportFormat}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setExportError(apiErrMsg(err, 'Не вдалося експортувати'));
    } finally {
      setExporting(false);
    }
  }

  async function runBudgetSelect() {
    if (!result || result.hits.length === 0) return;
    setBudgetRunning(true);
    setBudgetError(null);
    setBudgetResult(null);
    try {
      const r = await apiClient.post('/pharma/screen/select-budget', {
        hits: result.hits, k_select: kSelect, diversity_weight: diversityWeight,
      });
      setBudgetResult(r.data);
    } catch (err: unknown) {
      setBudgetError(apiErrMsg(err, 'Не вдалося обрати бюджетний набір'));
    } finally {
      setBudgetRunning(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>БІЛОК-МІШЕНЬ</div>
            <input value={target} onChange={e => setTarget(e.target.value)} placeholder="ACE2, EGFR, KRAS_G12C…" style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОРІГ ЗВ&apos;ЯЗУВАННЯ (ККАЛ/МОЛЬ)</div>
            <input type="number" step="0.5" value={threshold} onChange={e => setThreshold(e.target.value)} style={inputStyle} />
          </div>
        </div>
        <div style={{ marginBottom: '0.75rem' }}>
          <div className="section-label" style={{ marginBottom: '0.4rem' }}>СПОЛУКИ (НАЗВИ, ПО ОДНІЙ НА РЯДОК)</div>
          <textarea
            value={compoundsText}
            onChange={e => setCompoundsText(e.target.value)}
            rows={5}
            style={{ ...inputStyle, resize: 'vertical', fontFamily: 'var(--font-mono)' }}
          />
        </div>
        <div style={{ display: 'flex', gap: '1.25rem', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={paretoSelect} onChange={e => setParetoSelect(e.target.checked)} />
            ПАРЕТО-ВІДБІР (звязування · QED · токсичність)
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={detectAnomalies} onChange={e => setDetectAnomalies(e.target.checked)} />
            ВИЯВЛЕННЯ АНОМАЛІЙ (потрібно ≥10 хітів)
          </label>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}
            title="Видати EU AI Act сертифікат (holomisha Ψ незмінний хеш) — доводить детермінованість найкращого результату, а не лише прогнозує"
          >
            <input type="checkbox" checked={screenCertify} onChange={e => setScreenCertify(e.target.checked)} />
            EU AI ACT СЕРТИФІКАТ
          </label>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}
            title="Doak, Over, Giordanetto & Kihlberg, J.Med.Chem. 2016: MW≤1000, logP -2..10, HBD≤6, HBA≤15 замість класичного Ro5 (MW≤500) — для PROTAC/макроциклів/molecular glue, які навмисно порушують Rule-of-5"
          >
            <input type="checkbox" checked={beyondRo5Mode} onChange={e => setBeyondRo5Mode(e.target.checked)} />
            BEYOND-RO5 РЕЖИМ (PROTAC/макроцикли)
          </label>
          <label
            style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}
            title="H_candidate: бал ранжування хітів — комбінація ефективності (pIC50), QED, селективності й hERG/CYP3A4-ризику замість самого лише binding energy. candidate_score рахується завжди; тут лише змінюється порядок сортування."
          >
            <input type="checkbox" checked={rankByComposite} onChange={e => setRankByComposite(e.target.checked)} />
            COMPOSITE-РАНЖУВАННЯ (H_candidate)
          </label>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)' }}>
            ФОРМУЛА ЗВ&apos;ЯЗУВАННЯ
            <select
              value={bindingModel}
              onChange={e => setBindingModel(e.target.value as 'legacy' | 'hamiltonian_v1')}
              style={{ ...inputStyle, width: 'auto', padding: '0.3rem 0.5rem' }}
              title="hamiltonian_v1 (H_bind): адитивний штраф ентропії обертових зв'язків (Andrews et al. 1984) + pH-залежна корекція іонізації замість мультиплікативного legacy-штрафу. Кожен хіт отримує розбивку hamiltonian_breakdown."
            >
              <option value="legacy">LEGACY (за замовчуванням)</option>
              <option value="hamiltonian_v1">HAMILTONIAN_V1 (H_bind)</option>
            </select>
          </label>
          {bindingModel === 'hamiltonian_v1' && (
            <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)' }}>
              pH СЕРЕДОВИЩА
              <input
                type="number" step="0.1" min={0} max={14}
                value={bindingPh} onChange={e => setBindingPh(e.target.value)}
                style={{ ...inputStyle, width: '70px' }}
              />
            </label>
          )}
        </div>
        <button onClick={runScreen} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <Target size={14} />} ЗАПУСТИТИ СКРИНІНГ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {notFound.length > 0 && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
          Не знайдено в PubChem: {notFound.join(', ')}
        </div>
      )}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            {[
              { label: 'ПРОСКРИНОВАНО', value: String(result.compounds_screened) },
              { label: 'ХІТІВ ЗНАЙДЕНО', value: `${result.hits.length} (${result.hit_rate_pct}%)` },
              { label: 'КРАЩЕ ЗВ\'ЯЗУВАННЯ', value: `${result.best_binding_energy.toFixed(2)} ккал/моль` },
              { label: 'СИЛЬНОДІЮЧИХ (pIC50≥7)', value: String(result.potent_hits_count) },
            ].map(s => (
              <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.85rem' }}>
                <div className="section-label" style={{ fontSize: '0.52rem', marginBottom: '0.25rem' }}>{s.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
              </div>
            ))}
          </div>

          {result.target_match ? (
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'var(--mint-dim)', border: '1px solid var(--mint)', padding: '0.6rem 0.85rem' }}>
              <ShieldCheck size={14} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} />
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                <strong style={{ color: 'var(--mint)' }}>
                  Target-aware: {result.target_match.target_name} ({result.target_match.chembl_target_id})
                </strong>{' '}— binding_energy зважений на структурну (Tanimoto) подібність до {result.target_match.n_reference_compounds} реальних потужних активних сполук ChEMBL цієї мішені, не лише на MW/logP.
              </div>
            </div>
          ) : null}

          {result.target_match?.validation && (
            <div
              title={result.target_match.validation.note}
              style={{
                display: 'flex', alignItems: 'flex-start', gap: '0.5rem', marginTop: '0.4rem',
                background: 'var(--bg-void)',
                border: `1px solid ${result.target_match.validation.benchmarks_tested.includes('LIT-PCBA') ? 'var(--mint)' : 'var(--amber)'}`,
                padding: '0.55rem 0.85rem', cursor: 'help',
              }}
            >
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: result.target_match.validation.benchmarks_tested.includes('LIT-PCBA') ? 'var(--mint)' : 'var(--amber)', lineHeight: 1.5 }}>
                {result.target_match.validation.benchmarks_tested.includes('LIT-PCBA')
                  ? `✓ Зовнішньо перевірено на DUD-E + LIT-PCBA (наведіть курсор для деталей)`
                  : result.target_match.validation.externally_validated
                    ? `⚠ Перевірено лише на DUD-E — не перехресно перевірено на менш упередженому бенчмарку. DUD-E може завищувати реальну якість (наведіть курсор для деталей)`
                    : `○ Ця мішень НЕ перевірена зовнішньо — сирий сигнал подібності, якість ранжування не підтверджена (наведіть курсор для деталей)`}
              </span>
            </div>
          )}

          {result.methodology_notes?.length > 0 ? (
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'var(--amber-dim)', border: '1px solid var(--amber)', padding: '0.6rem 0.85rem' }}>
              <AlertTriangle size={14} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.1rem' }} />
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                {result.methodology_notes[0]}
              </div>
            </div>
          ) : null}

          {screenCertify && (
            result.eu_ai_act_cert ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap', background: 'var(--bg-void)', border: '1px solid var(--mint)', padding: '0.6rem 0.85rem' }}>
                <Award size={16} style={{ color: 'var(--mint)', flexShrink: 0 }} />
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)' }}>
                  Сертифікат <b>{result.eu_ai_act_cert.certificate_id}</b> — доведена детермінованість найкращого хіта, не лише прогноз
                </div>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.eu_ai_act_cert.immutable_hash.slice(0, 24)}…</span>
                <div style={{ marginLeft: 'auto' }}>
                  <PublicationPackButtons certificateHash={result.eu_ai_act_cert.immutable_hash} computationType="virtual_screening" />
                </div>
              </div>
            ) : (
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                Сертифікат не видано (assessment не пройшов перевірку відповідності).
              </div>
            )
          )}

          <ReceiptBadge receipt={result.reproducibility_receipt} />

          {result.precision_proof && (
            <div
              title={`Незалежний Decimal-доказ детермінованості найкращого зв'язування: ${result.precision_proof.decimal_value} (${result.precision_proof.precision})`}
              style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', cursor: 'help' }}
            >
              Доказ точності: {result.precision_proof.proof_hash.slice(0, 24)}…
            </div>
          )}

          {result.entanglement_analysis && (
            <div
              title={result.entanglement_analysis.source}
              style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', cursor: 'help' }}
            >
              <span>ENI (Entanglement Necessity Index): {result.entanglement_analysis.eni.toFixed(3)}</span>
              <span style={{ color: result.entanglement_analysis.feynman_boundary_crossed ? 'var(--amber)' : 'var(--mint)' }}>
                {result.entanglement_analysis.feynman_boundary_crossed ? 'Feynman-межу перетнуто' : 'квантове залізо не потрібне'}
              </span>
            </div>
          )}

          {result.hits.length > 0 && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
                <div>
                  <div className="section-label" style={{ marginBottom: '0.4rem' }}>ЕКСПОРТ</div>
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                    <select value={exportFormat} onChange={e => setExportFormat(e.target.value as 'csv' | 'tsv')} style={{ ...inputStyle, width: 'auto', padding: '0.4rem 0.5rem' }}>
                      <option value="csv">CSV</option>
                      <option value="tsv">TSV</option>
                    </select>
                    <button
                      onClick={runExport}
                      disabled={exporting}
                      style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.4rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer', opacity: exporting ? 0.5 : 1 }}
                    >
                      {exporting ? <Loader2 size={12} /> : <Download size={12} />} ЗАВАНТАЖИТИ {result.hits.length} ХІТІВ
                    </button>
                  </div>
                  {exportError && <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{exportError}</div>}
                </div>

                <div>
                  <div className="section-label" style={{ marginBottom: '0.4rem' }}>БЮДЖЕТНИЙ ВІДБІР (K-ІЗ-N)</div>
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', flexWrap: 'wrap' }}>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>K:</label>
                    <input type="number" min={1} max={result.hits.length} value={kSelect} onChange={e => setKSelect(Number(e.target.value))} style={{ ...inputStyle, width: '55px', padding: '0.4rem 0.5rem' }} />
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>Різноманітність:</label>
                    <input type="number" min={0} max={100} step={0.5} value={diversityWeight} onChange={e => setDiversityWeight(Number(e.target.value))} style={{ ...inputStyle, width: '55px', padding: '0.4rem 0.5rem' }} />
                    <button
                      onClick={runBudgetSelect}
                      disabled={budgetRunning || kSelect > result.hits.length}
                      style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.4rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer', opacity: (budgetRunning || kSelect > result.hits.length) ? 0.5 : 1 }}
                    >
                      {budgetRunning ? <Loader2 size={12} /> : <Coins size={12} />} ОБРАТИ
                    </button>
                  </div>
                  {budgetError && <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{budgetError}</div>}
                  {budgetResult && (
                    <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: budgetResult.is_feasible ? 'var(--mint)' : 'var(--amber)' }}>
                      Обрано {budgetResult.selected_ids.length} з {budgetResult.compounds_considered} · енергія {budgetResult.energy.toFixed(3)} ·
                      середня схожість {budgetResult.mean_pairwise_similarity.toFixed(3)} · {budgetResult.elapsed_ms.toFixed(1)} мс
                      {!budgetResult.is_feasible && ' · НЕ ДОПУСТИМО'}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          <div style={panelStyle}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap', marginBottom: '0.6rem' }}>
              <div className="section-label">
                {hitSort.sortKey ? 'ХІТИ' : "ХІТИ (за силою зв'язування)"}
              </div>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginBottom: '0.6rem', padding: '0.4rem 0.3rem', background: 'var(--bg-void)', border: '1px solid var(--border-dim)' }}>
              {hitSortOptions.map(o => {
                const active = hitSort.sortKey === o.key;
                return (
                  <button
                    key={o.key}
                    onClick={() => hitSort.toggleSort(o.key)}
                    title="Клік для сортування, ще раз — змінити напрямок"
                    style={{
                      fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: active ? 700 : 600,
                      padding: '0.25rem 0.5rem', cursor: 'pointer', whiteSpace: 'nowrap',
                      background: active ? 'var(--cyan-dim)' : 'transparent',
                      color: active ? 'var(--cyan)' : 'var(--text-dim)',
                      border: `1px solid ${active ? 'var(--cyan)' : 'var(--border)'}`,
                    }}
                  >
                    {o.label}
                    <span style={{ marginLeft: '0.3rem', opacity: active ? 1 : 0.35 }}>
                      {active ? (hitSort.sortDir === 'asc' ? '▲' : '▼') : '▲▼'}
                    </span>
                  </button>
                );
              })}
            </div>
            {result.hits.length === 0 ? (
              <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                Жодна сполука не перетнула поріг зв&apos;язування — спробуйте менш суворий поріг
              </div>
            ) : (
              <div>
                {hitSort.sorted.map(hit => (
                  <HitRow key={hit.id} hit={hit} budgetSelected={budgetResult?.selected_ids.includes(hit.id) ?? false} />
                ))}
              </div>
            )}
          </div>

          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
            Обчислено за {result.computation_time_ms.toFixed(1)} мс · {result.quantum_engine}
          </div>
          <NextStepsPanel
            helpAnchor="screen-run"
            items={[
              { text: 'Дослідити один із хітів детальніше — структуру, ADMET, порівняння з іншою сполукою', href: '/ask' },
            ]}
          />
        </>
      )}
    </div>
  );
}

// ─── Tab 2: Selectivity (multi-target comparison) ─────────────────────────────

function SelectivityTab() {
  const [compoundsText, setCompoundsText] = useState(DEFAULT_COMPOUNDS);
  // Live-audit finding (06.09.2026): 'ACE2' and 'KRAS_G12C' are not in the
  // 133 curated targets -- 2 of 3 demo rows always showed the non-curated
  // warning. All three below are curated (core/target_reference_screening.py).
  const [targetsText, setTargetsText] = useState('IDH1\nEGFR\nESR1');
  const [threshold, setThreshold] = useState('-3');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState<string[]>([]);
  const [result, setResult] = useState<SelectivityResponse | null>(null);

  async function run() {
    const names = compoundsText.split('\n').map(s => s.trim()).filter(Boolean);
    const targets = Array.from(new Set(targetsText.split('\n').map(s => s.trim()).filter(Boolean)));
    if (names.length === 0) { setError('Введіть хоча б одну сполуку'); return; }
    if (targets.length < 2) { setError('Потрібно щонайменше 2 різні білки-мішені для порівняння селективності'); return; }
    const parsedThreshold = Number(threshold);
    if (threshold.trim() === '' || !Number.isFinite(parsedThreshold)) {
      setError('Поріг зв\'язування має бути дійсним числом'); return;
    }

    setLoading(true); setError(null); setResult(null); setNotFound([]);
    try {
      const { resolved, notFound: nf } = await resolveSmiles(names);
      setNotFound(nf);
      if (resolved.length === 0) { setError('Жодну зі сполук не вдалося знайти в PubChem'); return; }

      const r = await apiClient.post('/pharma/screen/selectivity-smiles', {
        compounds: resolved.map(x => x.smiles),
        targets,
        binding_threshold_kcal: parsedThreshold,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося виконати порівняння селективності'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Скринінг того самого набору сполук проти кількох білків-мішеней одночасно — показує, для якої мішені кожна сполука найбільш селективна, та наскільки (indeks селективності = 10^(ΔΔG / RT·ln10)).
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>СПОЛУКИ (НАЗВИ, ПО ОДНІЙ НА РЯДОК)</div>
            <textarea value={compoundsText} onChange={e => setCompoundsText(e.target.value)} rows={5} style={{ ...inputStyle, resize: 'vertical' }} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>БІЛКИ-МІШЕНІ (≥2, ПО ОДНІЙ НА РЯДОК)</div>
            <textarea value={targetsText} onChange={e => setTargetsText(e.target.value)} rows={5} style={{ ...inputStyle, resize: 'vertical' }} />
          </div>
        </div>
        <div style={{ marginBottom: '0.9rem', maxWidth: '260px' }}>
          <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОРІГ ЗВ&apos;ЯЗУВАННЯ (ККАЛ/МОЛЬ)</div>
          <input type="number" step="0.5" value={threshold} onChange={e => setThreshold(e.target.value)} style={inputStyle} />
        </div>
        <button onClick={run} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <Crosshair size={14} />} ПОРІВНЯТИ СЕЛЕКТИВНІСТЬ
        </button>
      </div>

      {error && <ErrBox msg={error} />}
      {notFound.length > 0 && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
          Не знайдено в PubChem: {notFound.join(', ')}
        </div>
      )}

      {result && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>
            РЕЗУЛЬТАТИ ({result.compounds_screened} сполук × {result.targets.length} мішені)
          </div>
          <div style={{ marginBottom: '0.75rem', padding: '0.5rem 0.75rem', background: 'var(--amber-dim, rgba(245,158,11,0.08))', border: '1px solid var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            ⚠ Ця вкладка навмисно використовує інший, легший метод, ніж
            СКРИНІНГ — детерміновану математичну проксі-модель мішені
            (з хеша назви), НЕ реальну Tanimoto-схожість проти курованих
            ChEMBL-сполук. Придатно для швидкого відносного порівняння
            мішеней; для зовнішньо-перевіреної оцінки однієї мішені —
            використовуйте СКРИНІНГ. Детальніше — <HelpLink anchor="screen-selectivity" label="довідка" />.
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  <th style={{ textAlign: 'left', padding: '0.4rem', color: 'var(--text-dim)' }}>СПОЛУКА</th>
                  {result.targets.map(t => (
                    <th key={t} style={{ textAlign: 'right', padding: '0.4rem', color: 'var(--text-dim)' }} title="Друга лінія — LLE (Lipophilic Ligand Efficiency) = pIC50 − logP (Leeson & Springthorpe, Nat. Rev. Drug Discov. 2007, 6, 881). Лід: LLE≥3, клінічний кандидат: LLE≥5.">{t} (ккал/моль)</th>
                  ))}
                  <th style={{ textAlign: 'left', padding: '0.4rem', color: 'var(--text-dim)' }}>НАЙБІЛЬШ СЕЛЕКТИВНА ДО</th>
                  <th style={{ textAlign: 'right', padding: '0.4rem', color: 'var(--text-dim)' }}>ІНДЕКС</th>
                </tr>
              </thead>
              <tbody>
                {result.results.map(row => (
                  <tr key={row.id} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                    <td style={{ padding: '0.4rem', color: 'var(--text-primary)', fontWeight: 600 }} title={row.smiles}>{row.id}</td>
                    {result.targets.map(t => {
                      const pt = row.per_target[t];
                      return (
                        <td key={t} style={{ padding: '0.4rem', textAlign: 'right', color: pt?.is_hit ? 'var(--mint)' : 'var(--text-dim)' }}>
                          {pt ? (
                            <>
                              {pt.binding_energy_kcal_mol.toFixed(2)}
                              <div style={{ fontSize: '0.52rem', color: 'var(--text-dim)', fontWeight: 400 }} title="LLE (Lipophilic Ligand Efficiency) = pIC50 − logP, Leeson & Springthorpe 2007">
                                LLE {pt.lipophilic_efficiency.toFixed(2)}
                              </div>
                            </>
                          ) : '—'}
                        </td>
                      );
                    })}
                    <td style={{ padding: '0.4rem', color: 'var(--cyan)', fontWeight: 700 }}>{row.most_selective_for}</td>
                    <td style={{ padding: '0.4rem', textAlign: 'right' }}>
                      <span style={{ color: SELECTIVITY_COLOR[row.selectivity_class], fontWeight: 700 }}>{row.selectivity_index}×</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
            Обчислено за {result.computation_time_ms.toFixed(1)} мс · {result.quantum_engine} · &gt;100× високоселективна · 10–100× селективна · &lt;10× неселективна
          </div>
          <NextStepsPanel
            helpAnchor="screen-selectivity"
            items={[
              { text: 'Перевірити найкращу мішень окремо, з повним ADMET та зовнішньою валідацією', href: '/screen' },
            ]}
          />
        </div>
      )}
    </div>
  );
}

// ─── Tab 3: Physicochemistry / ADME properties ────────────────────────────────

// ─── Tab: Cascade multi-stage screening ───────────────────────────────────────

const CASCADE_STAGE_LABEL: Record<string, string> = {
  sector_prune: 'ГЕОМЕТРИЧНИЙ ФІЛЬТР', lipinski: 'LIPINSKI', admet: 'ADMET', vqe: 'VQE',
};

function CascadeTab() {
  const [target, setTarget] = useState('');
  const [nCompounds, setNCompounds] = useState('10000');
  const [topKFinal, setTopKFinal] = useState('20');
  const [certify, setCertify] = useState(false);
  const [complianceArtifacts, setComplianceArtifacts] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CascadeResponse | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const cascadeCandidateAccessors: Record<string, SortAccessor<CascadeCandidate>> = {
    '#': c => c.rank,
    ID: c => c.compound_id,
    'БАЛ КАСКАДУ': c => c.cascade_score,
    MW: c => c.mw,
    LOGP: c => c.logp,
    HBD: c => c.hbd,
    HBA: c => c.hba,
    PIC50: c => c.pic50,
    POTENCY: c => POTENCY_RANK[c.potency_class] ?? -1,
    QED: c => c.qed_score,
    HERG: c => RISK_RANK[c.herg_risk] ?? -1,
  };
  const cascadeSort = useTableSort<CascadeCandidate>(result?.top_candidates ?? [], cascadeCandidateAccessors);

  // GET /pharma/cascade/{cascade_id} -- every cascade_screen run was
  // already stored server-side (FIFO, up to _CASCADE_RESULTS_MAX) for
  // exactly this: reloading a past result by its ID. Existed, tested,
  // zero UI -- the cascade_id shown after a run was effectively a
  // dead-end string nobody could do anything with.
  const [loadId, setLoadId] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadLoading, setLoadLoading] = useState(false);

  async function loadById() {
    const id = loadId.trim();
    if (!id) return;
    setLoadLoading(true); setLoadError(null);
    try {
      const r = await apiClient.get<{ cascade_id: string; stored_at: string; result: CascadeResponse }>(`/pharma/cascade/${id}`);
      setResult(r.data.result);
      setError(null);
    } catch (err: unknown) {
      setLoadError(apiErrMsg(err, `Каскад "${id}" не знайдено`));
    } finally {
      setLoadLoading(false);
    }
  }

  async function run() {
    const n = Number(nCompounds);
    if (!Number.isFinite(n) || n < 100 || n > 1_000_000) {
      setError('Розмір бібліотеки має бути від 100 до 1 000 000'); return;
    }
    const topK = Number(topKFinal);
    if (!Number.isFinite(topK) || topK < 1 || topK > 500) {
      setError('Кількість фінальних кандидатів — від 1 до 500'); return;
    }

    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/pharma/cascade-screen', {
        n_compounds: n,
        target: target.trim() || 'Без мішені',
        top_k_final: topK,
        certify,
        include_evidence_package: complianceArtifacts,
        include_ai_components: complianceArtifacts,
        include_gap_analysis: complianceArtifacts,
        include_declaration_template: complianceArtifacts,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося виконати каскадний скринінг'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Багатоетапний каскад: Геометричний фільтр (100%→~20%, Paper #21) → Lipinski (~20%→~10%) → ADMET (~10%→~2%) → VQE (~2%→~0.6%). Кожен наступний, дорожчий етап рахується лише для тих, хто пройшов попередній — швидкість без втрати якості відбору.
        </p>
        <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
          <input
            value={loadId}
            onChange={e => setLoadId(e.target.value)}
            placeholder="CAS_XXXXXXXX — завантажити попередній результат за ID"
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
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>МІШЕНЬ (НАЗВА, ДОВІЛЬНА)</div>
            <input value={target} onChange={e => setTarget(e.target.value)} placeholder="напр. EGFR" style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>РОЗМІР БІБЛІОТЕКИ</div>
            <input type="number" min={100} max={1_000_000} value={nCompounds} onChange={e => setNCompounds(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ФІНАЛЬНИХ КАНДИДАТІВ</div>
            <input type="number" min={1} max={500} value={topKFinal} onChange={e => setTopKFinal(e.target.value)} style={inputStyle} />
          </div>
        </div>
        <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
          <input type="checkbox" checked={certify} onChange={e => setCertify(e.target.checked)} />
          Додати сертифікат EU AI Act Article 9
        </label>
        <label
          title={certify
            ? "Артефакти доказовості відповідності (НЕ офіційний сертифікат): AI-компоненти з реальними метриками, покриття Annex IV, шаблон Декларації Annex V"
            : "Потребує увімкненого сертифіката EU AI Act Article 9"}
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.9rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: certify ? 'var(--text-secondary)' : 'var(--text-dim)', cursor: certify ? 'pointer' : 'not-allowed' }}
        >
          <input type="checkbox" checked={complianceArtifacts} disabled={!certify} onChange={e => setComplianceArtifacts(e.target.checked)} />
          Пакет доказовості (Annex IV/V)
        </label>
        <button onClick={run} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <FlaskConical size={14} />} ЗАПУСТИТИ КАСКАД
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)', lineHeight: 1.5 }}>
              {result.data_source_note}
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            {[
              { label: 'ID КАСКАДУ', value: result.cascade_id },
              { label: 'ЗРАЗОК (√N)', value: result.precognition_sample.toLocaleString() },
              { label: 'ФІНАЛЬНИХ КАНДИДАТІВ', value: result.cascade_efficiency.final_candidates },
              { label: 'КОЕФІЦІЄНТ СКОРОЧЕННЯ', value: result.cascade_efficiency.reduction_factor },
              { label: 'ЕКОНОМІЯ PRECOGNITION', value: `${result.cascade_efficiency.precognition_savings_pct}%` },
              { label: 'ЧАС', value: `${result.processing_ms.toFixed(1)} мс` },
            ].map(f => (
              <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
              </div>
            ))}
          </div>

          <PrecognitionDisclosure disclosure={result.cascade_efficiency.precognition_disclosure} />

          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>ЕТАПИ КАСКАДУ</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {result.stage_results.map(sr => (
                <div key={sr.stage_index} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap', borderBottom: '1px solid var(--border)', paddingBottom: '0.5rem' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--cyan)', minWidth: '90px' }}>
                    {sr.stage_index}. {CASCADE_STAGE_LABEL[sr.stage_type] ?? sr.stage_type}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                    {sr.input_count.toLocaleString()} → {sr.passed_count.toLocaleString()} ({sr.actual_retention_pct}%)
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                    сер. бал {sr.mean_score_of_input} · макс {sr.top_score} · {sr.processing_ms} мс
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>ФІНАЛЬНІ КАНДИДАТИ (ТОП {result.top_candidates.length})</div>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['#', 'ID', 'БАЛ КАСКАДУ', 'MW', 'LOGP', 'HBD', 'HBA', 'PIC50', 'POTENCY', 'QED', 'HERG'].map(h => (
                      <SortableTh
                        key={h} label={h} sortKey={h}
                        activeKey={cascadeSort.sortKey} dir={cascadeSort.sortDir} onSort={cascadeSort.toggleSort}
                        style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                      />
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {cascadeSort.sorted.map(c => (
                    <tr key={c.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{c.rank}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>
                        {c.compound_id}
                        {c.pains_alert?.type !== 'NONE' && (
                          <span title={`PAINS-застереження: ${c.pains_alert.details.join(', ')} (наближення за властивостями — перевірте SMARTS/RDKit)`} style={{ marginLeft: '0.3rem', color: 'var(--amber)' }}>⚠</span>
                        )}
                      </td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{c.cascade_score}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.mw ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.logp ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.hbd ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.hba ?? '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }} title={`IC50 = ${c.ic50_nm.toFixed(1)} nM`}>{c.pic50.toFixed(2)}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)', fontSize: '0.56rem' }}>{c.potency_class.replace('_', ' ')}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.qed_score.toFixed(2)}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: c.herg_risk === 'HIGH' ? 'var(--red)' : c.herg_risk === 'MEDIUM' ? 'var(--amber)' : 'var(--mint)' }}>{c.herg_risk}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {result.eu_ai_act_cert && (
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.3rem', flexWrap: 'wrap' }}>
                <Award size={14} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>EU AI ACT — {result.eu_ai_act_cert.certificate_id}</span>
                <div style={{ marginLeft: 'auto' }}>
                  <PublicationPackButtons certificateHash={result.eu_ai_act_cert.immutable_hash} computationType="virtual_screening" />
                </div>
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                Ризик: {result.eu_ai_act_cert.risk_level} · Оцінка: {result.eu_ai_act_cert.overall_score}
              </div>
            </div>
          )}

          <ComplianceEvidencePanel
            evidencePackage={result.evidence_package}
            gapAnalysis={result.annex_iv_gap_analysis}
            declarationTemplate={result.declaration_of_conformity_template}
          />

          <ReceiptBadge receipt={result.reproducibility_receipt} />

          <NextStepsPanel
            helpAnchor="screen-cascade"
            items={[
              { text: 'Перевірити фінальних кандидатів проти цієї ж мішені окремо, з повним ADMET', href: '/screen' },
            ]}
          />
        </div>
      )}
    </div>
  );
}

// ─── Tab: Universal cascade (5 domain templates × 5 modes) ─────────────────

function UniversalCascadeTab() {
  const [template, setTemplate] = useState('pharma');
  const [mode, setMode] = useState('STANDARD');
  const [templates, setTemplates] = useState(UCF_TEMPLATES);
  const [modes, setModes] = useState(UCF_MODES);

  useEffect(() => {
    apiClient.get<LiveTemplatesResponse>('/universal-cascade/templates').then(r => {
      const known = new Set(UCF_TEMPLATES.map(t => t.id));
      const extra = Object.entries(r.data.templates)
        .filter(([id]) => !known.has(id))
        .map(([id, t]) => ({ id, name: t.name, description: t.description }));
      if (extra.length > 0) setTemplates([...UCF_TEMPLATES, ...extra]);

      const knownModes = new Set(UCF_MODES.map(m => m.id));
      const extraModes = r.data.modes
        .filter(id => id !== 'CUSTOM' && !knownModes.has(id))
        .map(id => ({ id, label: id }));
      if (extraModes.length > 0) setModes([...UCF_MODES, ...extraModes]);
    }).catch(() => { /* static fallback lists still work without this */ });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const [target, setTarget] = useState('');
  const [nCompounds, setNCompounds] = useState('10000');
  const [topKFinal, setTopKFinal] = useState('20');
  const [certify, setCertify] = useState(false);
  const [complianceArtifacts, setComplianceArtifacts] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<UniversalCascadeJob | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const ucCandidateAccessors: Record<string, SortAccessor<CascadeCandidate>> = {
    '#': c => c.rank,
    ID: c => c.compound_id,
    'БАЛ КАСКАДУ': c => c.cascade_score,
    MW: c => c.mw,
    LOGP: c => c.logp,
    PIC50: c => c.pic50,
    POTENCY: c => POTENCY_RANK[c.potency_class] ?? -1,
    QED: c => c.qed_score,
    HERG: c => RISK_RANK[c.herg_risk] ?? -1,
  };
  const ucSort = useTableSort<CascadeCandidate>(result?.top_candidates ?? [], ucCandidateAccessors);

  // GET /universal-cascade/{job_id} -- same permalink pattern as
  // CascadeTab's loadById above.
  const [loadId, setLoadId] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadLoading, setLoadLoading] = useState(false);

  async function loadById() {
    const id = loadId.trim();
    if (!id) return;
    setLoadLoading(true); setLoadError(null);
    try {
      const r = await apiClient.get<{ status: string; job_id: string; stored_at: string; result: UniversalCascadeJob }>(`/universal-cascade/${id}`);
      setResult(r.data.result);
      setError(null);
    } catch (err: unknown) {
      setLoadError(apiErrMsg(err, `Джобу "${id}" не знайдено`));
    } finally {
      setLoadLoading(false);
    }
  }

  async function run() {
    const n = Number(nCompounds);
    if (!Number.isFinite(n) || n < 100 || n > 1_000_000) {
      setError('Розмір бібліотеки має бути від 100 до 1 000 000'); return;
    }
    const topK = Number(topKFinal);
    if (!Number.isFinite(topK) || topK < 1 || topK > 500) {
      setError('Кількість фінальних кандидатів — від 1 до 500'); return;
    }

    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post<UniversalCascadeResponse>('/universal-cascade/screen', {
        template,
        mode,
        n_compounds: n,
        target: target.trim() || 'Без мішені',
        top_k_final: topK,
        certify,
        include_evidence_package: complianceArtifacts,
        include_ai_components: complianceArtifacts,
        include_gap_analysis: complianceArtifacts,
        include_declaration_template: complianceArtifacts,
      });
      setResult(r.data.job);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося виконати універсальний каскад'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Той самий каскадний рушій (`_cascade_pipeline`), параметризований під 5 доменних шаблонів і 5 режимів роботи — від одного проходу (STANDARD) до 3 раундів прогресивного звуження (ITERATIVE), негативного контролю на відкинутих сполуках (CALIBRATE) чи повної валідації з підсумковим вердиктом (VALIDATE).
        </p>
        <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
          <input
            value={loadId}
            onChange={e => setLoadId(e.target.value)}
            placeholder="UCF_XXXXXXXX — завантажити попередній результат за ID"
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

        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ШАБЛОН ДОМЕНУ</div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          {templates.map(t => (
            <button
              key={t.id}
              onClick={() => setTemplate(t.id)}
              title={t.description}
              style={{
                padding: '0.4rem 0.75rem', cursor: 'pointer',
                background: template === t.id ? 'var(--cyan)' : 'transparent',
                color: template === t.id ? 'var(--bg-void)' : 'var(--text-secondary)',
                border: `1px solid ${template === t.id ? 'var(--cyan)' : 'var(--border)'}`,
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
              }}
            >
              {t.name}
            </button>
          ))}
        </div>

        <div className="section-label" style={{ marginBottom: '0.4rem' }}>РЕЖИМ</div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
          {modes.map(m => (
            <button
              key={m.id}
              onClick={() => setMode(m.id)}
              style={{
                padding: '0.4rem 0.75rem', cursor: 'pointer',
                background: mode === m.id ? 'var(--mint)' : 'transparent',
                color: mode === m.id ? 'var(--bg-void)' : 'var(--text-secondary)',
                border: `1px solid ${mode === m.id ? 'var(--mint)' : 'var(--border)'}`,
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem',
              }}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>МІШЕНЬ (НАЗВА, ДОВІЛЬНА)</div>
            <input value={target} onChange={e => setTarget(e.target.value)} placeholder="напр. EGFR" style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>РОЗМІР БІБЛІОТЕКИ</div>
            <input type="number" min={100} max={1_000_000} value={nCompounds} onChange={e => setNCompounds(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ФІНАЛЬНИХ КАНДИДАТІВ</div>
            <input type="number" min={1} max={500} value={topKFinal} onChange={e => setTopKFinal(e.target.value)} style={inputStyle} />
          </div>
        </div>

        <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
          <input type="checkbox" checked={certify} onChange={e => setCertify(e.target.checked)} />
          Додати сертифікат EU AI Act Article 9
        </label>
        <label
          title={certify
            ? "Артефакти доказовості відповідності (НЕ офіційний сертифікат): AI-компоненти з реальними метриками, покриття Annex IV, шаблон Декларації Annex V"
            : "Потребує увімкненого сертифіката EU AI Act Article 9"}
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.9rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: certify ? 'var(--text-secondary)' : 'var(--text-dim)', cursor: certify ? 'pointer' : 'not-allowed' }}
        >
          <input type="checkbox" checked={complianceArtifacts} disabled={!certify} onChange={e => setComplianceArtifacts(e.target.checked)} />
          Пакет доказовості (Annex IV/V)
        </label>

        <button onClick={run} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <FlaskConical size={14} />} ЗАПУСТИТИ УНІВЕРСАЛЬНИЙ КАСКАД
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            {[
              { label: 'ID ДЖОБИ', value: result.job_id },
              { label: 'ШАБЛОН', value: result.template_name },
              { label: 'РЕЖИМ', value: result.mode },
              { label: 'ЗРАЗОК (√N)', value: result.precognition_sample.toLocaleString() },
              { label: 'ЧАС', value: `${result.processing_ms.toFixed(1)} мс` },
            ].map(f => (
              <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
              </div>
            ))}
          </div>

          <PrecognitionDisclosure disclosure={result.precognition_disclosure} />

          {result.cascade_efficiency && (
            <div style={panelStyle}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>ЕФЕКТИВНІСТЬ КАСКАДУ</div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                {result.cascade_efficiency.total_screened.toLocaleString()} → {result.cascade_efficiency.final_candidates.toLocaleString()}{' '}
                ({result.cascade_efficiency.reduction_factor}, {result.cascade_efficiency.stage_retention_chain})
              </div>
            </div>
          )}

          {result.top_candidates && result.top_candidates.length > 0 && (
            <div style={panelStyle}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>ФІНАЛЬНІ КАНДИДАТИ (ТОП {result.top_candidates.length})</div>
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                      {['#', 'ID', 'БАЛ КАСКАДУ', 'MW', 'LOGP', 'PIC50', 'POTENCY', 'QED', 'HERG'].map(h => (
                        <SortableTh
                          key={h} label={h} sortKey={h}
                          activeKey={ucSort.sortKey} dir={ucSort.sortDir} onSort={ucSort.toggleSort}
                          style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}
                        />
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {ucSort.sorted.map(c => (
                      <tr key={c.compound_id} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{c.rank}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{c.compound_id}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--mint)', fontWeight: 700 }}>{c.cascade_score}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.mw ?? '—'}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.logp ?? '—'}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.pic50.toFixed(2)}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)', fontSize: '0.56rem' }}>{c.potency_class.replace('_', ' ')}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{c.qed_score.toFixed(2)}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: c.herg_risk === 'HIGH' ? 'var(--red)' : c.herg_risk === 'MEDIUM' ? 'var(--amber)' : 'var(--mint)' }}>{c.herg_risk}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {result.rounds && (
            <div style={panelStyle}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>ITERATIVE — {result.n_rounds} РАУНДИ</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {result.rounds.map(r => (
                  <div key={r.round} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap', borderBottom: '1px solid var(--border)', paddingBottom: '0.5rem' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--cyan)', minWidth: '80px' }}>
                      Раунд {r.round}
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                      {r.n_survivors} виживших ({r.survival_pct}%)
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      Δmin_score={r.min_score_delta} · ×top_k={r.top_k_factor} · {r.processing_ms} мс
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {result.validation_summary && (() => {
            const v = result.validation_summary;
            const verdictColor = v.pipeline_verdict === 'PRODUCTION_READY' ? 'var(--mint)'
              : v.pipeline_verdict === 'DEPLOY_WITH_MONITORING' ? 'var(--amber)' : 'var(--red)';
            const verdictLabel = v.pipeline_verdict === 'PRODUCTION_READY' ? 'ГОТОВО ДО PRODUCTION'
              : v.pipeline_verdict === 'DEPLOY_WITH_MONITORING' ? 'РОЗГОРТАННЯ З МОНІТОРИНГОМ' : 'ПОТРІБНЕ НАЛАШТУВАННЯ ПЕРЕД РОЗГОРТАННЯМ';
            return (
              <div style={{ ...panelStyle, borderLeft: `3px solid ${verdictColor}` }}>
                <div className="section-label" style={{ marginBottom: '0.6rem' }}>ВЕРДИКТ ВАЛІДАЦІЇ</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
                  <span style={{
                    fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: verdictColor,
                    border: `1px solid ${verdictColor}`, padding: '0.2rem 0.55rem',
                  }}>
                    {v.pipeline_verdict} — {verdictLabel}
                  </span>
                </div>
                <div style={{ display: 'flex', gap: '1.2rem', flexWrap: 'wrap', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                  <span>Узгодженість: <b style={{ color: 'var(--text-primary)' }}>{(v.consistency_score * 100).toFixed(1)}%</b></span>
                  <span>Escape rate: <b style={{ color: 'var(--text-primary)' }}>{(v.escape_rate * 100).toFixed(1)}%</b></span>
                  <span>Перевірено відкинутих: {v.n_rejectees_tested}</span>
                  <span>Етапів каскаду: {v.stage_count}</span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginTop: '0.4rem' }}>
                  Escape rate — частка відкинутих на попередніх етапах сполук, що все ж пройшли б поточні пороги
                  (негативний контроль каскаду). Нижче — краще (менше хибних відхилень).
                </div>
              </div>
            );
          })()}

          {result.calibration && !result.validation_summary && (
            <div style={{ ...panelStyle, borderLeft: `3px solid ${result.calibration.tune_needed ? 'var(--amber)' : 'var(--mint)'}` }}>
              <div className="section-label" style={{ marginBottom: '0.6rem' }}>КАЛІБРУВАННЯ (НЕГАТИВНИЙ КОНТРОЛЬ)</div>
              <div style={{ display: 'flex', gap: '1.2rem', flexWrap: 'wrap', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)' }}>
                <span>Escape rate: <b style={{ color: result.calibration.tune_needed ? 'var(--amber)' : 'var(--mint)' }}>{(result.calibration.escape_rate * 100).toFixed(1)}%</b></span>
                <span>Відхилених протестовано: {result.calibration.n_rejectees}</span>
                <span>Із них "втекли" б: {result.calibration.n_escaped}</span>
                <span>Інтерпретація: {result.calibration.interpretation}</span>
              </div>
              {result.calibration.tune_needed && result.calibration.tuned_stages && (
                <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                  Рекомендовані скориговані пороги: {result.calibration.tuned_stages.map(s => `${s.stage_type}(min=${s.min_score}, top${s.top_k_pct}%)`).join(', ')}
                </div>
              )}
            </div>
          )}

          {result.eu_ai_act_cert && (
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.3rem', flexWrap: 'wrap' }}>
                <Award size={14} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>EU AI ACT — {result.eu_ai_act_cert.certificate_id}</span>
                <div style={{ marginLeft: 'auto' }}>
                  <PublicationPackButtons certificateHash={result.eu_ai_act_cert.immutable_hash} computationType="virtual_screening" />
                </div>
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                Ризик: {result.eu_ai_act_cert.risk_level}
              </div>
            </div>
          )}

          <ComplianceEvidencePanel
            evidencePackage={result.evidence_package}
            gapAnalysis={result.annex_iv_gap_analysis}
            declarationTemplate={result.declaration_of_conformity_template}
          />

          <ReceiptBadge receipt={result.reproducibility_receipt} />

          <NextStepsPanel helpAnchor="screen-ucf" items={[]} />
        </div>
      )}
    </div>
  );
}

// ─── Tab: cascade benchmark (POST /pharma/cascade-screen/benchmark) ────────
// Same O(1) throughput demo pattern discover/page.tsx already offers for
// pharma_discovery_screen, but for cascade_screen -- real, tested, had zero
// UI (found auditing api/routes/pharma_cascade.py against this page).

interface CascadeBenchmarkResponse {
  benchmark: Array<{
    n_library: number;
    n_sampled: number;
    n_final: number;
    final_pct: number;
    total_ms: number;
    compounds_per_sec: number;
  }>;
  default_stages: Array<{ stage_type: string; min_score: number; top_k_pct: number }>;
  cascade_note: string;
}

function CascadeBenchmarkTab() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CascadeBenchmarkResponse | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post<CascadeBenchmarkResponse>('/pharma/cascade-screen/benchmark');
      setResult(r.data);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося виконати бенчмарк каскаду'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Реальний прогін каскаду на 3 стандартних розмірах бібліотеки (1К/10К/100К) з дефолтним 4-етапним конфігом — показує пропускну здатність, не оцінку.
        </p>
        <button onClick={run} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <Gauge size={14} />} ЗАПУСТИТИ БЕНЧМАРК
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.6rem' }}>ПРОПУСКНА ЗДАТНІСТЬ</div>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['РОЗМІР БІБЛІОТЕКИ', 'ЗРАЗОК (√N)', 'ФІНАЛЬНИХ', 'ФІНАЛЬНИЙ %', 'ЧАС', 'СПОЛУК/СЕК'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.6rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.benchmark.map(r => (
                    <tr key={r.n_library} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--text-primary)', fontWeight: 600 }}>{r.n_library.toLocaleString()}</td>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--text-secondary)' }}>{r.n_sampled.toLocaleString()}</td>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--text-secondary)' }}>{r.n_final}</td>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--mint)' }}>{r.final_pct}%</td>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--text-secondary)' }}>{r.total_ms.toFixed(1)} мс</td>
                      <td style={{ padding: '0.5rem 0.6rem', color: 'var(--cyan)', fontWeight: 700 }}>{r.compounds_per_sec.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>КАСКАД ЗА ЗАМОВЧУВАННЯМ</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', marginBottom: '0.5rem' }}>
              {result.cascade_note}
            </div>
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
              {result.default_stages.map((s, i) => (
                <span key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.2rem 0.5rem', border: '1px solid var(--border)', color: 'var(--text-dim)' }}>
                  {CASCADE_STAGE_LABEL[s.stage_type] ?? s.stage_type}: min={s.min_score}, top_k={s.top_k_pct}%
                </span>
              ))}
            </div>
          </div>

          <NextStepsPanel helpAnchor="screen-cascade-bench" items={[]} />
        </div>
      )}
    </div>
  );
}

function PhysChemTab() {
  const [compoundsText, setCompoundsText] = useState(DEFAULT_COMPOUNDS);
  const [phTarget, setPhTarget] = useState('7.4');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState<string[]>([]);
  const [result, setResult] = useState<PhysChemResponse | null>(null);

  async function run() {
    const names = compoundsText.split('\n').map(s => s.trim()).filter(Boolean);
    if (names.length === 0) { setError('Введіть хоча б одну сполуку'); return; }
    const ph = Number(phTarget);
    if (phTarget.trim() === '' || !Number.isFinite(ph) || ph < 0 || ph > 14) {
      setError('pH має бути числом від 0 до 14'); return;
    }

    setLoading(true); setError(null); setResult(null); setNotFound([]);
    try {
      const { resolved, notFound: nf } = await resolveSmiles(names);
      setNotFound(nf);
      if (resolved.length === 0) { setError('Жодну зі сполук не вдалося знайти в PubChem'); return; }

      const r = await apiClient.post('/pharma/physicochemistry-smiles', {
        compounds: resolved.map(x => x.smiles),
        ph_target: ph,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося розрахувати фізико-хімічний профіль'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          pKa (Henderson-Hasselbalch), розчинність LogS (ESOL, Delaney 2004), BCS-класифікація (FDA Amidon 1995) та рекомендації щодо рецептури для кожної сполуки при заданому pH.
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>СПОЛУКИ (НАЗВИ, ПО ОДНІЙ НА РЯДОК)</div>
            <textarea value={compoundsText} onChange={e => setCompoundsText(e.target.value)} rows={5} style={{ ...inputStyle, resize: 'vertical' }} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ЦІЛЬОВИЙ pH</div>
            <input type="number" step="0.1" min={0} max={14} value={phTarget} onChange={e => setPhTarget(e.target.value)} style={inputStyle} />
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.3rem' }}>7.4 = фізіологічний pH плазми</div>
          </div>
        </div>
        <button onClick={run} disabled={loading} style={primaryBtnStyle(loading)}>
          {loading ? <Loader2 size={14} /> : <Droplets size={14} />} РОЗРАХУВАТИ ФІЗИКО-ХІМІЮ
        </button>
      </div>

      {error && <ErrBox msg={error} />}
      {notFound.length > 0 && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
          Не знайдено в PubChem: {notFound.join(', ')}
        </div>
      )}

      {result && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          {result.results.map(row => (
            <div key={row.id} style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.6rem', flexWrap: 'wrap' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, color: 'var(--text-primary)' }}>{row.id}</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{row.ionization_type} · {row.ionization_state} при pH {row.ph_target}</span>
                <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.3rem', border: `1px solid ${SOLUBILITY_COLOR[row.solubility_class] ?? 'var(--border)'}`, padding: '0.2rem 0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: SOLUBILITY_COLOR[row.solubility_class] ?? 'var(--text-primary)' }}>
                  {row.solubility_class}
                </span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', border: '1px solid var(--border)', padding: '0.2rem 0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: 'var(--text-secondary)' }}>
                  BCS {row.bcs_class}
                </span>
                {row.lipinski_pass
                  ? <CheckCircle2 size={14} style={{ color: 'var(--mint)' }} />
                  : <span title={row.lipinski_violations.join('; ')}><X size={14} style={{ color: 'var(--red)' }} /></span>}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem', marginBottom: '0.6rem' }}>
                {[
                  { label: 'pKa (КИСЛОТА)', value: row.pka_acid ?? '—' },
                  { label: 'pKa (ОСНОВА)', value: row.pka_base ?? '—' },
                  { label: 'ІОНІЗОВАНО ПРИ pH', value: `${row.fraction_ionized_pct}%` },
                  { label: 'LogD (при pH)', value: row.logd },
                  { label: 'LogS', value: row.logs_mol_l },
                  { label: 'РОЗЧИННІСТЬ', value: `${row.solubility_mg_ml} мг/мл` },
                  { label: 'ВПЕВНЕНІСТЬ pKa', value: `${(row.pka_confidence * 100).toFixed(0)}%` },
                ].map(f => (
                  <div key={f.label}>
                    <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.15rem' }}>{f.label}</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
                  </div>
                ))}
              </div>
              {row.formulation_recommendation.length > 0 && (
                <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.5rem' }}>
                  <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>РЕЦЕПТУРНІ РЕКОМЕНДАЦІЇ</div>
                  {row.formulation_recommendation.map((s, i) => (
                    <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>· {s}</div>
                  ))}
                </div>
              )}
            </div>
          ))}
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
            Обчислено за {result.computation_time_ms.toFixed(1)} мс · {result.quantum_engine}
          </div>
          <NextStepsPanel
            helpAnchor="screen-physchem"
            items={[
              { text: 'Перевірити цю ж сполуку на зв\'язування з конкретною мішенню', href: '/screen' },
            ]}
          />
        </div>
      )}
    </div>
  );
}

// ─── Tab 4: SDF file upload (lab workflow bridge) ─────────────────────────────

type SdfMode = 'screen' | 'admet';
type SdfFormat = 'sdf' | 'csv' | 'json';

function SdfTab() {
  const [mode, setMode] = useState<SdfMode>('screen');
  const [file, setFile] = useState<File | null>(null);
  const sdfFileInputRef = useRef<HTMLInputElement>(null);
  // Live-audit finding (06.09.2026): 'ACE2' is not a curated target -- see
  // the same fix in ScreeningTab above.
  const [targetProtein, setTargetProtein] = useState('IDH1');
  const [topHits, setTopHits] = useState(50);
  const [format, setFormat] = useState<SdfFormat>('json');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jsonResult, setJsonResult] = useState<SdfJsonResult | null>(null);
  const [downloadMsg, setDownloadMsg] = useState<string | null>(null);

  async function run() {
    if (!file) { setError('Оберіть SDF-файл'); return; }
    setLoading(true); setError(null); setJsonResult(null); setDownloadMsg(null);

    const formData = new FormData();
    formData.append('file', file);
    if (mode === 'screen') {
      formData.append('target_protein', targetProtein.trim() || 'unknown');
      formData.append('top_hits', String(topHits));
    }
    formData.append('output_format', format);

    const endpoint = mode === 'screen' ? '/pharma/screen/sdf' : '/pharma/admet/sdf';

    try {
      if (format === 'json') {
        const r = await apiClient.post(endpoint, formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        });
        setJsonResult(r.data);
      } else {
        const r = await apiClient.post(endpoint, formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
          responseType: 'blob',
        });
        const mime = format === 'csv' ? 'text/csv' : 'chemical/x-mdl-sdfile';
        const blob = new Blob([r.data], { type: mime });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `aqoe_${mode}.${format}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        setDownloadMsg(`Файл aqoe_${mode}.${format} завантажено`);
      }
    } catch (err: unknown) {
      setError(apiErrMsg(err, 'Не вдалося обробити SDF-файл'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Завантажте нативний SDF/SD-файл (Schrödinger, ChemDraw, KNIME, OpenBabel, експорт з PubChem) — без потреби конвертувати формат на боці клієнта. До 50 МБ, до 100 000 молекул за раз.
        </p>

        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.9rem' }}>
          {([
            { id: 'screen' as const, label: 'СКРИНІНГ' },
            { id: 'admet' as const, label: 'ADMET' },
          ]).map(m => (
            <button key={m.id} onClick={() => setMode(m.id)} style={{
              padding: '0.4rem 0.9rem', background: mode === m.id ? 'var(--cyan-dim)' : 'transparent',
              border: `1px solid ${mode === m.id ? 'var(--cyan)' : 'var(--border)'}`,
              color: mode === m.id ? 'var(--cyan)' : 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: 'pointer',
            }}>{m.label}</button>
          ))}
        </div>

        <div style={{ marginBottom: '0.9rem' }}>
          <div className="section-label" style={{ marginBottom: '0.4rem' }}>SDF-ФАЙЛ</div>
          <input
            ref={sdfFileInputRef}
            type="file"
            accept=".sdf,.sd"
            onChange={e => setFile(e.target.files?.[0] ?? null)}
            style={{ display: 'none' }}
          />
          <button
            type="button"
            onClick={() => sdfFileInputRef.current?.click()}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.5rem 0.9rem',
              background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, cursor: 'pointer',
            }}
          >
            <Upload size={13} /> ОБРАТИ ФАЙЛ
          </button>
          {file && (
            <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
              {file.name} · {(file.size / 1024).toFixed(1)} КБ
            </div>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: mode === 'screen' ? '1fr 1fr 1fr' : '1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          {mode === 'screen' && (
            <>
              <div>
                <div className="section-label" style={{ marginBottom: '0.4rem' }}>БІЛОК-МІШЕНЬ</div>
                <input value={targetProtein} onChange={e => setTargetProtein(e.target.value)} style={inputStyle} />
              </div>
              <div>
                <div className="section-label" style={{ marginBottom: '0.4rem' }}>МАКС. ХІТІВ</div>
                <input type="number" min={1} max={10000} value={topHits} onChange={e => setTopHits(Number(e.target.value))} style={inputStyle} />
              </div>
            </>
          )}
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ФОРМАТ ВИВОДУ</div>
            <select value={format} onChange={e => setFormat(e.target.value as SdfFormat)} style={inputStyle}>
              <option value="json">JSON (переглянути тут)</option>
              <option value="csv">CSV (завантажити)</option>
              <option value="sdf">SDF (завантажити, збагачений)</option>
            </select>
          </div>
        </div>

        <button onClick={run} disabled={loading || !file} style={{ ...primaryBtnStyle(loading), opacity: (loading || !file) ? 0.6 : 1 }}>
          {loading ? <Loader2 size={14} /> : <Upload size={14} />} ОБРОБИТИ SDF
        </button>
      </div>

      {error && <ErrBox msg={error} />}
      {downloadMsg && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          <CheckCircle2 size={13} /> {downloadMsg}
        </div>
      )}

      {jsonResult && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>
            ОБРОБЛЕНО {jsonResult.molecules_processed} МОЛЕКУЛ ЗА {jsonResult.elapsed_ms.toFixed(1)} МС
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  {jsonResult.results[0] && Object.keys(jsonResult.results[0]).slice(0, 8).map(k => (
                    <th key={k} style={{ textAlign: 'left', padding: '0.35rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {jsonResult.results.slice(0, 200).map((row, i) => (
                  <tr key={i} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                    {Object.keys(jsonResult.results[0]).slice(0, 8).map(k => (
                      <td key={k} style={{ padding: '0.35rem', color: 'var(--text-primary)', whiteSpace: 'nowrap' }}>{String(row[k] ?? '—')}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {jsonResult.results.length > 200 && (
            <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
              Показано перші 200 з {jsonResult.results.length} — для повного набору оберіть формат CSV або SDF
            </div>
          )}
          <NextStepsPanel helpAnchor="screen-sdf" items={[]} />
        </div>
      )}
    </div>
  );
}

// ─── Tab: Synthesis worklist ────────────────────────────────────────────────
// POST /pharma/synthesis/worklist (api/routes/synthesis.py) -- closes the
// loop from computational screening to physical synthesis: builds a real,
// downloadable worklist CSV a researcher can hand off to a Strateos/Emerald
// cloud lab, and tracks a job. Deliberately, honestly a STUB on the actual
// robotic-lab submission (core/synthesis_executor.py's own docstring: no
// verified public "submit compounds" API contract exists for either
// provider -- see audit/findings/K.md K-16, a rejected fabricated example
// this module explicitly avoids repeating). Had zero UI anywhere in
// medicine-portal (found auditing api/routes/synthesis.py against the
// frontend) despite being real, tested (tests/unit/test_synthesis_executor.py,
// test_synthesis_jobs.py) infrastructure.

interface SynthesisReceipt { receipt_hash: string; code_version: string }

interface SynthesisSubmitResponse {
  status: string;
  job_id: string;
  job_status: string;
  provider: string;
  provider_configured: boolean;
  provider_note: string;
  // K-197 (01.09.2026): "byok" | "platform_default" | null -- which
  // credential (if any) this attempt actually used.
  credential_source: string | null;
  n_entries: number;
  n_skipped_no_smiles: number;
  reproducibility_receipt: SynthesisReceipt;
}

interface SynthesisCredential {
  provider: string;
  key_last4: string;
  is_active: boolean;
  updated_at: string | null;
}

interface SynthesisJob {
  job_id: string;
  provider: string;
  status: string;
  worklist: Array<Record<string, unknown>>;
  n_entries: number;
  n_skipped_no_smiles: number;
  provider_configured: boolean;
  reproducibility_receipt: SynthesisReceipt | null;
  created_at: string | null;
}

interface SynthesisJobHistoryEntry {
  job_id: string;
  provider: string;
  status: string;
  n_entries: number;
  n_skipped_no_smiles: number;
  provider_configured: boolean;
  created_at: string | null;
}

function SynthesisTab() {
  const [candidatesText, setCandidatesText] = useState('CCO\nc1ccccc1');
  const [provider, setProvider] = useState<'strateos' | 'emerald'>('strateos');

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [job, setJob] = useState<SynthesisSubmitResponse | SynthesisJob | null>(null);
  const [downloading, setDownloading] = useState(false);

  const [history, setHistory] = useState<SynthesisJobHistoryEntry[]>([]);

  // K-197 (01.09.2026): BYOK provider credentials -- "API постачальника -
  // це і є лабораторії в яких працюють науковці. Для них потрібно
  // створити поле для апі. Якщо не має то апі наше" (партнер). Кожен
  // акаунт може зареєструвати власний Strateos/Emerald ключ; якщо ні —
  // POST /pharma/synthesis/worklist сам відкотиться до платформного
  // дефолту (якщо налаштований) або чесно повідомить, що жодного немає.
  const [credentials, setCredentials] = useState<SynthesisCredential[]>([]);
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [savingKey, setSavingKey] = useState(false);
  const [keyError, setKeyError] = useState<string | null>(null);

  useEffect(() => { refreshHistory(); refreshCredentials(); }, []);

  async function refreshHistory() {
    try {
      const r = await apiClient.get('/pharma/synthesis/jobs', { params: { limit: 10 } });
      setHistory(r.data?.jobs ?? []);
    } catch { /* history is supplementary */ }
  }

  async function refreshCredentials() {
    try {
      const r = await apiClient.get('/pharma/synthesis/credentials');
      setCredentials(r.data?.credentials ?? []);
    } catch { /* credentials list is supplementary */ }
  }

  async function saveKey() {
    if (apiKeyInput.trim().length < 8) { setKeyError('Ключ надто короткий (мінімум 8 символів)'); return; }
    setSavingKey(true); setKeyError(null);
    try {
      await apiClient.post('/pharma/synthesis/credentials', { provider, api_key: apiKeyInput.trim() });
      setApiKeyInput('');
      refreshCredentials();
    } catch (err: unknown) {
      setKeyError(apiErrMsg(err, 'Не вдалося зберегти ключ'));
    } finally { setSavingKey(false); }
  }

  async function deleteKey(p: string) {
    try {
      await apiClient.delete(`/pharma/synthesis/credentials/${p}`);
      refreshCredentials();
    } catch (err: unknown) {
      setKeyError(apiErrMsg(err, 'Не вдалося видалити ключ'));
    }
  }

  const credentialForProvider = credentials.find(c => c.provider === provider);

  async function submit() {
    const lines = candidatesText.split('\n').map(s => s.trim()).filter(Boolean);
    if (lines.length === 0) { setSubmitError('Додайте хоча б одну сполуку (SMILES)'); return; }
    setSubmitting(true); setSubmitError(null); setJob(null);
    try {
      const r = await apiClient.post<SynthesisSubmitResponse>('/pharma/synthesis/worklist', {
        candidates: lines.map((smiles, i) => ({ smiles, name: `Candidate ${i + 1}` })),
        provider,
      });
      setJob(r.data);
      refreshHistory();
    } catch (err: unknown) {
      setSubmitError(apiErrMsg(err, 'Не вдалося сформувати worklist'));
    } finally { setSubmitting(false); }
  }

  async function loadJob(jobId: string) {
    try {
      const r = await apiClient.get(`/pharma/synthesis/worklist/${jobId}`);
      setJob(r.data.job);
    } catch (err: unknown) {
      setSubmitError(apiErrMsg(err, 'Не вдалося завантажити завдання'));
    }
  }

  async function downloadCsv(jobId: string) {
    setDownloading(true);
    try {
      const r = await apiClient.get(`/pharma/synthesis/worklist/${jobId}/export`, { responseType: 'blob' });
      const url = URL.createObjectURL(new Blob([r.data], { type: 'text/csv' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `synthesis_worklist_${jobId.slice(0, 8)}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setSubmitError(apiErrMsg(err, 'Не вдалося завантажити CSV'));
    } finally { setDownloading(false); }
  }

  const jobId = job ? ('job_id' in job ? job.job_id : null) : null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--amber)' }}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ВІД СКРИНІНГУ ДО ФІЗИЧНОГО СИНТЕЗУ</div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Формує реальний, завантажуваний worklist (CSV) для передачі в хмарну лабораторію (Strateos/Emerald) — вручну або через майбутню пряму інтеграцію.
          Саме підключення до API постачальника — чесно позначений заглушка: жодного публічно верифікованого REST-контракту для масової відправки сполук у жодного з двох постачальників не існує, тож ми не вдаємо підключення, якого немає.
        </p>
      </div>

      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>СПОЛУКИ (SMILES, ПО ОДНІЙ НА РЯДОК)</div>
        <textarea value={candidatesText} onChange={e => setCandidatesText(e.target.value)} rows={5} style={{ ...inputStyle, resize: 'vertical' }} />
        <div style={{ marginTop: '0.75rem', maxWidth: '220px' }}>
          <div className="section-label" style={{ marginBottom: '0.3rem' }}>ПОСТАЧАЛЬНИК</div>
          <div style={{ display: 'flex', gap: '0.4rem' }}>
            {(['strateos', 'emerald'] as const).map(p => (
              <button key={p} onClick={() => setProvider(p)} style={{
                padding: '0.4rem 0.8rem', background: provider === p ? 'var(--amber)' : 'transparent',
                color: provider === p ? 'var(--bg-void)' : 'var(--text-secondary)',
                border: `1px solid ${provider === p ? 'var(--amber)' : 'var(--border)'}`,
                fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer',
              }}>{p}</button>
            ))}
          </div>
        </div>
        <button onClick={submit} disabled={submitting} style={{ marginTop: '0.9rem', padding: '0.6rem 1.4rem', background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: submitting ? 'not-allowed' : 'pointer', opacity: submitting ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {submitting ? <Loader2 size={13} /> : <FlaskConical size={13} />} СФОРМУВАТИ WORKLIST
        </button>
      </div>

      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.3rem' }}>ВЛАСНИЙ API-КЛЮЧ ЛАБОРАТОРІЇ ({provider}, опційно)</div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.5, margin: '0 0 0.6rem 0' }}>
          Якщо ваша лабораторія має власний {provider}-акаунт — вкажіть тут її ключ; він шифрується (AES-256-GCM) і використовується лише для ваших запитів.
          Якщо ключа немає — використовується платформний дефолт (за наявності) або чесно повідомляється, що жодного немає.
        </p>
        {credentialForProvider ? (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.6rem', padding: '0.5rem 0.7rem', background: 'var(--bg-void)', border: '1px solid var(--mint)' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)' }}>
              ✓ Ключ налаштовано (…{credentialForProvider.key_last4})
            </span>
            <button onClick={() => deleteKey(provider)} style={{ background: 'transparent', border: '1px solid var(--red)', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, padding: '0.3rem 0.6rem', cursor: 'pointer' }}>
              ВИДАЛИТИ
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', gap: '0.4rem', maxWidth: '420px' }}>
            <input
              type="password"
              value={apiKeyInput}
              onChange={e => setApiKeyInput(e.target.value)}
              placeholder={`${provider} API key`}
              style={{ ...inputStyle, flex: 1 }}
            />
            <button onClick={saveKey} disabled={savingKey} style={{ padding: '0.5rem 1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: savingKey ? 'not-allowed' : 'pointer', opacity: savingKey ? 0.6 : 1 }}>
              {savingKey ? <Loader2 size={12} /> : 'ЗБЕРЕГТИ'}
            </button>
          </div>
        )}
        {keyError && <div style={{ marginTop: '0.4rem' }}><ErrBox msg={keyError} /></div>}
      </div>

      {submitError && <ErrBox msg={submitError} />}

      {job && (
        <div style={panelStyle}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            {[
              { label: 'ID ДЖОБИ', value: jobId },
              { label: 'ПОСТАЧАЛЬНИК', value: job.provider },
              { label: 'ЗАПИСІВ У WORKLIST', value: job.n_entries },
              { label: 'ПРОПУЩЕНО (БЕЗ SMILES)', value: job.n_skipped_no_smiles },
            ].map(f => (
              <div key={f.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{f.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
              </div>
            ))}
          </div>
          <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: job.provider_configured ? 'var(--mint)' : 'var(--amber)' }}>
            {job.provider_configured
              ? '✓ Замовлення реально відправлено постачальнику'
              : `⚠ Постачальник не підключений${'provider_note' in job && job.provider_note ? ' — ' + job.provider_note : ' — worklist сформовано, передайте CSV вручну'}`}
          </div>
          {'credential_source' in job && job.credential_source && (
            <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
              Джерело ключа: {job.credential_source === 'byok' ? 'ваш власний (BYOK)' : 'платформний дефолт'}
            </div>
          )}
          {job.reproducibility_receipt && (
            <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
              SHA-256: {job.reproducibility_receipt.receipt_hash.slice(0, 24)}…
            </div>
          )}
          {jobId && (
            <button onClick={() => downloadCsv(jobId)} disabled={downloading} style={{ marginTop: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'transparent', border: '1px solid var(--mint)', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, padding: '0.5rem 1rem', cursor: downloading ? 'not-allowed' : 'pointer', opacity: downloading ? 0.6 : 1 }}>
              {downloading ? <Loader2 size={13} /> : <Download size={13} />} ЗАВАНТАЖИТИ CSV
            </button>
          )}
        </div>
      )}

      {history.length > 0 && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>ІСТОРІЯ WORKLIST'ІВ</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {history.map(h => (
              <button key={h.job_id} onClick={() => loadJob(h.job_id)} style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem',
                padding: '0.4rem 0.7rem', background: 'var(--bg-void)', border: '1px solid var(--border)',
                color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', cursor: 'pointer', textAlign: 'left',
              }}>
                <span>{h.provider} · {h.n_entries} записів{h.n_skipped_no_smiles > 0 ? ` (${h.n_skipped_no_smiles} пропущено)` : ''}</span>
                <span style={{ color: h.provider_configured ? 'var(--mint)' : 'var(--amber)', fontWeight: 700 }}>
                  {h.provider_configured ? 'ВІДПРАВЛЕНО' : 'НЕ ПІДКЛЮЧЕНО'}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      <NextStepsPanel helpAnchor="screen-synthesis" items={[]} />
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

type TabId = 'screen' | 'selectivity' | 'physchem' | 'sdf' | 'cascade' | 'ucf' | 'cascade_bench' | 'synthesis';

export default function ScreenPage() {
  // K-222 (02.09.2026): ?tab= lands the deep-link on the specific sub-tool
  // (screen/selectivity/physchem/sdf/cascade/ucf/cascade_bench/synthesis)
  // /help's "СПРОБУВАТИ" link points to, not always the default screen tab.
  const searchParams = useSearchParams();
  const validTabs: TabId[] = ['screen', 'selectivity', 'physchem', 'sdf', 'cascade', 'ucf', 'cascade_bench', 'synthesis'];
  const tabParam = searchParams.get('tab') as TabId | null;
  const [tab, setTab] = useState<TabId>(tabParam && validTabs.includes(tabParam) ? tabParam : 'screen');
  const HELP_ANCHOR_BY_TAB: Record<TabId, string> = {
    screen: 'screen-run', selectivity: 'screen-selectivity', physchem: 'screen-physchem',
    sdf: 'screen-sdf', cascade: 'screen-cascade', ucf: 'screen-ucf',
    cascade_bench: 'screen-cascade-bench', synthesis: 'screen-synthesis',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Target size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ДОСЛІДИТИ</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={HELP_ANCHOR_BY_TAB[tab]} />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Скринінг сполук проти білка-мішені, порівняння селективності між мішенями, фізико-хімічний/ADME профіль та пряме завантаження SDF-файлів з лабораторного обладнання.
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
        {[
          { id: 'screen' as const, label: 'СКРИНІНГ', icon: Target },
          { id: 'selectivity' as const, label: 'СЕЛЕКТИВНІСТЬ', icon: Crosshair },
          { id: 'physchem' as const, label: 'ФІЗИКО-ХІМІЯ', icon: Droplets },
          { id: 'sdf' as const, label: 'SDF-ФАЙЛ', icon: Upload },
          { id: 'cascade' as const, label: 'КАСКАД', icon: FlaskConical },
          { id: 'ucf' as const, label: 'УНІВЕРСАЛЬНИЙ КАСКАД', icon: Layers },
          { id: 'cascade_bench' as const, label: 'БЕНЧМАРК КАСКАДУ', icon: Gauge },
          { id: 'synthesis' as const, label: 'СИНТЕЗ', icon: Beaker },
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

      {tab === 'screen' && <ScreeningTab />}
      {tab === 'selectivity' && <SelectivityTab />}
      {tab === 'physchem' && <PhysChemTab />}
      {tab === 'sdf' && <SdfTab />}
      {tab === 'cascade' && <CascadeTab />}
      {tab === 'ucf' && <UniversalCascadeTab />}
      {tab === 'cascade_bench' && <CascadeBenchmarkTab />}
      {tab === 'synthesis' && <SynthesisTab />}
    </div>
  );
}
