'use client';

import { useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Award, BarChart3, CheckCircle2, ChevronDown, ChevronUp, Download, FileCheck2,
  FlaskConical, Loader2, Search, ShieldCheck, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';
import { PublicationPackButtons } from '@/components/PublicationPackButtons';
import SortableTh from '@/components/SortableTh';
import { useTableSort, type SortAccessor } from '@/hooks/useTableSort';

// ─── Types (matching api/routes/compliance.py response shapes exactly) ───────

interface AssessResult {
  assessment_id: string;
  system_id: string;
  domain: string;
  risk_level: string;
  overall_score: number;
  compliant: boolean;
  checks_passed: number;
  checks_total: number;
  assessed_at: string;
}

interface ComplianceCheck {
  requirement_id: string;
  article: string;
  description: string;
  passed: boolean;
  evidence: string;
  recommendation: string | null;
}

interface ComplianceReport {
  checks: ComplianceCheck[];
  known_risks: string[];
  residual_risks: string[];
  mitigation_measures: string[];
}

// GET /compliance/article9/gap-analysis/{assessment_id} -- Annex IV (9
// sections) coverage inventory, built and tested on the backend but never
// surfaced anywhere in medicine-portal (found auditing api/routes/
// compliance.py against this page). Distinct from ComplianceReport above
// (which lists the Article 9 checks the assessment ran) -- this maps those
// same results onto the actual 9-section structure the regulation's Annex
// IV technical-documentation requirement uses, section by section.
interface AnnexIVSection {
  section: string;
  title: string;
  requires: string;
  status: 'covered' | 'partial' | 'requires_manufacturer_input';
  evidence: string;
  gap: string | null;
}

interface AnnexIVGapAnalysis {
  system_id: string;
  domain: string;
  annexReference: string;
  sections: AnnexIVSection[];
  summary: { total: number; covered: number; partial: number; requires_manufacturer_input: number };
  legalNote: string;
}

const ANNEX_STATUS_COLOR: Record<string, string> = {
  covered: 'var(--mint)', partial: 'var(--amber)', requires_manufacturer_input: 'var(--text-dim)',
};

const ANNEX_STATUS_LABEL: Record<string, string> = {
  covered: 'ПОКРИТО', partial: 'ЧАСТКОВО', requires_manufacturer_input: 'ПОТРЕБУЄ ВИРОБНИКА',
};

// K-176/K-178 (29.08.2026): /compliance/article9/certify gained an opt-in
// blockchainAnchor (same pattern already live on /pharma/discovery/screen
// and /pharma/cascade-screen) -- this page never requested or rendered
// either evidence_package or blockchain_anchor, so a client asking for
// "pre-established, blockchain-anchored evidence for the regulatory
// commission" (the exact service this page implements) had no way to
// actually get it through the UI. Backend was ready; this closes the gap.
interface BlockchainAnchor {
  anchored: boolean;
  tx_hash?: string;
  contract_address?: string;
  reason?: string;
}

interface EvidencePackage {
  legalStatus: { isOfficialCertificate: boolean; note: string };
  internalComplianceRecord: { recordId: string; immutableHash: string };
  reproducibility: Record<string, unknown> | null;
  blockchainAnchor: BlockchainAnchor | null;
  [key: string]: unknown;
}

interface CertifyResult {
  certificate_id: string;
  system_id: string;
  domain: string;
  risk_level: string;
  compliance_standards: string[];
  overall_score: number;
  issued_at: string;
  valid_until: string;
  amplitude_engine: string;
  amplitude_value: number;
  holomisha_certainty: number;
  energy_kwh: number;
  co2_kg: number;
  immutable_hash: string;
  checks_passed: number;
  checks_total: number;
  evidence_package: EvidencePackage | null;
  blockchain_anchor: BlockchainAnchor | null;
}

// ─── Types (matching api/routes/pharma_chem_validate.py response shapes) ─────

interface PropertyMetrics {
  n_samples: number;
  rmse: number | null;
  mae: number | null;
  pearson_r: number | null;
  spearman_r: number | null;
  mean_error: number | null;
  rating: string;
}

interface PerClassMetrics {
  mol_class: string;
  n_molecules: number;
  n_ok: number;
  ip_pearson_r: number | null;
  ip_rating: string;
  en_pearson_r: number | null;
  en_rating: string;
}

interface LipinskiValidation {
  n_drug_class: number;
  correct_predictions: number;
  accuracy: number;
}

interface ValidationResult {
  validation_id: string;
  run_at: string;
  basis_set: string;
  subset_filter: string | null;
  n_molecules: number;
  n_computed_ok: number;
  n_failed: number;
  metrics: Record<string, PropertyMetrics>;
  per_class: Record<string, PerClassMetrics>;
  lipinski_validation: LipinskiValidation;
  overall_score: number;
  verdict: 'VALIDATED' | 'PARTIAL' | 'NEEDS_REVIEW';
  summary: string[];
  elapsed_ms: number;
  reference_sources: Record<string, string>;
}

const VERDICT_COLOR: Record<string, string> = {
  VALIDATED: 'var(--mint)', PARTIAL: 'var(--amber)', NEEDS_REVIEW: 'var(--red)',
};

const VERDICT_LABEL: Record<string, string> = {
  VALIDATED: 'ПІДТВЕРДЖЕНО', PARTIAL: 'ЧАСТКОВО', NEEDS_REVIEW: 'ПОТРЕБУЄ ПЕРЕВІРКИ',
};

const PROPERTY_LABELS: Record<string, string> = {
  ground_state_energy_hartree: 'ЕНЕРГІЯ ОСН. СТАНУ (Ha)',
  ionization_potential_ev: 'ПОТЕНЦІАЛ ІОНІЗАЦІЇ (еВ)',
  homo_lumo_gap_ev: 'HOMO-LUMO ЗАЗОР (еВ)',
  mean_electronegativity: 'ЕЛЕКТРОНЕГАТИВНІСТЬ',
};

const SUBSET_OPTIONS = [
  // Live-audit finding (06.09.2026): stale "40" label -- the reference
  // dataset was expanded to 48 molecules (api/routes/pharma_chem_validate.py:922),
  // but this "all" quick-filter button was never updated to match.
  { id: null as string | null, label: 'УСІ 48' },
  { id: 'A_small', label: 'A: МАЛІ' },
  { id: 'B_organic', label: 'B: ОРГАНІЧНІ' },
  { id: 'C_hetero', label: 'C: ГЕТЕРО' },
  { id: 'D_drug', label: 'D: ЛІКОПОДІБНІ' },
];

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

const RISK_COLOR: Record<string, string> = {
  minimal: 'var(--mint)', limited: 'var(--cyan)', high: 'var(--amber)', unacceptable: 'var(--red)',
};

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
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)', wordBreak: 'break-all' }}>{value ?? '—'}</div>
    </div>
  );
}

function ComplianceTab() {
  const [systemId, setSystemId] = useState(() => `screening-${new Date().toISOString().slice(0, 10)}`);
  const [qubits, setQubits] = useState(1023);

  const [assessing, setAssessing] = useState(false);
  const [assessError, setAssessError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<AssessResult | null>(null);

  const [reportOpen, setReportOpen] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);
  const [report, setReport] = useState<ComplianceReport | null>(null);

  const [gapOpen, setGapOpen] = useState(false);
  const [gapLoading, setGapLoading] = useState(false);
  const [gapAnalysis, setGapAnalysis] = useState<AnnexIVGapAnalysis | null>(null);

  const [certifying, setCertifying] = useState(false);
  const [certifyError, setCertifyError] = useState<string | null>(null);
  const [certificate, setCertificate] = useState<CertifyResult | null>(null);
  // K-176/K-178: opt-in evidence package (JSON-LD, not an official
  // certificate -- see legalStatus.note) + Polygon anchor. Both off by
  // default: anchoring spends real gas from the platform's own wallet.
  const [includeEvidence, setIncludeEvidence] = useState(true);
  const [anchorOnChain, setAnchorOnChain] = useState(false);
  const [evidenceJsonOpen, setEvidenceJsonOpen] = useState(false);

  async function runAssess() {
    setAssessing(true);
    setAssessError(null);
    setAssessment(null);
    setCertificate(null);
    setReport(null);
    setReportOpen(false);
    setGapAnalysis(null);
    setGapOpen(false);
    try {
      const r = await apiClient.post('/compliance/article9/assess', {
        system_id: systemId.trim(),
        domain: 'pharma',
        qubits,
        has_logging: true,
        has_human_oversight: true,
        energy_kwh: 0.0001,
      });
      setAssessment(r.data);
    } catch (err: unknown) {
      setAssessError(extractApiError(err, 'Не вдалося виконати оцінку'));
    } finally {
      setAssessing(false);
    }
  }

  async function toggleReport() {
    if (!assessment) return;
    if (reportOpen) { setReportOpen(false); return; }
    setReportOpen(true);
    if (report) return;
    setReportLoading(true);
    try {
      const r = await apiClient.get(`/compliance/article9/report/${assessment.assessment_id}`);
      setReport(r.data);
    } catch {
      setReport(null);
    } finally {
      setReportLoading(false);
    }
  }

  async function toggleGapAnalysis() {
    if (!assessment) return;
    if (gapOpen) { setGapOpen(false); return; }
    setGapOpen(true);
    if (gapAnalysis) return;
    setGapLoading(true);
    try {
      const r = await apiClient.get(`/compliance/article9/gap-analysis/${assessment.assessment_id}`);
      setGapAnalysis(r.data);
    } catch {
      setGapAnalysis(null);
    } finally {
      setGapLoading(false);
    }
  }

  async function runCertify() {
    if (!assessment) return;
    setCertifying(true);
    setCertifyError(null);
    setCertificate(null);
    try {
      const r = await apiClient.post('/compliance/article9/certify', {
        system_id: assessment.system_id,
        assessment_id: assessment.assessment_id,
        include_evidence_package: includeEvidence,
        anchor_on_chain: includeEvidence && anchorOnChain,
      });
      setCertificate(r.data);
    } catch (err: unknown) {
      setCertifyError(extractApiError(err, 'Не вдалося видати сертифікат'));
    } finally {
      setCertifying(false);
    }
  }

  function downloadCertificate() {
    if (!certificate) return;
    const blob = new Blob([JSON.stringify(certificate, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${certificate.certificate_id}.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={panelStyle}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>НАЗВА КАМПАНІЇ / СИСТЕМИ</div>
            <input value={systemId} onChange={e => setSystemId(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div
              className="section-label"
              style={{ marginBottom: '0.4rem' }}
              title="Математичний параметр розмірності O(1)-формули A.B.S.O.L.U.T.E. (K-187, 01.09.2026), не фізичний кубіт."
            >МАСШТАБ (КУБІТІВ)</div>
            <input type="number" value={qubits} onChange={e => setQubits(Number(e.target.value))} style={inputStyle} />
          </div>
        </div>
        <button onClick={runAssess} disabled={assessing || !systemId.trim()} style={{ padding: '0.6rem 1.4rem', background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: assessing ? 'not-allowed' : 'pointer', opacity: assessing ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {assessing ? <Loader2 size={13} /> : <ShieldCheck size={13} />} ОЦІНИТИ ВІДПОВІДНІСТЬ
        </button>
      </div>

      {assessError && <ErrBox msg={assessError} />}

      {assessment && (
        <>
          <div style={{ ...panelStyle, borderLeft: `3px solid ${assessment.compliant ? 'var(--mint)' : 'var(--amber)'}` }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
              {assessment.compliant
                ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700 }}><CheckCircle2 size={14} /> ВІДПОВІДАЄ</span>
                : <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700 }}><X size={14} /> НЕ ВІДПОВІДАЄ</span>}
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: RISK_COLOR[assessment.risk_level] ?? 'var(--text-dim)', border: `1px solid ${RISK_COLOR[assessment.risk_level] ?? 'var(--border)'}`, padding: '0.15rem 0.5rem' }}>
                РИЗИК: {assessment.risk_level.toUpperCase()}
              </span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
              <Field label="ЗАГАЛЬНИЙ БАЛ" value={`${(assessment.overall_score * 100).toFixed(1)}%`} />
              <Field label="ПЕРЕВІРОК ПРОЙДЕНО" value={`${assessment.checks_passed}/${assessment.checks_total}`} />
              <Field label="ДОМЕН" value={assessment.domain} />
              <Field label="ОЦІНЕНО" value={new Date(assessment.assessed_at).toLocaleString('uk-UA')} />
            </div>

            <button onClick={toggleReport} style={{ marginTop: '0.9rem', display: 'flex', alignItems: 'center', gap: '0.35rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.4rem 0.7rem', cursor: 'pointer' }}>
              <FileCheck2 size={12} /> ДЕТАЛЬНИЙ ЗВІТ ПЕРЕВІРОК {reportOpen ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </button>

            {reportOpen && (
              reportLoading ? (
                <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                  <Loader2 size={12} /> ЗАВАНТАЖЕННЯ…
                </div>
              ) : report ? (
                <div style={{ marginTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                  {report.checks.map(c => (
                    <div key={c.requirement_id} style={{ background: 'var(--bg-void)', border: `1px solid ${c.passed ? 'var(--border)' : 'var(--amber)'}`, padding: '0.6rem 0.75rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.25rem' }}>
                        {c.passed ? <CheckCircle2 size={12} style={{ color: 'var(--mint)' }} /> : <X size={12} style={{ color: 'var(--amber)' }} />}
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>{c.article}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{c.requirement_id}</span>
                      </div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', marginBottom: '0.2rem' }}>{c.description}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{c.evidence}</div>
                      {c.recommendation && (
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', marginTop: '0.2rem' }}>→ {c.recommendation}</div>
                      )}
                    </div>
                  ))}
                </div>
              ) : null
            )}

            <button onClick={toggleGapAnalysis} style={{ marginTop: '0.6rem', display: 'flex', alignItems: 'center', gap: '0.35rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.4rem 0.7rem', cursor: 'pointer' }}>
              <FileCheck2 size={12} /> ANNEX IV GAP-АНАЛІЗ (9 РОЗДІЛІВ) {gapOpen ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            </button>

            {gapOpen && (
              gapLoading ? (
                <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                  <Loader2 size={12} /> ЗАВАНТАЖЕННЯ…
                </div>
              ) : gapAnalysis ? (
                <div style={{ marginTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                    {(['covered', 'partial', 'requires_manufacturer_input'] as const).map(s => (
                      <span key={s} style={{ color: ANNEX_STATUS_COLOR[s], border: `1px solid ${ANNEX_STATUS_COLOR[s]}`, padding: '0.15rem 0.5rem' }}>
                        {ANNEX_STATUS_LABEL[s]}: {gapAnalysis.summary[s]}/{gapAnalysis.summary.total}
                      </span>
                    ))}
                  </div>
                  {gapAnalysis.sections.map(s => (
                    <div key={s.section} style={{ background: 'var(--bg-void)', border: `1px solid ${s.status === 'covered' ? 'var(--border)' : ANNEX_STATUS_COLOR[s.status]}`, padding: '0.6rem 0.75rem' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.25rem', flexWrap: 'wrap' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>§{s.section}. {s.title}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: ANNEX_STATUS_COLOR[s.status], border: `1px solid ${ANNEX_STATUS_COLOR[s.status]}`, padding: '0.1rem 0.4rem' }}>
                          {ANNEX_STATUS_LABEL[s.status]}
                        </span>
                      </div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>{s.requires}</div>
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)' }}>{s.evidence}</div>
                      {s.gap && (
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', marginTop: '0.3rem' }}>→ {s.gap}</div>
                      )}
                    </div>
                  ))}
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>{gapAnalysis.legalNote}</div>
                </div>
              ) : null
            )}
          </div>

          {assessment.compliant && !certificate && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginBottom: '0.9rem' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
                  <input type="checkbox" checked={includeEvidence} onChange={e => setIncludeEvidence(e.target.checked)} />
                  Додати пакет доказовості (не офіційний сертифікат — див. нижче)
                </label>
                <label
                  style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: includeEvidence ? 'var(--text-secondary)' : 'var(--text-dim)', cursor: includeEvidence ? 'pointer' : 'not-allowed', paddingLeft: '1.2rem' }}
                  title="Анкорує SHA-256 ресіпт відтворюваності реальною транзакцією в блокчейні Polygon Amoy — незалежний, публічно перевірний доказ дати й цілісності для регулятора (не потребує довіри до нас)"
                >
                  <input type="checkbox" checked={anchorOnChain} disabled={!includeEvidence} onChange={e => setAnchorOnChain(e.target.checked)} />
                  Зафіксувати в блокчейні (Polygon Amoy) — незалежний доказ дати й цілісності
                </label>
              </div>
              <button onClick={runCertify} disabled={certifying} style={{ padding: '0.6rem 1.4rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: certifying ? 'not-allowed' : 'pointer', opacity: certifying ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                {certifying ? <Loader2 size={13} /> : <Award size={13} />} ОТРИМАТИ СЕРТИФІКАТ
              </button>
              {certifyError && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={certifyError} /></div>}
            </div>
          )}

          {!assessment.compliant && (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
              Сертифікат видається лише при повній відповідності — перегляньте рекомендації вище.
            </div>
          )}

          {certificate && (
            <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <Award size={15} style={{ color: 'var(--cyan)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--cyan)' }}>СЕРТИФІКАТ ВИДАНО</span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{certificate.certificate_id}</span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
                <Field label="ВИДАНО" value={new Date(certificate.issued_at).toLocaleString('uk-UA')} />
                <Field label="ДІЙСНИЙ ДО" value={new Date(certificate.valid_until).toLocaleDateString('uk-UA')} />
                <Field label="СТАНДАРТИ" value={certificate.compliance_standards.join(', ')} />
                <Field label="ДВИГУН" value={certificate.amplitude_engine} />
                <Field label="ВПЕВНЕНІСТЬ" value={`${(certificate.holomisha_certainty * 100).toFixed(2)}%`} />
                <Field label="ЕНЕРГІЯ / CO₂" value={`${certificate.energy_kwh.toExponential(2)} кВт·год / ${certificate.co2_kg.toExponential(2)} кг`} />
              </div>
              <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem', marginBottom: '0.9rem' }}>
                <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>НЕЗМІННИЙ SHA-256 ВІДБИТОК</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', wordBreak: 'break-all' }}>{certificate.immutable_hash}</div>
              </div>
              {certificate.evidence_package && (
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--mint)', padding: '0.7rem 0.85rem', marginBottom: '0.9rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
                    <FileCheck2 size={13} style={{ color: 'var(--mint)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--mint)' }}>ПАКЕТ ДОКАЗОВОСТІ</span>
                  </div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
                    {certificate.evidence_package.legalStatus.note}
                  </div>
                  {certificate.blockchain_anchor && (
                    certificate.blockchain_anchor.anchored ? (
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <span>✓ Зафіксовано в блокчейні (Polygon Amoy)</span>
                        <a
                          href={`https://amoy.polygonscan.com/tx/${certificate.blockchain_anchor.tx_hash}`}
                          target="_blank" rel="noopener noreferrer"
                          style={{ color: 'var(--cyan)', wordBreak: 'break-all' }}
                        >
                          {certificate.blockchain_anchor.tx_hash}
                        </a>
                      </div>
                    ) : (
                      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                        Блокчейн-якір не встановлено: {certificate.blockchain_anchor.reason ?? 'не запитано'}
                      </div>
                    )
                  )}
                  <button
                    onClick={() => setEvidenceJsonOpen(o => !o)}
                    style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'none', border: 'none', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', cursor: 'pointer', padding: 0 }}
                  >
                    {evidenceJsonOpen ? <ChevronUp size={11} /> : <ChevronDown size={11} />} {evidenceJsonOpen ? 'СХОВАТИ' : 'ПОКАЗАТИ'} JSON-LD ПОВНІСТЮ
                  </button>
                  {evidenceJsonOpen && (
                    <pre style={{ marginTop: '0.5rem', maxHeight: '260px', overflow: 'auto', fontSize: '0.55rem', color: 'var(--text-secondary)', background: 'var(--bg-panel)', padding: '0.6rem', border: '1px solid var(--border)' }}>
                      {JSON.stringify(certificate.evidence_package, null, 2)}
                    </pre>
                  )}
                </div>
              )}
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
                <button onClick={downloadCertificate} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'transparent', border: '1px solid var(--mint)', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, padding: '0.5rem 1rem', cursor: 'pointer' }}>
                  <Download size={13} /> ЗАВАНТАЖИТИ JSON
                </button>
                <PublicationPackButtons certificateHash={certificate.immutable_hash} computationType="custom" />
              </div>
            </div>
          )}

          <NextStepsPanel helpAnchor="reports-compliance" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Validation tab ─────────────────────────────────────────────────────────
// 2026-08-11: POST /pharma-chem/validate existed on the backend — a blind
// validation of the VITAEngine pipeline (VQE energy, ionization potential,
// HOMO-LUMO gap, electronegativity, Lipinski classification) against 40 real
// reference molecules with PUBLISHED sources (Szabo & Ostlund 1989, NIST
// WebBook, G2 benchmark, Pauling scale) — with zero UI. This is the concrete
// answer to "chym my krashchi za konkurentiv": not a claimed accuracy number,
// a reproducible one, run on demand, against citable literature values.

// GET /pharma-chem/validate/dataset -- the actual 48 named reference
// molecules ValidationTab's blind run is scored against. Existed on the
// backend, zero UI: the page showed aggregate RMSE/Pearson-r and a
// per-property citation string (reference_sources below), but never the
// underlying per-molecule reference values themselves -- a scientist
// couldn't check which 48 compounds, or what known value each one was
// compared against, without reading the source code. Static data, no
// compute cost, so no explicit certify/compliance gating needed here.
interface ReferenceMolecule {
  formula: string;
  mol_class: string;
  drug_name: string | null;
  n_electrons: number;
  ref_energy_hartree: number | null;
  ref_ip_ev: number | null;
  ref_en: number | null;
  ref_homo_lumo_ev: number | null;
  smiles: string | null;
  lipinski_pass: boolean | null;
  has_energy_ref: boolean;
}

interface ReferenceDataset {
  total: number;
  by_class: Record<string, number>;
  molecules: ReferenceMolecule[];
  reference_sources: Record<string, string>;
}

function ValidationTab() {
  const [subset, setSubset] = useState<string | null>(null);
  const [basisSet, setBasisSet] = useState<'sto-3g' | '6-31g' | 'cc-pvdz'>('sto-3g');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ValidationResult | null>(null);

  // K-374 (21.09.2026, audit/findings/K.md): use_ab_initio_homo_lumo existed
  // on the backend since K-364/K-365/K-371 (real PySCF Hartree-Fock per
  // molecule, measurably improves homo_lumo_gap_ev and ionization_potential_ev
  // from POOR/FAIR to FAIR/EXCELLENT -- audit/findings/K.md K-364/K-371) but
  // was never exposed here, so no real user could ever trigger it. Real SCF
  // is slow (live-measured: 2.75s for a 10-molecule subset, ~98s for the
  // full 48) -- the checkbox carries an explicit runtime warning and the
  // POST below extends the axios timeout accordingly (matches the existing
  // /lab/session pattern in assistant/page.tsx).
  const [useAbInitio, setUseAbInitio] = useState(false);

  const [datasetOpen, setDatasetOpen] = useState(false);
  const [dataset, setDataset] = useState<ReferenceDataset | null>(null);

  // Partner, 23.09.2026: click-to-sort, same shared pattern as /discover.
  const moleculeAccessors: Record<string, SortAccessor<ReferenceMolecule>> = {
    'ФОРМУЛА': m => m.formula,
    'КЛАС': m => m.mol_class,
    'ПРЕПАРАТ': m => m.drug_name,
    'E (Ha)': m => m.ref_energy_hartree,
    'IP (еВ)': m => m.ref_ip_ev,
    'HOMO-LUMO (еВ)': m => m.ref_homo_lumo_ev,
    'EN': m => m.ref_en,
    'LIPINSKI': m => m.lipinski_pass,
  };
  const moleculeSort = useTableSort<ReferenceMolecule>(dataset?.molecules ?? [], moleculeAccessors);
  const [datasetLoading, setDatasetLoading] = useState(false);

  async function toggleDataset() {
    if (datasetOpen) { setDatasetOpen(false); return; }
    setDatasetOpen(true);
    if (dataset) return;
    setDatasetLoading(true);
    try {
      const r = await apiClient.get<ReferenceDataset>('/pharma-chem/validate/dataset');
      setDataset(r.data);
    } catch {
      setDataset(null);
    } finally {
      setDatasetLoading(false);
    }
  }

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post(
        '/pharma-chem/validate',
        { subset, basis_set: basisSet, use_ab_initio_homo_lumo: useAbInitio },
        useAbInitio ? { timeout: 180000 } : undefined,
      );
      setResult(r.data.validation);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати валідацію'));
    } finally { setLoading(false); }
  }

  // GET /pharma-chem/validate/{run_id} -- same permalink pattern as
  // CascadeTab's loadById (screen/page.tsx): every validation run was
  // already stored server-side, retrievable by validation_id, with zero UI.
  const [loadId, setLoadId] = useState('');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [loadLoading, setLoadLoading] = useState(false);

  async function loadById() {
    const id = loadId.trim();
    if (!id) return;
    setLoadLoading(true); setLoadError(null);
    try {
      const r = await apiClient.get(`/pharma-chem/validate/${id}`);
      setResult(r.data.result);
      setError(null);
    } catch (err: unknown) {
      setLoadError(extractApiError(err, `Валідацію "${id}" не знайдено`));
    } finally {
      setLoadLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={panelStyle}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: '0 0 0.9rem' }}>
          Сліпий прогін обчислювального рушія (VQE, електронегативність, потенціал іонізації) проти 48 реальних референсних молекул
          з опублікованих джерел — рушій НЕ бачить еталонні значення під час обчислення, порівняння відбувається лише після.
        </p>
        <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
          <input
            value={loadId}
            onChange={e => setLoadId(e.target.value)}
            placeholder="ID валідації — завантажити попередній результат"
            style={{ ...inputStyle, maxWidth: '340px' }}
          />
          <button
            onClick={loadById}
            disabled={loadLoading || !loadId.trim()}
            style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.35rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, cursor: loadLoading || !loadId.trim() ? 'not-allowed' : 'pointer', opacity: loadLoading || !loadId.trim() ? 0.5 : 1 }}
          >
            {loadLoading ? <Loader2 size={11} /> : <Search size={11} />} ЗАВАНТАЖИТИ
          </button>
          {loadError && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--red)' }}>{loadError}</span>}
        </div>
        <button
          onClick={toggleDataset}
          style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.35rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, cursor: 'pointer', marginBottom: '0.75rem' }}
        >
          {datasetLoading ? <Loader2 size={11} /> : (datasetOpen ? <ChevronUp size={11} /> : <ChevronDown size={11} />)} РЕФЕРЕНСНИЙ ДАТАСЕТ (48 МОЛЕКУЛ)
        </button>
        {datasetOpen && dataset && (
          <div style={{ marginBottom: '0.9rem', border: '1px solid var(--border)', padding: '0.75rem' }}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
              {dataset.total} молекул · {Object.entries(dataset.by_class).map(([c, n]) => `${c}: ${n}`).join(' · ')}
            </div>
            <div style={{ overflowX: 'auto', maxHeight: '320px', overflowY: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['ФОРМУЛА', 'КЛАС', 'ПРЕПАРАТ', 'E (Ha)', 'IP (еВ)', 'HOMO-LUMO (еВ)', 'EN', 'LIPINSKI'].map(h => (
                      <SortableTh
                        key={h} label={h} sortKey={h}
                        activeKey={moleculeSort.sortKey} dir={moleculeSort.sortDir} onSort={moleculeSort.toggleSort}
                        style={{ textAlign: 'left', padding: '0.3rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700, position: 'sticky', top: 0, background: 'var(--bg-panel)' }}
                      />
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {moleculeSort.sorted.map(m => (
                    <tr key={m.formula + (m.smiles ?? '')} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-primary)' }}>{m.formula}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-secondary)' }}>{m.mol_class}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-secondary)' }}>{m.drug_name ?? '—'}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-dim)' }}>{m.ref_energy_hartree ?? '—'}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-dim)' }}>{m.ref_ip_ev ?? '—'}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-dim)' }}>{m.ref_homo_lumo_ev ?? '—'}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: 'var(--text-dim)' }}>{m.ref_en ?? '—'}</td>
                      <td style={{ padding: '0.3rem 0.5rem', color: m.lipinski_pass ? 'var(--mint)' : m.lipinski_pass === false ? 'var(--red)' : 'var(--text-dim)' }}>
                        {m.lipinski_pass == null ? '—' : (m.lipinski_pass ? 'так' : 'ні')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          {SUBSET_OPTIONS.map(s => (
            <button key={s.label} onClick={() => setSubset(s.id)} style={{
              padding: '0.4rem 0.8rem', background: subset === s.id ? 'var(--cyan-dim)' : 'transparent',
              border: `1px solid ${subset === s.id ? 'var(--cyan)' : 'var(--border)'}`,
              color: subset === s.id ? 'var(--cyan)' : 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer',
            }}>{s.label}</button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          {(['sto-3g', '6-31g', 'cc-pvdz'] as const).map(b => (
            <button key={b} onClick={() => setBasisSet(b)} style={{
              padding: '0.3rem 0.65rem', background: basisSet === b ? 'var(--mint-dim, rgba(28,138,75,0.08))' : 'transparent',
              border: `1px solid ${basisSet === b ? 'var(--mint)' : 'var(--border)'}`,
              color: basisSet === b ? 'var(--mint)' : 'var(--text-dim)',
              fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: 700, cursor: 'pointer',
            }}>{b}</button>
          ))}
        </div>
        <label style={{ display: 'flex', alignItems: 'flex-start', gap: '0.4rem', marginBottom: '0.9rem', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={useAbInitio}
            onChange={e => setUseAbInitio(e.target.checked)}
            style={{ marginTop: '0.15rem' }}
          />
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
            РЕАЛЬНИЙ AB-INITIO HOMO-LUMO/IP (замість евристики для цих 2 з 4 властивостей) —
            <span style={{ color: 'var(--text-dim)' }}> повільніше: ~3с на молекулу малого розміру, до ~2 хв на весь набір 48 молекул. Виміряно: зазор HOMO-LUMO r=-0,36→+0,76, IP r=0,63→0,91 (audit/findings/K.md K-364/K-371).</span>
          </span>
        </label>
        <button onClick={run} disabled={loading} style={{ padding: '0.6rem 1.4rem', background: 'var(--cyan)', border: '1px solid var(--cyan)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {loading ? <Loader2 size={13} /> : <FlaskConical size={13} />} ЗАПУСТИТИ ВАЛІДАЦІЮ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ ...panelStyle, borderLeft: `3px solid ${VERDICT_COLOR[result.verdict] ?? 'var(--border)'}` }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: VERDICT_COLOR[result.verdict] ?? 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700 }}>
                {result.verdict === 'VALIDATED' ? <CheckCircle2 size={14} /> : <BarChart3 size={14} />} {VERDICT_LABEL[result.verdict] ?? result.verdict}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                загальний бал: {(result.overall_score * 100).toFixed(1)}% · {result.n_computed_ok}/{result.n_molecules} обчислено · {result.elapsed_ms.toFixed(1)} мс
              </span>
            </div>

            <div className="table-scroll" style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['ВЛАСТИВІСТЬ', 'N', 'RMSE', 'PEARSON R', 'ОЦІНКА'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(result.metrics).map(([prop, m]) => (
                    <tr key={prop} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{PROPERTY_LABELS[prop] ?? prop}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{m.n_samples}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{m.rmse != null ? m.rmse.toFixed(4) : '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--cyan)', fontWeight: 700 }}>{m.pearson_r != null ? m.pearson_r.toFixed(4) : '—'}</td>
                      <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{m.rating}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.6rem' }}>
            <Field label="LIPINSKI (КЛАС D) ТОЧНІСТЬ" value={`${result.lipinski_validation.correct_predictions}/${result.lipinski_validation.n_drug_class} (${(result.lipinski_validation.accuracy * 100).toFixed(0)}%)`} />
            <Field label="ID ВАЛІДАЦІЇ" value={result.validation_id} />
            <Field label="БАЗИС" value={result.basis_set} />
            <Field label="ПІДМНОЖИНА" value={result.subset_filter ?? 'усі класи'} />
          </div>

          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>ДЖЕРЕЛА РЕФЕРЕНСНИХ ЗНАЧЕНЬ</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {Object.entries(result.reference_sources).map(([k, v]) => (
                <div key={k} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)' }}>
                  <span style={{ color: 'var(--text-dim)' }}>{k}:</span> {v}
                </div>
              ))}
            </div>
          </div>

          <NextStepsPanel helpAnchor="reports-validation" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── Page ───────────────────────────────────────────────────────────────────

export default function ReportsPage() {
  // K-314 (19.09.2026): ?tab=compliance|validation lets кабінет's tool
  // directory deep-link straight to a sub-tool -- same pattern already
  // used by /screen, /discover, /chem, /genomics, /ask.
  const searchParams = useSearchParams();
  const tabParam = searchParams.get('tab');
  const [tab, setTab] = useState<'compliance' | 'validation'>(
    tabParam === 'validation' ? 'validation' : 'compliance'
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Award size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ЗВІТИ ТА СЕРТИФІКАТИ</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={`reports-${tab}`} />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Оцініть свою дослідницьку кампанію за EU AI Act Article 9 та отримайте сертифікат з незмінним SHA-256 підписом,
          або запустіть сліпу валідацію обчислювального рушія проти реальних референсних даних з опублікованих джерел.
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
        {[
          { id: 'compliance' as const, label: 'EU AI ACT ВІДПОВІДНІСТЬ', icon: ShieldCheck },
          { id: 'validation' as const, label: 'ВАЛІДАЦІЯ МЕТОДОЛОГІЇ', icon: FlaskConical },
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

      {tab === 'compliance' && <ComplianceTab />}
      {tab === 'validation' && <ValidationTab />}
    </div>
  );
}
