'use client';

// 2026-08-09: closes an audit finding — RDKit's real 2D structure renderer
// (api/utils/cheminformatics.py::render_structure_2d) existed and was wired
// to exactly one backend endpoint, but no page in the whole frontend ever
// called it. Every result table across the site showed only SMILES text —
// chemists read structures, not SMILES strings; a compound table with no
// pictures is not how any real cheminformatics tool presents results.
//
// 2026-08-22: switched from POST + fetch(responseType:'blob') +
// URL.createObjectURL() to a plain GET <img src>. The blob: approach left a
// bare, unshareable "blob:http://localhost:3000/..." address visible in
// DevTools/right-click-copy-image — reported live by the partner on a
// rendered Aspirin structure. The backend already had a GET query-param
// variant of this endpoint added for exactly this purpose
// (GET /pharma/library/structure/preview) — it's stateless and
// unauthenticated by design, so the browser can request it directly with no
// auth header, no manual fetch, and no object-URL lifecycle to manage. This
// also deletes the module-level cache and unmount-revoke logic below: the
// browser's own HTTP cache now does that job.

import React from 'react';
import { FlaskConical } from 'lucide-react';

interface MoleculeStructureProps {
  smiles?: string | null;
  size?: number;
  title?: string;
  /** K-263: real molecule-atom indices to highlight (e.g. a PAINS SMARTS
   * match's matched_atom_indices) -- highlights the matched substructure
   * directly on the 2D depiction instead of only a text label. */
  highlightAtoms?: number[];
}

export function MoleculeStructure({ smiles, size = 96, title, highlightAtoms }: MoleculeStructureProps) {
  const [failed, setFailed] = React.useState(false);
  const [loaded, setLoaded] = React.useState(false);
  const imgRef = React.useRef<HTMLImageElement>(null);

  React.useEffect(() => { setFailed(false); setLoaded(false); }, [smiles]);

  // Browser-cached images (e.g. after a parent re-render remounts this
  // component with the same src) decode synchronously during DOM insertion,
  // before React's onLoad listener is attached -- the 'load' event never
  // fires, so `loaded` gets stuck at false and the <img> stays opacity:0
  // forever even though it rendered correctly. Runs after every render (no
  // deps) to catch that already-complete case; a no-op once `loaded` is true.
  React.useEffect(() => {
    if (imgRef.current?.complete && imgRef.current.naturalWidth > 0) {
      setLoaded(true);
    }
  });

  const boxStyle: React.CSSProperties = {
    width: size, height: size, flexShrink: 0,
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: 'var(--bg-void)', border: '1px solid var(--border)',
    borderRadius: '0.375rem', overflow: 'hidden', position: 'relative',
  };

  if (!smiles || failed) {
    return (
      <div style={boxStyle} title={failed ? 'Не вдалося відрендерити структуру' : 'Немає SMILES у записі'}>
        <FlaskConical size={size * 0.3} style={{ color: 'var(--text-dim)', opacity: 0.35 }} />
      </div>
    );
  }

  // Backend enforces width/height >= 100 (StructurePreviewRequest); a plain
  // size*2 (retina) drops below that for any thumbnail under 50px and the
  // request 422s — confirmed live (48px row thumbnail -> 96px -> rejected).
  const renderSize = Math.max(100, size * 2);
  let src = `/api/v1/pharma/library/structure/preview?smiles=${encodeURIComponent(smiles)}`
    + `&format=png&width=${renderSize}&height=${renderSize}`;
  if (highlightAtoms && highlightAtoms.length > 0) {
    src += `&highlight_atoms=${highlightAtoms.join(',')}`;
  }

  return (
    <div style={boxStyle}>
      {!loaded && (
        <div style={{ position: 'absolute', inset: 0, animation: 'pulse 1.5s ease-in-out infinite' }} />
      )}
      {/* eslint-disable-next-line @next/next/no-img-element -- backend-rendered PNG, not a Next.js static asset */}
      <img
        ref={imgRef}
        src={src}
        alt={title ?? smiles}
        width={size}
        height={size}
        style={{ objectFit: 'contain', opacity: loaded ? 1 : 0 }}
        onLoad={() => setLoaded(true)}
        onError={() => setFailed(true)}
      />
    </div>
  );
}
