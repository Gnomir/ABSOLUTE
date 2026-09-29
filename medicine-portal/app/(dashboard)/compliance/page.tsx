'use client';

import { useEffect, useState } from 'react';
import {
  Activity, AlertTriangle, BookOpen, CheckCircle2, ChevronRight, Code2, Dna, FileSearch,
  GitBranch, Loader2, Package, ScanSearch, ShieldAlert, ShieldCheck, Sparkles,
  Users, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';

// ─── Shared style tokens (matches app/(dashboard)/reports/page.tsx) ──────────

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.1rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-void)',
  border: '1px solid var(--border)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.78rem',
  padding: '0.5rem 0.65rem',
  outline: 'none',
  boxSizing: 'border-box',
};

const labelStyle: React.CSSProperties = { marginBottom: '0.3rem' };

// K-429 (30.09.2026): 'finance'/'logistics' removed -- api/utils/eu_ai_act.py's
// AISystemDomain enum no longer accepts them (K-412 domain purge), so selecting
// either here produced a raw 422 "Недійсний домен" from the backend. Kept in
// sync with the backend's actual valid set: ['chemistry', 'defense', 'generic',
// 'government', 'neural_architecture_search', 'pharma'].
const DOMAINS = [
  'pharma', 'defense', 'government', 'chemistry',
  'neural_architecture_search', 'generic',
];
const MODELS = ['bbb', 'pgp', 'herg', 'dili'] as const;

function Section({ label, title }: { label: string; title?: string }) {
  return <div className="section-label" style={labelStyle} title={title}>{label}</div>;
}

// K-191 (01.09.2026, terminology-honesty audit): "кубітів" here is
// A.B.S.O.L.U.T.E.'s O(1) amplitude-formula dimensionality parameter, not
// physical/simulated quantum hardware -- see CLAUDE.md and docs/roadmaps/
// ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md.
const _QUBIT_SECTION_TOOLTIP =
  "Математичний параметр розмірності O(1)-формули A.B.S.O.L.U.T.E., не фізичний кубіт.";

function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} style={{ ...inputStyle, ...(props.style || {}) }} />;
}

function TextArea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} style={{ ...inputStyle, resize: 'vertical', ...(props.style || {}) }} />;
}

function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} style={{ ...inputStyle, ...(props.style || {}) }} />;
}

function RunButton({ onClick, loading, disabled, label, icon: Icon = ScanSearch }: {
  onClick: () => void; loading: boolean; disabled?: boolean; label: string;
  icon?: React.ComponentType<{ size?: number }>;
}) {
  return (
    <button onClick={onClick} disabled={loading || disabled} style={{
      padding: '0.6rem 1.3rem', background: 'var(--mint)', border: '1px solid var(--mint)',
      color: '#FFFFFF', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
      cursor: (loading || disabled) ? 'not-allowed' : 'pointer', opacity: (loading || disabled) ? 0.55 : 1,
      display: 'flex', alignItems: 'center', gap: '0.4rem',
    }}>
      {loading ? <Loader2 size={13} /> : <Icon size={13} />} {label}
    </button>
  );
}

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.65rem 0.85rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', marginTop: '0.75rem' }}>
      <X size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.55rem 0.7rem' }}>
      <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.73rem', fontWeight: 600, color: 'var(--text-primary)', wordBreak: 'break-word' }}>{value ?? '—'}</div>
    </div>
  );
}

function Disclaimer({ text }: { text: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(217,164,6,0.06)', border: '1px solid var(--amber)', padding: '0.65rem 0.85rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', lineHeight: 1.55, marginTop: '0.75rem' }}>
      <ShieldAlert size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{text}</span>
    </div>
  );
}

function ResultShell({ children }: { children: React.ReactNode }) {
  return <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)', marginTop: '0.9rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>{children}</div>;
}

function StatusPill({ ok, okLabel, badLabel }: { ok: boolean; okLabel: string; badLabel: string }) {
  return ok
    ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700 }}><CheckCircle2 size={13} /> {okLabel}</span>
    : <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700 }}><AlertTriangle size={13} /> {badLabel}</span>;
}

// ─── Response types (matching api/routes/compliance.py exactly) ──────────────
// NB: data-provenance and human-oversight responses are camelCase in the real
// API (K-88 flagged this inconsistency vs. the rest of /compliance/*, not
// fixed) -- types below intentionally mirror that, not a typo.

interface FullPackageResult {
  assessment_id: string; system_id: string; domain: string; risk_level: string;
  overall_score: number; compliant: boolean; checks_passed: number; checks_total: number;
  gap_analysis: {
    sections: Array<{ section: string; status: 'covered' | 'partial' | 'requires_manufacturer_input'; evidence: string; gap: string }>;
    summary: { total: number; covered: number; partial: number; requires_manufacturer_input: number };
  };
  certificate: { certificate_id: string; issued_at: string; valid_until: string; compliance_standards: string[]; immutable_hash: string } | null;
  certification_note: string | null;
}

interface ChecklistItem { point: string; title: string; requires: string; field: string; status: string; clientAnswer?: unknown }

interface DataProvenanceResult {
  datasetId: string; domain: string; articleReference: string;
  items: ChecklistItem[]; summary: Record<string, number>; legalNote: string;
}

interface HumanOversightResult {
  systemId: string; domain: string; articleReference: string; involvesBiometricIdentification: boolean;
  items: ChecklistItem[]; summary: Record<string, number>; legalNote: string;
}

interface DataBiasResult {
  dataset_id: string; n_submitted: number; n_valid: number; n_invalid: number;
  invalid_smiles: string[];
  anomaly_detection: { status: string; n_analyzed: number; anomalous_count: number; anomalous_compounds: Array<{ smiles: string; anomaly_score: number }> };
  scaffold_analysis: {
    n_unique_scaffolds: number; largest_scaffold_group_fraction_pct: number;
    top_scaffold_groups: Array<{ scaffold_smiles: string; count: number; fraction_of_valid_pct: number }>;
  };
  article_reference: string; legal_note: string;
}

interface UncertaintyResult {
  smiles: string; model: string; model_available: boolean;
  point_estimate: number | null; prediction_std: number | null;
  tree_vote_agreement_pct: number | null; confidence_band: string | null; n_trees: number | null;
  error: string | null; article_reference: string; methodology_note: string;
}

interface AuditTrailResult {
  n_records_analyzed: number;
  markers: Record<string, { found: boolean; matched_keys: string[]; note: string }>;
  schema_consistent: boolean; inconsistent_record_indices: number[]; all_keys_observed: string[];
  regulation_reference: string; legal_note: string;
}

interface GenomicSanitizerResult {
  text_length: number;
  findings: Array<{ pattern_name: string; match_count: number; examples: string[]; rationale: string }>;
  total_matches: number; regulation_reference: string; legal_note: string;
}

interface RobustnessResult {
  smiles: string; model: string; model_available: boolean; smiles_valid: boolean;
  n_variants_requested: number; n_variants_generated: number; variant_smiles: string[];
  point_estimates: number[]; spread: number | null; all_predictions_identical: boolean | null;
  error: string | null; article_reference: string; methodology_note: string;
}

interface FeatureAttributionResult {
  smiles: string; model: string; model_available: boolean; smiles_valid: boolean;
  top_k_requested: number; n_bits_on: number;
  highlights: Array<{ bit_index: number; global_importance: number; atom_envs: number[][]; has_hash_collision: boolean }>;
  fingerprint_importance_total_pct: number; descriptor_importance_residual_pct: number;
  descriptor_names_not_atom_mappable: string[]; error: string | null;
  article_reference: string; methodology_note: string;
}

interface EngineConsensusResult {
  n_qubits: number; passed: boolean; global_max_divergence: number; tolerance: number;
  engines_available: Record<string, boolean>;
  per_epsilon_results: Array<{ epsilon: number; max_divergence: number; consensus_passed: boolean; engines: Array<{ engine_name: string; available: boolean; probability: number | null; error: string | null }> }>;
  article_reference: string; methodology_note: string;
}

interface PipelineDriftResult {
  filename: string; status: 'clean' | 'issues_found'; field_lookups_found: string[];
  unknown_fields: Array<{ field_name: string; detail: string }>; matched_fields: string[];
  canonical_schema: string; canonical_field_count: number; scanned_variable_names: string[]; disclaimer: string;
}

// ─── 1. Повний пакет (full-package) ───────────────────────────────────────────

function FullPackageCheck() {
  const [systemId, setSystemId] = useState(() => `dry-run-${new Date().toISOString().slice(0, 10)}`);
  const [domain, setDomain] = useState('pharma');
  const [qubits, setQubits] = useState(1023);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FullPackageResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/article9/full-package', {
        system_id: systemId.trim(), domain, qubits,
        has_logging: true, has_human_oversight: true, energy_kwh: 0.0001,
        include_ai_components: domain === 'pharma',
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося сформувати пакет'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="ID СИСТЕМИ / КАМПАНІЇ" /><TextInput value={systemId} onChange={e => setSystemId(e.target.value)} /></div>
        <div><Section label="ДОМЕН" /><Select value={domain} onChange={e => setDomain(e.target.value)}>{DOMAINS.map(d => <option key={d} value={d}>{d}</option>)}</Select></div>
        <div><Section label="КУБІТІВ" title={_QUBIT_SECTION_TOOLTIP} /><TextInput type="number" value={qubits} onChange={e => setQubits(Number(e.target.value))} /></div>
      </div>
      <RunButton onClick={run} loading={loading} disabled={!systemId.trim()} label="СФОРМУВАТИ ПОВНИЙ ПАКЕТ" icon={Package} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
            <StatusPill ok={result.compliant} okLabel="ВІДПОВІДАЄ" badLabel="НЕ ВІДПОВІДАЄ" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>ризик: {result.risk_level}</span>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem' }}>
            <Field label="ЗАГАЛЬНИЙ БАЛ" value={`${(result.overall_score * 100).toFixed(1)}%`} />
            <Field label="ПЕРЕВІРОК" value={`${result.checks_passed}/${result.checks_total}`} />
            <Field label="ANNEX IV ПОКРИТО" value={`${result.gap_analysis.summary.covered}/${result.gap_analysis.summary.total}`} />
            <Field label="ID ОЦІНКИ" value={result.assessment_id} />
          </div>
          {result.gap_analysis.sections.filter(s => s.status !== 'covered').length > 0 && (
            <div>
              <Section label="ANNEX IV — ПОТРЕБУЄ УВАГИ" />
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                {result.gap_analysis.sections.filter(s => s.status !== 'covered').map((s, i) => (
                  <div key={i} style={{ background: 'var(--bg-void)', border: '1px solid var(--amber)', padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                    <span style={{ color: 'var(--amber)', fontWeight: 700 }}>{s.section}</span> ({s.status}) — <span style={{ color: 'var(--text-dim)' }}>{s.gap}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
          {result.certificate && (
            <div style={{ background: 'var(--bg-void)', border: '1px solid var(--mint)', padding: '0.6rem 0.75rem' }}>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', fontWeight: 700, marginBottom: '0.3rem' }}>СЕРТИФІКАТ: {result.certificate.certificate_id}</div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>SHA-256: {result.certificate.immutable_hash.slice(0, 24)}… · дійсний до {new Date(result.certificate.valid_until).toLocaleDateString('uk-UA')}</div>
            </div>
          )}
          {result.certification_note && <Disclaimer text={result.certification_note} />}
        </ResultShell>
      )}
    </div>
  );
}

// ─── 2. Data Provenance (Article 10) ──────────────────────────────────────────

function DataProvenanceCheck() {
  const [datasetId, setDatasetId] = useState('screening-dataset-01');
  const [domain, setDomain] = useState('pharma');
  const [fields, setFields] = useState<Record<string, string>>({});
  const [quality, setQuality] = useState<Record<string, boolean | null>>({ quality_attestation: null, context_characteristics: null });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DataProvenanceResult | null>(null);

  const TEXT_FIELDS: Array<[string, string]> = [
    ['design_choices', 'Дизайнерські рішення (10(2)(a))'],
    ['collection_origin_and_purpose', 'Походження і мета збору (10(2)(b))'],
    ['preparation_operations', 'Операції підготовки даних (10(2)(c))'],
    ['data_assumptions', 'Припущення щодо даних (10(2)(d))'],
    ['availability_quantity_suitability', 'Доступність/обсяг/придатність (10(2)(e))'],
    ['bias_examination', 'Перевірка на упередженість (10(2)(f))'],
    ['bias_mitigation_measures', 'Заходи пом’якшення упередженості (10(2)(g))'],
    ['data_gaps_and_solutions', 'Прогалини в даних і рішення (10(2)(h))'],
  ];

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/data-provenance/check', {
        dataset_id: datasetId.trim(), domain, ...fields, ...quality,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="ID ДАТАСЕТУ" /><TextInput value={datasetId} onChange={e => setDatasetId(e.target.value)} /></div>
        <div><Section label="ДОМЕН" /><Select value={domain} onChange={e => setDomain(e.target.value)}>{DOMAINS.map(d => <option key={d} value={d}>{d}</option>)}</Select></div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.6rem', marginBottom: '0.8rem' }}>
        {TEXT_FIELDS.map(([key, label]) => (
          <div key={key}>
            <Section label={label.toUpperCase()} />
            <TextArea rows={2} value={fields[key] || ''} onChange={e => setFields(f => ({ ...f, [key]: e.target.value }))} placeholder="Опишіть реальний процес…" />
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', gap: '1.2rem', marginBottom: '0.9rem' }}>
        {(['quality_attestation', 'context_characteristics'] as const).map(k => (
          <label key={k} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={quality[k] === true} onChange={e => setQuality(q => ({ ...q, [k]: e.target.checked }))} />
            {k === 'quality_attestation' ? 'Атестація якості (10(3))' : 'Контекстні характеристики (10(4))'}
          </label>
        ))}
      </div>
      <RunButton onClick={run} loading={loading} disabled={!datasetId.trim()} label="ПЕРЕВІРИТИ ПОХОДЖЕННЯ ДАНИХ" icon={FileSearch} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            {Object.entries(result.summary).map(([k, v]) => (
              <span key={k} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', border: '1px solid var(--border)', padding: '0.2rem 0.5rem' }}>{k}: {v}</span>
            ))}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            {result.items.map(it => (
              <div key={it.point} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'var(--bg-void)', border: `1px solid ${it.status === 'documented' ? 'var(--border)' : 'var(--amber)'}`, padding: '0.5rem 0.65rem' }}>
                {it.status === 'documented' ? <CheckCircle2 size={12} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} /> : <AlertTriangle size={12} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.1rem' }} />}
                <div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', fontWeight: 700, color: 'var(--text-primary)' }}>{it.point} — {it.title}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{it.status}</div>
                </div>
              </div>
            ))}
          </div>
          <Disclaimer text={result.legalNote} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 3. Human Oversight (Article 14) ──────────────────────────────────────────

function HumanOversightCheck() {
  const [systemId, setSystemId] = useState(() => `dry-run-${new Date().toISOString().slice(0, 10)}`);
  const [domain, setDomain] = useState('pharma');
  const [biometric, setBiometric] = useState(false);
  const [fields, setFields] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<HumanOversightResult | null>(null);

  const TEXT_FIELDS: Array<[string, string]> = [
    ['monitoring_and_anomaly_detection', 'Моніторинг та виявлення аномалій (14(4)(a))'],
    ['automation_bias_awareness', 'Обізнаність про автоматизаційне упередження (14(4)(b))'],
    ['output_interpretation_capability', 'Здатність інтерпретувати вивід (14(4)(c))'],
    ['override_mechanism', 'Механізм перевизначення рішення (14(4)(d))'],
    ['stop_mechanism', 'Механізм зупинки (14(4)(e))'],
    ['two_person_biometric_verification', 'Дві особи для біометричної верифікації (14(5))'],
  ];

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/human-oversight/check', {
        system_id: systemId.trim(), domain, involves_biometric_identification: biometric, ...fields,
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="ID СИСТЕМИ" /><TextInput value={systemId} onChange={e => setSystemId(e.target.value)} /></div>
        <div><Section label="ДОМЕН" /><Select value={domain} onChange={e => setDomain(e.target.value)}>{DOMAINS.map(d => <option key={d} value={d}>{d}</option>)}</Select></div>
        <div>
          <Section label="БІОМЕТРИЧНА ІДЕНТИФІКАЦІЯ" />
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer', height: '2.1rem' }}>
            <input type="checkbox" checked={biometric} onChange={e => setBiometric(e.target.checked)} /> так, стосується
          </label>
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.6rem', marginBottom: '0.9rem' }}>
        {TEXT_FIELDS.map(([key, label]) => (
          <div key={key}>
            <Section label={label.toUpperCase()} />
            <TextArea rows={2} value={fields[key] || ''} onChange={e => setFields(f => ({ ...f, [key]: e.target.value }))} placeholder="Опишіть реальний механізм…" />
          </div>
        ))}
      </div>
      <RunButton onClick={run} loading={loading} disabled={!systemId.trim()} label="ПЕРЕВІРИТИ ГОТОВНІСТЬ НАГЛЯДУ" icon={Users} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            {Object.entries(result.summary).map(([k, v]) => (
              <span key={k} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', border: '1px solid var(--border)', padding: '0.2rem 0.5rem' }}>{k}: {v}</span>
            ))}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            {result.items.map(it => (
              <div key={it.point} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'var(--bg-void)', border: `1px solid ${it.status === 'documented' ? 'var(--border)' : it.status === 'not_applicable' ? 'var(--border)' : 'var(--amber)'}`, padding: '0.5rem 0.65rem' }}>
                {it.status === 'documented' ? <CheckCircle2 size={12} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} /> : it.status === 'not_applicable' ? <span style={{ color: 'var(--text-dim)', fontSize: '0.6rem', flexShrink: 0 }}>—</span> : <AlertTriangle size={12} style={{ color: 'var(--amber)', flexShrink: 0, marginTop: '0.1rem' }} />}
                <div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', fontWeight: 700, color: 'var(--text-primary)' }}>{it.point} — {it.title}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{it.status}</div>
                </div>
              </div>
            ))}
          </div>
          <Disclaimer text={result.legalNote} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 4. Data Bias / Structural Imbalance (Article 10(2)(f)) ──────────────────

function DataBiasCheck() {
  const [datasetId, setDatasetId] = useState('screening-dataset-01');
  const [smilesText, setSmilesText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DataBiasResult | null>(null);

  async function run() {
    const smiles = smilesText.split('\n').map(s => s.trim()).filter(Boolean);
    if (smiles.length === 0) { setError('Додайте хоча б один SMILES (по одному на рядок)'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/data-bias/check', { dataset_id: datasetId.trim(), smiles });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ marginBottom: '0.7rem' }}><Section label="ID ДАТАСЕТУ" /><TextInput value={datasetId} onChange={e => setDatasetId(e.target.value)} style={{ maxWidth: '320px' }} /></div>
      <div style={{ marginBottom: '0.9rem' }}>
        <Section label="SMILES (по одному на рядок, до 10 000)" />
        <TextArea rows={6} value={smilesText} onChange={e => setSmilesText(e.target.value)} placeholder={'CC(C)Cc1ccc(cc1)C(C)C(=O)O\nCC(=O)Nc1ccc(O)cc1'} />
      </div>
      <RunButton onClick={run} loading={loading} label="ПЕРЕВІРИТИ СТРУКТУРНИЙ ДИСБАЛАНС" icon={ScanSearch} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem' }}>
            <Field label="ПОДАНО" value={result.n_submitted} />
            <Field label="ВАЛІДНИХ" value={result.n_valid} />
            <Field label="НЕВАЛІДНИХ" value={result.n_invalid} />
            <Field label="АНОМАЛІЙ" value={result.anomaly_detection.status === 'analyzed' ? result.anomaly_detection.anomalous_count : 'недостатньо даних'} />
            <Field label="УНІКАЛЬНИХ КАРКАСІВ" value={result.scaffold_analysis.n_unique_scaffolds} />
            <Field label="НАЙБІЛЬША ГРУПА" value={`${result.scaffold_analysis.largest_scaffold_group_fraction_pct}%`} />
          </div>
          {result.scaffold_analysis.top_scaffold_groups.length > 0 && (
            <div>
              <Section label="НАЙЧАСТІШІ КАРКАСИ" />
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                {result.scaffold_analysis.top_scaffold_groups.slice(0, 5).map((s, i) => (
                  <div key={i} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', background: 'var(--bg-void)', padding: '0.3rem 0.5rem', border: '1px solid var(--border)' }}>
                    <span style={{ wordBreak: 'break-all' }}>{s.scaffold_smiles || '(без каркасу)'}</span><span style={{ color: 'var(--text-dim)' }}>×{s.count} ({s.fraction_of_valid_pct}%)</span>
                  </div>
                ))}
              </div>
            </div>
          )}
          {result.invalid_smiles.length > 0 && (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>Невалідні: {result.invalid_smiles.join(', ')}</div>
          )}
          <Disclaimer text={result.legal_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 5. Uncertainty Quantification (Article 15) ───────────────────────────────

function UncertaintyCheck() {
  const [smiles, setSmiles] = useState('CC(C)Cc1ccc(cc1)C(C)C(=O)O');
  const [model, setModel] = useState<typeof MODELS[number]>('bbb');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<UncertaintyResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/uncertainty-quantification/check', { smiles: smiles.trim(), model });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="SMILES" /><TextInput value={smiles} onChange={e => setSmiles(e.target.value)} /></div>
        <div><Section label="ADMET-МОДЕЛЬ" /><Select value={model} onChange={e => setModel(e.target.value as typeof MODELS[number])}>{MODELS.map(m => <option key={m} value={m}>{m.toUpperCase()}</option>)}</Select></div>
      </div>
      <RunButton onClick={run} loading={loading} disabled={!smiles.trim()} label="ОЦІНИТИ НЕВИЗНАЧЕНІСТЬ" icon={Activity} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          {result.model_available ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.5rem' }}>
              <Field label="ТОЧКОВА ОЦІНКА" value={result.point_estimate?.toFixed(4)} />
              <Field label="STD ДЕРЕВ" value={result.prediction_std?.toFixed(4)} />
              <Field label="УЗГОДЖЕНІСТЬ ГОЛОСІВ" value={result.tree_vote_agreement_pct != null ? `${result.tree_vote_agreement_pct.toFixed(1)}%` : '—'} />
              <Field label="ДІАПАЗОН ВПЕВНЕНОСТІ" value={result.confidence_band} />
              <Field label="ДЕРЕВ У АНСАМБЛІ" value={result.n_trees} />
            </div>
          ) : <ErrBox msg={result.error || 'Модель недоступна'} />}
          <Disclaimer text={result.methodology_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 6. Audit Trail / ALCOA+ (21 CFR Part 11) ─────────────────────────────────

function AuditTrailCheck() {
  const [recordsText, setRecordsText] = useState(
    '[\n  {"timestamp": "2026-08-23T10:00:00Z", "user_id": "researcher1", "action": "screen_submitted", "record_id": "r-001"}\n]'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AuditTrailResult | null>(null);

  async function run() {
    let sample_records: unknown;
    try { sample_records = JSON.parse(recordsText); }
    catch { setError('Невалідний JSON — очікується масив об’єктів'); return; }
    if (!Array.isArray(sample_records)) { setError('Очікується JSON-масив записів'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/audit-trail/check', { sample_records });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ marginBottom: '0.9rem' }}>
        <Section label="СЕМПЛ ФОРМАТУ ЛОГІВ (JSON-масив, НЕ реальні production-дані)" />
        <TextArea rows={8} value={recordsText} onChange={e => setRecordsText(e.target.value)} style={{ fontSize: '0.7rem' }} />
      </div>
      <RunButton onClick={run} loading={loading} label="ПЕРЕВІРИТИ СТРУКТУРУ АУДИТОРСЬКОГО СЛІДУ" icon={FileSearch} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
            <Field label="ЗАПИСІВ ПРОАНАЛІЗОВАНО" value={result.n_records_analyzed} />
            <Field label="СХЕМА УЗГОДЖЕНА" value={result.schema_consistent ? 'так' : 'ні'} />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '0.4rem' }}>
            {Object.entries(result.markers).map(([name, m]) => (
              <div key={name} style={{ background: 'var(--bg-void)', border: `1px solid ${m.found ? 'var(--border)' : 'var(--amber)'}`, padding: '0.5rem 0.65rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.2rem' }}>
                  {m.found ? <CheckCircle2 size={12} style={{ color: 'var(--mint)' }} /> : <AlertTriangle size={12} style={{ color: 'var(--amber)' }} />}
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', fontWeight: 700, color: 'var(--text-primary)' }}>{name}</span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.57rem', color: 'var(--text-dim)' }}>{m.note}</div>
              </div>
            ))}
          </div>
          <Disclaimer text={result.legal_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 7. Genomic/Clinical Data Sanitizer (GDPR Art. 9) ─────────────────────────

function GenomicSanitizerCheck() {
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GenomicSanitizerResult | null>(null);

  async function run() {
    if (!text.trim()) { setError('Вставте семпл тексту для перевірки'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/genomic-sanitizer/check', { text });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ marginBottom: '0.9rem' }}>
        <Section label="СЕМПЛ ГЕНОМНОГО/КЛІНІЧНОГО ТЕКСТУ (НЕ реальні дані пацієнтів)" />
        <TextArea rows={6} value={text} onChange={e => setText(e.target.value)} placeholder=">seq1_John_Doe_DOB_1980-01-01…" />
      </div>
      <RunButton onClick={run} loading={loading} disabled={!text.trim()} label="СКАНУВАТИ НА ЗАЛИШКОВІ ІДЕНТИФІКАТОРИ" icon={Dna} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <Field label="ДОВЖИНА ТЕКСТУ" value={result.text_length} />
            <Field label="ЗНАЙДЕНО ЗБІГІВ" value={result.total_matches} />
          </div>
          {result.findings.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
              {result.findings.map((f, i) => (
                <div key={i} style={{ background: 'var(--bg-void)', border: '1px solid var(--amber)', padding: '0.5rem 0.65rem' }}>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', fontWeight: 700, color: 'var(--amber)' }}>{f.pattern_name} — ×{f.match_count}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', margin: '0.2rem 0' }}>{f.rationale}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-secondary)' }}>{f.examples.join(', ')}</div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
              <CheckCircle2 size={13} /> Жодного відомого патерну не знайдено
            </div>
          )}
          <Disclaimer text={result.legal_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 8. Representation Robustness (Article 15) ────────────────────────────────

function RobustnessCheck() {
  const [smiles, setSmiles] = useState('CC(C)Cc1ccc(cc1)C(C)C(=O)O');
  const [model, setModel] = useState<typeof MODELS[number]>('bbb');
  const [nVariants, setNVariants] = useState(10);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RobustnessResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/representation-robustness/check', { smiles: smiles.trim(), model, n_variants: nVariants });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="SMILES" /><TextInput value={smiles} onChange={e => setSmiles(e.target.value)} /></div>
        <div><Section label="ADMET-МОДЕЛЬ" /><Select value={model} onChange={e => setModel(e.target.value as typeof MODELS[number])}>{MODELS.map(m => <option key={m} value={m}>{m.toUpperCase()}</option>)}</Select></div>
        <div><Section label="ВАРІАНТІВ (1–50)" /><TextInput type="number" value={nVariants} onChange={e => setNVariants(Number(e.target.value))} /></div>
      </div>
      <RunButton onClick={run} loading={loading} disabled={!smiles.trim()} label="ПЕРЕВІРИТИ ІНВАРІАНТНІСТЬ" icon={GitBranch} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          {result.model_available && result.smiles_valid ? (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.5rem' }}>
                <Field label="ВАРІАНТІВ ЗГЕНЕРОВАНО" value={`${result.n_variants_generated}/${result.n_variants_requested}`} />
                <Field label="РОЗКИД ПРОГНОЗІВ" value={result.spread != null ? result.spread.toFixed(5) : '—'} />
                <Field label="ВСІ ПРОГНОЗИ ІДЕНТИЧНІ" value={result.all_predictions_identical ? 'так' : 'ні'} />
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', wordBreak: 'break-all' }}>
                Оцінки: {result.point_estimates.map(p => p.toFixed(4)).join(', ')}
              </div>
            </>
          ) : <ErrBox msg={result.error || 'Модель або SMILES недоступні'} />}
          <Disclaimer text={result.methodology_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 9. Feature Attribution / XAI (Article 15/13) ─────────────────────────────

function FeatureAttributionCheck() {
  const [smiles, setSmiles] = useState('CC(C)Cc1ccc(cc1)C(C)C(=O)O');
  const [model, setModel] = useState<typeof MODELS[number]>('bbb');
  const [topK, setTopK] = useState(10);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FeatureAttributionResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/feature-attribution/check', { smiles: smiles.trim(), model, top_k: topK });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr', gap: '0.7rem', marginBottom: '0.8rem' }}>
        <div><Section label="SMILES" /><TextInput value={smiles} onChange={e => setSmiles(e.target.value)} /></div>
        <div><Section label="ADMET-МОДЕЛЬ" /><Select value={model} onChange={e => setModel(e.target.value as typeof MODELS[number])}>{MODELS.map(m => <option key={m} value={m}>{m.toUpperCase()}</option>)}</Select></div>
        <div><Section label="TOP-K (1–50)" /><TextInput type="number" value={topK} onChange={e => setTopK(Number(e.target.value))} /></div>
      </div>
      <RunButton onClick={run} loading={loading} disabled={!smiles.trim()} label="ПОБУДУВАТИ КАРТУ ВАЖЛИВОСТІ" icon={Sparkles} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          {result.model_available && result.smiles_valid ? (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.5rem' }}>
                <Field label="БІТІВ УВІМКНЕНО" value={result.n_bits_on} />
                <Field label="% ВАЖЛИВОСТІ ВІД ВІДБИТКА" value={`${result.fingerprint_importance_total_pct.toFixed(1)}%`} />
                <Field label="% ЗАЛИШКУ (НЕ АТОМАРНО)" value={`${result.descriptor_importance_residual_pct.toFixed(1)}%`} />
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                {result.highlights.slice(0, 10).map(h => (
                  <div key={h.bit_index} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.35rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>біт {h.bit_index} · атомних оточень: {h.atom_envs.length}{h.has_hash_collision ? ' · ⚠ колізія хешу' : ''}</span>
                    <span style={{ color: 'var(--cyan)' }}>{(h.global_importance * 100).toFixed(2)}%</span>
                  </div>
                ))}
              </div>
              {result.descriptor_names_not_atom_mappable.length > 0 && (
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                  Не атомарні дескриптори: {result.descriptor_names_not_atom_mappable.join(', ')}
                </div>
              )}
            </>
          ) : <ErrBox msg={result.error || 'Модель або SMILES недоступні'} />}
          <Disclaimer text={result.methodology_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 10. Cross-Engine Consensus (Article 15) ──────────────────────────────────

function EngineConsensusCheck() {
  const [nQubits, setNQubits] = useState(1023);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EngineConsensusResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/engine-consensus/check', { n_qubits: nQubits });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати перевірку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ marginBottom: '0.8rem', maxWidth: '260px' }}><Section label="МАСШТАБ ВАШОГО СКРИНІНГУ (КУБІТІВ)" title={_QUBIT_SECTION_TOOLTIP} /><TextInput type="number" value={nQubits} onChange={e => setNQubits(Number(e.target.value))} /></div>
      <RunButton onClick={run} loading={loading} label="ПЕРЕВІРИТИ КОНСЕНСУС РУШІЇВ" icon={ShieldCheck} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            <StatusPill ok={result.passed} okLabel="КОНСЕНСУС ДОСЯГНУТО" badLabel="РОЗХОДЖЕННЯ ВИЯВЛЕНО" />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>макс. розходження: {result.global_max_divergence.toExponential(3)} (допуск {result.tolerance.toExponential(0)})</span>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {Object.entries(result.engines_available).map(([name, avail]) => (
              <span key={name} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: avail ? 'var(--mint)' : 'var(--text-dim)', border: `1px solid ${avail ? 'var(--mint)' : 'var(--border)'}`, padding: '0.2rem 0.5rem' }}>{name}: {avail ? 'доступний' : 'недоступний'}</span>
            ))}
          </div>
          <Disclaimer text={result.methodology_note} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── 11. Pipeline Drift Scan (integration contract) ───────────────────────────

function PipelineDriftCheck() {
  const [sourceCode, setSourceCode] = useState('for hit in results:\n    name = hit.get("compound_name")\n    score = hit.get("score")\n');
  const [filename, setFilename] = useState('client_pipeline.py');
  const [varNames, setVarNames] = useState('hit, item, h');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PipelineDriftResult | null>(null);

  async function run() {
    if (!sourceCode.trim()) { setError('Вставте код пайплайну'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/compliance/pipeline-drift/scan', {
        source_code: sourceCode, filename,
        hit_variable_names: varNames.split(',').map(s => s.trim()).filter(Boolean),
      });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати сканування'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.7rem', marginBottom: '0.7rem' }}>
        <div><Section label="ІМ'Я ФАЙЛУ" /><TextInput value={filename} onChange={e => setFilename(e.target.value)} /></div>
        <div><Section label="ЗМІННІ, ЩО ТРИМАЮТЬ HIT (через кому)" /><TextInput value={varNames} onChange={e => setVarNames(e.target.value)} /></div>
      </div>
      <div style={{ marginBottom: '0.9rem' }}>
        <Section label="ВИХІДНИЙ КОД ПАЙПЛАЙНУ (лише сканується як текст, ніколи не виконується)" />
        <TextArea rows={8} value={sourceCode} onChange={e => setSourceCode(e.target.value)} style={{ fontSize: '0.7rem' }} />
      </div>
      <RunButton onClick={run} loading={loading} disabled={!sourceCode.trim()} label="СКАНУВАТИ НА DRIFT" icon={Code2} />
      {error && <ErrBox msg={error} />}
      {result && (
        <ResultShell>
          <StatusPill ok={result.status === 'clean'} okLabel="СХЕМА ЧИСТА" badLabel="ЗНАЙДЕНО НЕВІДОМІ ПОЛЯ" />
          <div style={{ display: 'flex', gap: '0.6rem' }}>
            <Field label="ЗБІГІВ ПОЛІВ" value={result.field_lookups_found.length} />
            <Field label="ВІДПОВІДАЮТЬ СХЕМІ" value={`${result.matched_fields.length}/${result.canonical_field_count}`} />
          </div>
          {result.unknown_fields.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
              {result.unknown_fields.map((f, i) => (
                <div key={i} style={{ background: 'var(--bg-void)', border: '1px solid var(--amber)', padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                  <span style={{ color: 'var(--amber)', fontWeight: 700 }}>{f.field_name}</span> — <span style={{ color: 'var(--text-dim)' }}>{f.detail}</span>
                </div>
              ))}
            </div>
          )}
          <Disclaimer text={result.disclaimer} />
        </ResultShell>
      )}
    </div>
  );
}

// ─── Reference: GET /compliance/standards + /compliance/domains ──────────────
// Static reference metadata (which EU AI Act standards/articles this
// platform's checks cover, and how AI-system domains are classified by
// risk) had zero UI anywhere — a client had no page to answer "what do you
// actually support" without reading API docs (K-238 audit finding).

interface ComplianceStandard {
  id: string;
  name: string;
  mandatory_for: string[];
  note?: string;
}

interface ComplianceDomain {
  domain: string;
  risk_level: string;
}

function ReferenceCheck() {
  const [standards, setStandards] = useState<ComplianceStandard[] | null>(null);
  const [domains, setDomains] = useState<ComplianceDomain[] | null>(null);
  const [riskLevels, setRiskLevels] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiClient.get('/compliance/standards'),
      apiClient.get('/compliance/domains'),
    ]).then(([s, d]) => {
      setStandards(s.data.standards ?? []);
      setDomains(d.data.domains ?? []);
      setRiskLevels(d.data.risk_levels ?? null);
    }).catch(err => setError(extractApiError(err, 'Не вдалося завантажити довідник')));
  }, []);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
      {error && <ErrBox msg={error} />}

      <div style={panelStyle}>
        <Section label="ПІДТРИМУВАНІ СТАНДАРТИ" />
        {!standards ? <Loader2 size={14} /> : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.5rem' }}>
            {standards.map(s => (
              <div key={s.id} style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.7rem' }}>
                <ShieldCheck size={13} style={{ color: 'var(--mint)', flexShrink: 0, marginTop: '0.1rem' }} />
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                  <div style={{ color: 'var(--text-primary)', fontWeight: 700 }}>{s.name}</div>
                  {s.mandatory_for.length > 0 && (
                    <div style={{ color: 'var(--text-dim)', marginTop: '0.15rem' }}>Обов&apos;язково для: {s.mandatory_for.join(', ')}</div>
                  )}
                  {s.note && <div style={{ color: 'var(--amber)', marginTop: '0.15rem' }}>{s.note}</div>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={panelStyle}>
        <Section label="КЛАСИФІКАЦІЯ ДОМЕНІВ ЗА РИЗИКОМ" />
        {!domains ? <Loader2 size={14} /> : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.5rem' }}>
            {domains.map(d => (
              <div key={d.domain} style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                <span style={{ color: 'var(--text-primary)', fontWeight: 700, flex: 1 }}>{d.domain}</span>
                <span style={{ color: d.risk_level === 'high' ? 'var(--red)' : d.risk_level === 'limited' ? 'var(--amber)' : 'var(--mint)' }}>
                  {d.risk_level.toUpperCase()}
                </span>
              </div>
            ))}
          </div>
        )}
        {riskLevels && (
          <div style={{ marginTop: '0.6rem', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
            {Object.entries(riskLevels).map(([level, desc]) => (
              <div key={level} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                <span style={{ fontWeight: 700, textTransform: 'uppercase' }}>{level}</span>: {desc}
              </div>
            ))}
          </div>
        )}
      </div>

      <Disclaimer text="Цей довідник — фактологічна довідка про підтримані ЄС-стандарти й класифікацію доменів, не юридична консультація й не гарантія офіційної сертифікації." />
    </div>
  );
}

// ─── Page shell: 12 checks grouped into categories ────────────────────────────

type CheckId =
  | 'full-package' | 'data-provenance' | 'human-oversight' | 'data-bias'
  | 'genomic-sanitizer' | 'uncertainty' | 'robustness' | 'feature-attribution'
  | 'engine-consensus' | 'audit-trail' | 'pipeline-drift' | 'reference';

const CHECKS: Array<{ group: string; items: Array<{ id: CheckId; label: string; icon: React.ComponentType<{ size?: number }> }> }> = [
  { group: 'ДОВІДНИК', items: [
    { id: 'reference', label: 'Стандарти та класифікація доменів', icon: BookOpen },
  ] },
  { group: 'ПАКЕТ', items: [
    { id: 'full-package', label: 'Повний пакет (Article 9 + Annex IV/V)', icon: Package },
  ] },
  { group: 'ДАНІ ТА ПОХОДЖЕННЯ', items: [
    { id: 'data-provenance', label: 'Походження даних (Article 10)', icon: FileSearch },
    { id: 'data-bias', label: 'Структурний дисбаланс (Article 10(2)(f))', icon: ScanSearch },
    { id: 'genomic-sanitizer', label: 'Санітайзер геномних даних (GDPR Art. 9)', icon: Dna },
  ] },
  { group: 'ЛЮДСЬКИЙ НАГЛЯД', items: [
    { id: 'human-oversight', label: 'Готовність нагляду (Article 14)', icon: Users },
  ] },
  { group: 'ТОЧНІСТЬ ТА СТІЙКІСТЬ', items: [
    { id: 'uncertainty', label: 'Кількісна невизначеність (Article 15)', icon: Activity },
    { id: 'robustness', label: 'Стійкість репрезентації (Article 15)', icon: GitBranch },
    { id: 'feature-attribution', label: 'Карта важливості ознак / XAI (Article 15/13)', icon: Sparkles },
    { id: 'engine-consensus', label: 'Консенсус обчислювальних рушіїв (Article 15)', icon: ShieldCheck },
  ] },
  { group: 'АУДИТОРСЬКИЙ СЛІД', items: [
    { id: 'audit-trail', label: 'ALCOA+ пре-чек (21 CFR Part 11)', icon: FileSearch },
  ] },
  { group: 'КОД ІНТЕГРАЦІЇ', items: [
    { id: 'pipeline-drift', label: 'Дрейф контракту пайплайну', icon: Code2 },
  ] },
];

const CHECK_COMPONENTS: Record<CheckId, React.ComponentType> = {
  'reference': ReferenceCheck,
  'full-package': FullPackageCheck,
  'data-provenance': DataProvenanceCheck,
  'human-oversight': HumanOversightCheck,
  'data-bias': DataBiasCheck,
  'genomic-sanitizer': GenomicSanitizerCheck,
  'uncertainty': UncertaintyCheck,
  'robustness': RobustnessCheck,
  'feature-attribution': FeatureAttributionCheck,
  'engine-consensus': EngineConsensusCheck,
  'audit-trail': AuditTrailCheck,
  'pipeline-drift': PipelineDriftCheck,
};

export default function CompliancePage() {
  const [active, setActive] = useState<CheckId>('full-package');
  const Active = CHECK_COMPONENTS[active];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <ShieldCheck size={16} style={{ color: 'var(--cyan)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>PRE-COMPLIANCE DRY RUN TOOLKIT</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="compliance-toolkit" />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          11 асистивних пре-перевірок проти реальних статей EU AI Act / GDPR / 21 CFR Part 11 — готують вас до реальної
          комісії, з наступним анкоруванням доказів у блокчейн-реєстрі. Це НЕ офіційна сертифікація і не юридична
          консультація — платформа не може і не видає таких гарантій; кожна перевірка чесно позначає свої межі.
        </p>
      </div>

      <div className="tool-sidebar-grid" style={{ display: 'grid', gridTemplateColumns: 'minmax(240px, 300px) 1fr', gap: '1rem', alignItems: 'start' }}>
        <div className="tool-sidebar-list" style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
          {CHECKS.map(({ group, items }) => (
            <div key={group} className="tool-sidebar-group">
              <div className="section-label" style={{ marginBottom: '0.35rem', fontSize: '0.55rem' }}>{group}</div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                {items.map(({ id, label, icon: Icon }) => (
                  <button key={id} onClick={() => setActive(id)} style={{
                    display: 'flex', alignItems: 'center', gap: '0.45rem', textAlign: 'left',
                    background: active === id ? 'var(--bg-panel)' : 'transparent',
                    border: `1px solid ${active === id ? 'var(--cyan)' : 'var(--border)'}`,
                    color: active === id ? 'var(--cyan)' : 'var(--text-secondary)',
                    fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: active === id ? 700 : 500,
                    padding: '0.5rem 0.6rem', cursor: 'pointer',
                  }}>
                    <Icon size={13} />
                    <span style={{ flex: 1 }}>{label}</span>
                    {active === id && <ChevronRight size={12} />}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
        <Active />
      </div>
    </div>
  );
}
