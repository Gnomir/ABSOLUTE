'use client';

import { useState } from 'react';
import {
  Award, CheckCircle2, ChevronDown, ChevronUp, Download, FileCheck2,
  Loader2, ShieldCheck, X,
} from 'lucide-react';
import apiClient from '@/lib/api-client';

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

export default function ReportsPage() {
  const [systemId, setSystemId] = useState(() => `screening-${new Date().toISOString().slice(0, 10)}`);
  const [qubits, setQubits] = useState(1023);

  const [assessing, setAssessing] = useState(false);
  const [assessError, setAssessError] = useState<string | null>(null);
  const [assessment, setAssessment] = useState<AssessResult | null>(null);

  const [reportOpen, setReportOpen] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);
  const [report, setReport] = useState<ComplianceReport | null>(null);

  const [certifying, setCertifying] = useState(false);
  const [certifyError, setCertifyError] = useState<string | null>(null);
  const [certificate, setCertificate] = useState<CertifyResult | null>(null);

  async function runAssess() {
    setAssessing(true);
    setAssessError(null);
    setAssessment(null);
    setCertificate(null);
    setReport(null);
    setReportOpen(false);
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
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setAssessError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося виконати оцінку');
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

  async function runCertify() {
    if (!assessment) return;
    setCertifying(true);
    setCertifyError(null);
    setCertificate(null);
    try {
      const r = await apiClient.post('/compliance/article9/certify', {
        system_id: assessment.system_id,
        assessment_id: assessment.assessment_id,
      });
      setCertificate(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setCertifyError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося видати сертифікат');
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
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Award size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ЗВІТИ ТА СЕРТИФІКАТИ</h1>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Оцініть свою дослідницьку кампанію за EU AI Act Article 9 та отримайте сертифікат з незмінним SHA-256 підписом —
          для публікації, звітності перед інституцією чи довготривалого архіву доказів.
        </p>
      </div>

      <div style={panelStyle}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '0.75rem', marginBottom: '0.9rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>НАЗВА КАМПАНІЇ / СИСТЕМИ</div>
            <input value={systemId} onChange={e => setSystemId(e.target.value)} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>МАСШТАБ (КУБІТІВ)</div>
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
          </div>

          {assessment.compliant && !certificate && (
            <div style={panelStyle}>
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
              <button onClick={downloadCertificate} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'transparent', border: '1px solid var(--mint)', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, padding: '0.5rem 1rem', cursor: 'pointer' }}>
                <Download size={13} /> ЗАВАНТАЖИТИ JSON
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
