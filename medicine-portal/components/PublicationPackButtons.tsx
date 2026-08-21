'use client';

// 2026-08-21: POST /publish/certificate (PDF, EU AI Act Art.9 cert +
// BibTeX + methods paragraph) and POST /publish/bibtex existed, tested,
// real (~2KB valid PDF confirmed live), zero UI anywhere -- every page
// that already shows a certificate's immutable_hash (discover, library,
// reports, screen) had no way to actually get a citable artifact out of
// it. Same blob+ObjectURL download pattern as library/page.tsx's
// handleExport.

import { useState } from 'react';
import { FileDown, Quote, Loader2, Check } from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';

interface PublicationPackButtonsProps {
  certificateHash: string;
  computationType: string;
  resultSummary?: string;
}

const btnStyle: React.CSSProperties = {
  display: 'flex', alignItems: 'center', gap: '0.25rem',
  fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)',
  border: '1px solid var(--border)', background: 'none',
  padding: '0.15rem 0.5rem', borderRadius: '4px', cursor: 'pointer',
};

export function PublicationPackButtons({ certificateHash, computationType, resultSummary }: PublicationPackButtonsProps) {
  const [pdfLoading, setPdfLoading] = useState(false);
  const [bibtexLoading, setBibtexLoading] = useState(false);
  const [bibtexCopied, setBibtexCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function downloadPdf() {
    setPdfLoading(true); setError(null);
    try {
      const r = await apiClient.post(
        '/publish/certificate',
        { certificate_hash: certificateHash, computation_type: computationType, result_summary: resultSummary },
        { responseType: 'blob' },
      );
      const url = URL.createObjectURL(r.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aqoe_cert_${certificateHash.replace(/[^a-zA-Z0-9]/g, '').slice(0, 12)}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(extractApiError(err, 'не вдалось згенерувати PDF'));
    } finally {
      setPdfLoading(false);
    }
  }

  async function copyBibtex() {
    setBibtexLoading(true); setError(null); setBibtexCopied(false);
    try {
      const r = await apiClient.post('/publish/bibtex', {
        certificate_hash: certificateHash,
        computation_type: computationType,
      });
      await navigator.clipboard.writeText(r.data.bibtex);
      setBibtexCopied(true);
    } catch (err: unknown) {
      setError(extractApiError(err, 'не вдалось згенерувати BibTeX'));
    } finally {
      setBibtexLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
      <button onClick={downloadPdf} disabled={pdfLoading} style={{ ...btnStyle, opacity: pdfLoading ? 0.5 : 1 }} title="Завантажити PDF-сертифікат для публікації">
        {pdfLoading ? <Loader2 size={11} /> : <FileDown size={11} />} PDF
      </button>
      <button onClick={copyBibtex} disabled={bibtexLoading} style={{ ...btnStyle, opacity: bibtexLoading ? 0.5 : 1 }} title="Скопіювати BibTeX-цитату">
        {bibtexLoading ? <Loader2 size={11} /> : bibtexCopied ? <Check size={11} style={{ color: 'var(--mint)' }} /> : <Quote size={11} />} BibTeX
      </button>
      {error && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--red)' }}>{error}</span>}
    </div>
  );
}
