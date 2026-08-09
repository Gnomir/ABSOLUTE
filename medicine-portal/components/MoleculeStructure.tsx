'use client';

// 2026-08-09: closes an audit finding — RDKit's real 2D structure renderer
// (api/utils/cheminformatics.py::render_structure_2d) existed and was wired
// to exactly one backend endpoint, but no page in the whole frontend ever
// called it. Every result table across the site showed only SMILES text —
// chemists read structures, not SMILES strings; a compound table with no
// pictures is not how any real cheminformatics tool presents results.
//
// Module-level cache: many rows on the same page (a hit table, a library
// grid) often re-render the same SMILES — cache by "smiles|size" so a
// re-render or tab-switch doesn't re-fetch an image already in hand. Object
// URLs are revoked when a component unmounts (imperative cleanup in the
// effect below), not when evicted from this cache, since a cached URL may
// still be in use by another mounted instance.

import React, { useEffect, useRef, useState } from 'react';
import { FlaskConical } from 'lucide-react';
import apiClient from '@/lib/api-client';

const _cache = new Map<string, string>();

interface MoleculeStructureProps {
  smiles?: string | null;
  size?: number;
  title?: string;
}

export function MoleculeStructure({ smiles, size = 96, title }: MoleculeStructureProps) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const ownUrlRef = useRef<string | null>(null);

  useEffect(() => {
    setFailed(false);
    if (!smiles) { setUrl(null); return; }

    const key = `${smiles}|${size}`;
    const cached = _cache.get(key);
    if (cached) { setUrl(cached); return; }

    // Backend enforces width/height >= 100 (StructurePreviewRequest); a plain
    // size*2 (retina) drops below that for any thumbnail under 50px and the
    // request 422s — confirmed live (48px row thumbnail -> 96px -> rejected).
    const renderSize = Math.max(100, size * 2);
    let cancelled = false;
    apiClient.post('/pharma/library/structure/preview',
      { smiles, format: 'png', width: renderSize, height: renderSize },
      { responseType: 'blob' },
    ).then(res => {
      if (cancelled) return;
      const objUrl = URL.createObjectURL(res.data);
      _cache.set(key, objUrl);
      ownUrlRef.current = objUrl;
      setUrl(objUrl);
    }).catch(() => {
      if (!cancelled) setFailed(true);
    });

    return () => { cancelled = true; };
  }, [smiles, size]);

  useEffect(() => () => {
    // Only revoke URLs this instance itself fetched (not cache hits reused
    // elsewhere) — otherwise a second mounted row referencing the same
    // cached URL would break when the first one unmounts.
    if (ownUrlRef.current) URL.revokeObjectURL(ownUrlRef.current);
  }, []);

  const boxStyle: React.CSSProperties = {
    width: size, height: size, flexShrink: 0,
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: 'var(--bg-void)', border: '1px solid var(--border)',
    borderRadius: '0.375rem', overflow: 'hidden',
  };

  if (!smiles || failed) {
    return (
      <div style={boxStyle} title={failed ? 'Could not render structure' : 'No SMILES on record'}>
        <FlaskConical size={size * 0.3} style={{ color: 'var(--text-dim)', opacity: 0.35 }} />
      </div>
    );
  }

  if (!url) {
    return <div style={{ ...boxStyle, animation: 'pulse 1.5s ease-in-out infinite' }} />;
  }

  return (
    <div style={boxStyle}>
      {/* eslint-disable-next-line @next/next/no-img-element -- backend-rendered PNG, not a Next.js static asset */}
      <img src={url} alt={title ?? smiles} width={size} height={size} style={{ objectFit: 'contain' }} />
    </div>
  );
}
