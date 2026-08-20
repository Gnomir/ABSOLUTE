'use client';

// 2026-08-21: extracted from discover/page.tsx (K-19) and screen/page.tsx's
// CascadeTab (K-21), which had copy-pasted this markup with small drifts
// (K-21's copy silently dropped the aiComponents table). Centralizing here
// before a 3rd/4th copy (universal-cascade, library/screen) would otherwise
// exist -- one place to keep in sync with api/utils/eu_ai_act.py's real
// output shape (build_evidence_package/analyze_annex_iv_gap/
// generate_declaration_of_conformity_template).

import { FileCheck2 } from 'lucide-react';

interface AiComponent {
  componentId: string;
  heldOutAccuracy: number | null;
  heldOutRocAuc: number | null;
}

interface EvidencePackage {
  legalStatus: { isOfficialCertificate: false; note: string };
  aiComponents: AiComponent[];
}

interface AnnexIvSection {
  section: string;
  title: string;
  status: 'covered' | 'partial' | 'requires_manufacturer_input';
  evidence: string;
  gap: string | null;
}

interface AnnexIvGapAnalysis {
  annexReference: string;
  sections: AnnexIvSection[];
  summary: { total: number; covered: number; partial: number; requires_manufacturer_input: number };
}

interface DeclarationTemplate {
  annexReference: string;
  items: Record<string, { value: unknown; source: string }>;
}

interface ComplianceEvidencePanelProps {
  evidencePackage: EvidencePackage | null;
  gapAnalysis: AnnexIvGapAnalysis | null;
  declarationTemplate: DeclarationTemplate | null;
}

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

export function ComplianceEvidencePanel({ evidencePackage, gapAnalysis, declarationTemplate }: ComplianceEvidencePanelProps) {
  if (!evidencePackage) return null;

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.6rem', flexWrap: 'wrap' }}>
        <FileCheck2 size={16} style={{ color: 'var(--cyan)', flexShrink: 0 }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>
          ПАКЕТ ДОКАЗОВОСТІ ВІДПОВІДНОСТІ
        </span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--amber)', border: '1px solid var(--amber)', padding: '0.05rem 0.4rem' }}>
          не офіційний сертифікат
        </span>
      </div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', marginBottom: '0.75rem', lineHeight: 1.5 }}>
        {evidencePackage.legalStatus.note}
      </div>
      {evidencePackage.aiComponents.length > 0 && (
        <table style={{ width: '100%', borderCollapse: 'collapse', marginBottom: '0.75rem' }}>
          <tbody>
            {evidencePackage.aiComponents.map(c => (
              <tr key={c.componentId}>
                <td style={{ padding: '0.2rem 0.6rem 0.2rem 0', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{c.componentId}</td>
                <td style={{ padding: '0.2rem 0', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)' }}>
                  {c.heldOutAccuracy != null ? `accuracy=${(c.heldOutAccuracy * 100).toFixed(2)}%` : '—'}
                  {c.heldOutRocAuc != null ? ` · ROC-AUC=${c.heldOutRocAuc.toFixed(4)}` : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {gapAnalysis && (
        <div style={{ marginBottom: '0.75rem' }}>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>
            {gapAnalysis.annexReference} — {gapAnalysis.summary.covered}/{gapAnalysis.summary.total} covered,{' '}
            {gapAnalysis.summary.partial}/{gapAnalysis.summary.total} partial,{' '}
            {gapAnalysis.summary.requires_manufacturer_input}/{gapAnalysis.summary.total} потребує виробника
          </div>
          <div style={{ display: 'flex', gap: '0.25rem', flexWrap: 'wrap' }}>
            {gapAnalysis.sections.map(s => (
              <span
                key={s.section}
                title={`§${s.section} ${s.title}: ${s.evidence}${s.gap ? ' — ' + s.gap : ''}`}
                style={{
                  fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.15rem 0.4rem', cursor: 'help',
                  color: s.status === 'covered' ? 'var(--mint)' : s.status === 'partial' ? 'var(--amber)' : 'var(--text-dim)',
                  border: `1px solid ${s.status === 'covered' ? 'var(--mint)' : s.status === 'partial' ? 'var(--amber)' : 'var(--border)'}`,
                }}
              >
                §{s.section}
              </span>
            ))}
          </div>
        </div>
      )}
      {declarationTemplate && (
        <details>
          <summary style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', cursor: 'pointer' }}>
            {declarationTemplate.annexReference} — шаблон декларації
          </summary>
          <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: '0.5rem' }}>
            <tbody>
              {Object.entries(declarationTemplate.items).map(([key, item]) => (
                <tr key={key}>
                  <td style={{ padding: '0.2rem 0.6rem 0.2rem 0', verticalAlign: 'top', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>{key}</td>
                  <td style={{ padding: '0.2rem 0', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: item.value == null ? 'var(--text-dim)' : 'var(--text-primary)' }}>
                    {item.value == null ? 'заповнити виробнику' : (typeof item.value === 'string' ? item.value : JSON.stringify(item.value))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}
