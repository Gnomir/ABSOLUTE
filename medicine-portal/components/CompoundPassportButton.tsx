'use client';

// K-329 (audit/findings/K.md): bundles an already-fetched pharma_discovery.py
// DiscoveryResult (+ optionally a Universal VQE ab-initio job for the SAME
// compound) into one portable PDF via POST /publish/compound-passport.
// Sibling to PublicationPackButtons.tsx (which only holds one hash + <=200
// chars of free text) -- kept as a separate component so that already-live,
// already-tested path is never touched by this feature. Same blob+ObjectURL
// download pattern as PublicationPackButtons.downloadPdf().

import { useEffect, useState } from 'react';
import { FlaskConical, Loader2 } from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';

interface VqeJobOption {
  job_id: string;
  status: string;
  smiles: string;
}

// `unknown`, not Record<string, unknown> -- callers pass concrete,
// specifically-typed objects (LeadCompound, ReproducibilityReceipt, ...)
// from discover/page.tsx's own response types, which TypeScript won't
// structurally assign to an index-signature type. This component only
// forwards these straight into a JSON POST body; it never reads their
// fields itself, so no static shape is needed here.
interface CompoundPassportButtonProps {
  pipelineId: string;
  target: string;
  dataSource: string;
  bestCompound: unknown;
  admetBest?: unknown;
  certificate?: unknown;
  evidencePackage?: unknown;
  annexIvGapAnalysis?: unknown;
  methodologyDisclosure?: unknown;
  controlledSubstanceNotice?: unknown;
  blockchainAnchor?: unknown;
  reproducibilityReceipt?: unknown;
}

const btnStyle: React.CSSProperties = {
  display: 'flex', alignItems: 'center', gap: '0.25rem',
  fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)',
  border: '1px solid var(--border)', background: 'none',
  padding: '0.15rem 0.5rem', borderRadius: '4px', cursor: 'pointer',
};

export function CompoundPassportButton(props: CompoundPassportButtonProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [vqeJobs, setVqeJobs] = useState<VqeJobOption[]>([]);
  const [selectedVqeJobId, setSelectedVqeJobId] = useState('');

  useEffect(() => {
    let cancelled = false;
    // Optional enhancement only -- a failure here must never block the
    // core passport download, so errors are swallowed silently.
    apiClient.get('/pharma/ab-initio-vqe/jobs', { params: { limit: 20 } })
      .then((r) => {
        if (cancelled) return;
        const completed = (r.data?.jobs || []).filter(
          (j: VqeJobOption) => j.status === 'completed',
        );
        setVqeJobs(completed);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

  async function downloadPassport() {
    setLoading(true);
    setError(null);
    try {
      const body = {
        pipeline_id: props.pipelineId,
        target: props.target,
        data_source: props.dataSource,
        best_compound: props.bestCompound,
        admet_best: props.admetBest ?? undefined,
        certificate: props.certificate ?? undefined,
        evidence_package: props.evidencePackage ?? undefined,
        annex_iv_gap_analysis: props.annexIvGapAnalysis ?? undefined,
        methodology_disclosure: props.methodologyDisclosure ?? undefined,
        controlled_substance_notice: props.controlledSubstanceNotice ?? undefined,
        blockchain_anchor: props.blockchainAnchor ?? undefined,
        reproducibility_receipt: props.reproducibilityReceipt ?? undefined,
        vqe_job_id: selectedVqeJobId || undefined,
      };
      const r = await apiClient.post('/publish/compound-passport', body, { responseType: 'blob' });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aqoe_passport_${props.pipelineId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(extractApiError(err, 'не вдалось сформувати паспорт'));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
      {vqeJobs.length > 0 && (
        <select
          value={selectedVqeJobId}
          onChange={(e) => setSelectedVqeJobId(e.target.value)}
          style={{ ...btnStyle, cursor: 'pointer' }}
          title="Опційно приєднати VQE ab-initio розрахунок цієї ж сполуки"
        >
          <option value="">+ VQE (опційно)</option>
          {vqeJobs.map((j) => (
            <option key={j.job_id} value={j.job_id}>
              {j.smiles.slice(0, 20)} — {j.job_id.slice(0, 8)}
            </option>
          ))}
        </select>
      )}
      <button
        onClick={downloadPassport}
        disabled={loading}
        style={{ ...btnStyle, opacity: loading ? 0.5 : 1 }}
        title="Сформувати Паспорт довіри сполуки — один PDF з усіма доказами"
      >
        {loading ? <Loader2 size={11} /> : <FlaskConical size={11} />} Паспорт
      </button>
      {error && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--red)' }}>{error}</span>}
    </div>
  );
}
