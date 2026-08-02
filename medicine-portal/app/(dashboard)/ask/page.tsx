'use client';

import { useState } from 'react';
import {
  AlertCircle, Atom, Beaker, Dna, ExternalLink, FlaskConical,
  Loader2, Search,
} from 'lucide-react';
import apiClient from '@/lib/api-client';

// ─── Types (matching api/routes/pharma_chem.py response shapes exactly) ──────

interface CompoundResult {
  status: string;
  query: string;
  resolved: {
    cid: number | null;
    name: string | null;
    smiles: string | null;
    formula: string | null;
    mw: number | null;
    iupac_name: string | null;
    source: string | null;
  };
  aqoe_computation: {
    amplitude: number;
    engine: string;
    qubits: number;
    ground_state_energy_hartree: number | null;
    homo_lumo_gap_ev: number | null;
  };
  chemistry: {
    electronegativity: number | null;
    ionization_potential_ev: number | null;
    chemical_hardness_ev: number | null;
  };
  admet: {
    mw: number;
    logp_proxy: number;
    lipinski_mw_ok: boolean;
    lipinski_logp_ok: boolean;
    drug_likeness: string;
  } | null;
  computation_ms: number;
  pubchem_url: string | null;
}

interface ProteinResult {
  status: string;
  query: string;
  protein: {
    uniprot_id: string | null;
    gene_name: string | null;
    protein_name: string | null;
    organism: string | null;
    sequence_length: number | null;
    plddt_score: number | null;
    confidence_tier: string | null;
    has_structure: boolean;
    alphafold_url: string | null;
    function: string | null;
    source: string | null;
  };
  sequence_preview: string;
  function: string | null;
  go_terms: string[];
  uniprot_url: string | null;
  computation_ms: number;
}

const PLDDT_COLOR: Record<string, string> = {
  very_high: 'var(--mint)',
  confident: 'var(--cyan)',
  low: 'var(--amber)',
  very_low: 'var(--red)',
};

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
  fontSize: '0.85rem',
  padding: '0.6rem 0.875rem',
  outline: 'none',
  boxSizing: 'border-box',
};

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
      <div className="section-label" style={{ marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 600, color: 'var(--text-primary)', wordBreak: 'break-word' }}>
        {value ?? '—'}
      </div>
    </div>
  );
}

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.7rem 0.9rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
      <AlertCircle size={15} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AskPage() {
  const [tab, setTab] = useState<'compound' | 'protein'>('compound');

  // Compound state
  const [compoundQuery, setCompoundQuery] = useState('Ibuprofen');
  const [compoundLoading, setCompoundLoading] = useState(false);
  const [compoundResult, setCompoundResult] = useState<CompoundResult | null>(null);
  const [compoundError, setCompoundError] = useState<string | null>(null);

  // Protein state
  const [proteinQuery, setProteinQuery] = useState('insulin');
  const [proteinLoading, setProteinLoading] = useState(false);
  const [proteinResult, setProteinResult] = useState<ProteinResult | null>(null);
  const [proteinError, setProteinError] = useState<string | null>(null);

  async function runCompoundLookup() {
    if (!compoundQuery.trim()) return;
    setCompoundLoading(true);
    setCompoundError(null);
    setCompoundResult(null);
    try {
      const r = await apiClient.post('/pharma-chem/lookup', {
        molecule: compoundQuery.trim(),
        run_admet: true,
      });
      setCompoundResult(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setCompoundError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося знайти сполуку');
    } finally {
      setCompoundLoading(false);
    }
  }

  async function runProteinLookup() {
    if (!proteinQuery.trim()) return;
    setProteinLoading(true);
    setProteinError(null);
    setProteinResult(null);
    try {
      const r = await apiClient.post('/pharma-chem/protein', { protein: proteinQuery.trim() });
      setProteinResult(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setProteinError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося знайти білок');
    } finally {
      setProteinLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Search size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ЗАПИТАТИ</h1>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Введіть назву сполуки (Ibuprofen, Аспірин), формулу, SMILES або PubChem CID — або назву/UniProt ID білка.
          Система сама знайде дані в PubChem (115M сполук) чи AlphaFold (200M білків).
        </p>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
        {[
          { id: 'compound' as const, label: 'СПОЛУКА', icon: FlaskConical },
          { id: 'protein' as const, label: 'БІЛОК', icon: Dna },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            style={{
              padding: '0.55rem 1rem', background: 'transparent',
              border: 'none', borderBottom: tab === id ? '2px solid var(--cyan)' : '2px solid transparent',
              color: tab === id ? 'var(--cyan)' : 'var(--text-dim)',
              fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
              letterSpacing: '0.04em', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.4rem',
            }}
          >
            <Icon size={13} /> {label}
          </button>
        ))}
      </div>

      {tab === 'compound' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>НАЗВА, ФОРМУЛА, SMILES АБО CID</div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                value={compoundQuery}
                onChange={e => setCompoundQuery(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && runCompoundLookup()}
                placeholder="Ibuprofen, C13H18O2, CC(C)CC1=CC=C(C=C1)C(C)C(=O)O, 2244…"
                style={{ ...inputStyle, flex: 1 }}
              />
              <button
                onClick={runCompoundLookup}
                disabled={compoundLoading || !compoundQuery.trim()}
                style={{
                  padding: '0.6rem 1.25rem', background: 'transparent', border: '1px solid var(--mint)',
                  color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                  cursor: compoundLoading ? 'not-allowed' : 'pointer', opacity: compoundLoading ? 0.5 : 1,
                  display: 'flex', alignItems: 'center', gap: '0.4rem', whiteSpace: 'nowrap',
                }}
              >
                {compoundLoading ? <Loader2 size={14} /> : <Search size={14} />} ЗНАЙТИ
              </button>
            </div>
          </div>

          {compoundError && <ErrBox msg={compoundError} />}

          {compoundResult && (
            <>
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                  <FlaskConical size={14} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {compoundResult.resolved.name ?? compoundResult.query}
                  </span>
                  {compoundResult.resolved.iupac_name && (
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      ({compoundResult.resolved.iupac_name})
                    </span>
                  )}
                  {compoundResult.pubchem_url && (
                    <a href={compoundResult.pubchem_url} target="_blank" rel="noopener noreferrer" style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--cyan)' }}>
                      PubChem <ExternalLink size={11} />
                    </a>
                  )}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
                  <Field label="ФОРМУЛА" value={compoundResult.resolved.formula} />
                  <Field label="МОЛЕКУЛЯРНА МАСА" value={compoundResult.resolved.mw ? `${compoundResult.resolved.mw} г/моль` : null} />
                  <Field label="CID" value={compoundResult.resolved.cid} />
                  <Field label="SMILES" value={compoundResult.resolved.smiles} />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.75rem' }}>
                <div style={panelStyle}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Atom size={13} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">КВАНТОВА ХІМІЯ</span>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    <Field label="ЕНЕРГІЯ ОСНОВНОГО СТАНУ" value={compoundResult.aqoe_computation.ground_state_energy_hartree != null ? `${compoundResult.aqoe_computation.ground_state_energy_hartree.toFixed(4)} Ha` : null} />
                    <Field label="HOMO-LUMO ЗАЗОР" value={compoundResult.aqoe_computation.homo_lumo_gap_ev != null ? `${compoundResult.aqoe_computation.homo_lumo_gap_ev.toFixed(3)} еВ` : null} />
                    <Field label="ЕЛЕКТРОНЕГАТИВНІСТЬ" value={compoundResult.chemistry.electronegativity?.toFixed(3)} />
                  </div>
                </div>

                {compoundResult.admet && (
                  <div style={panelStyle}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                      <Beaker size={13} style={{ color: 'var(--amber)' }} />
                      <span className="section-label">ШВИДКА ОЦІНКА ADMET</span>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                      <Field label="LOGP (ЛІПОФІЛЬНІСТЬ)" value={compoundResult.admet.logp_proxy} />
                      <Field label="LIPINSKI (MW/LOGP)" value={`${compoundResult.admet.lipinski_mw_ok ? '✓' : '✗'} MW · ${compoundResult.admet.lipinski_logp_ok ? '✓' : '✗'} LogP`} />
                      <Field label="ЙМОВІРНІСТЬ ЛІКОПОДІБНОСТІ" value={compoundResult.admet.drug_likeness === 'likely' ? 'Висока' : 'Помірна'} />
                    </div>
                  </div>
                )}
              </div>

              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                Обчислено за {compoundResult.computation_ms.toFixed(1)} мс · {compoundResult.aqoe_computation.engine} · {compoundResult.aqoe_computation.qubits} кубітів
              </div>
            </>
          )}
        </div>
      )}

      {tab === 'protein' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>НАЗВА, ГЕН АБО UNIPROT ID</div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                value={proteinQuery}
                onChange={e => setProteinQuery(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && runProteinLookup()}
                placeholder="insulin, BRCA1, P01308…"
                style={{ ...inputStyle, flex: 1 }}
              />
              <button
                onClick={runProteinLookup}
                disabled={proteinLoading || !proteinQuery.trim()}
                style={{
                  padding: '0.6rem 1.25rem', background: 'transparent', border: '1px solid var(--mint)',
                  color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                  cursor: proteinLoading ? 'not-allowed' : 'pointer', opacity: proteinLoading ? 0.5 : 1,
                  display: 'flex', alignItems: 'center', gap: '0.4rem', whiteSpace: 'nowrap',
                }}
              >
                {proteinLoading ? <Loader2 size={14} /> : <Search size={14} />} ЗНАЙТИ
              </button>
            </div>
          </div>

          {proteinError && <ErrBox msg={proteinError} />}

          {proteinResult && (
            <>
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                  <Dna size={14} style={{ color: '#a78bfa' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                    {proteinResult.protein.protein_name ?? proteinResult.query}
                  </span>
                  {proteinResult.protein.organism && (
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>({proteinResult.protein.organism})</span>
                  )}
                  {proteinResult.uniprot_url && (
                    <a href={proteinResult.uniprot_url} target="_blank" rel="noopener noreferrer" style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--cyan)' }}>
                      UniProt <ExternalLink size={11} />
                    </a>
                  )}
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem', marginBottom: '0.75rem' }}>
                  <Field label="UNIPROT ID" value={proteinResult.protein.uniprot_id} />
                  <Field label="ГЕН" value={proteinResult.protein.gene_name} />
                  <Field label="ДОВЖИНА ПОСЛІДОВНОСТІ" value={proteinResult.protein.sequence_length ? `${proteinResult.protein.sequence_length} а.з.` : null} />
                  <div style={{ background: 'var(--bg-void)', border: `1px solid ${proteinResult.protein.confidence_tier ? PLDDT_COLOR[proteinResult.protein.confidence_tier] ?? 'var(--border)' : 'var(--border)'}`, padding: '0.6rem 0.75rem' }}>
                    <div className="section-label" style={{ marginBottom: '0.2rem' }}>pLDDT (ВПЕВНЕНІСТЬ)</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: proteinResult.protein.confidence_tier ? PLDDT_COLOR[proteinResult.protein.confidence_tier] ?? 'var(--text-primary)' : 'var(--text-primary)' }}>
                      {proteinResult.protein.plddt_score?.toFixed(1) ?? '—'}
                    </div>
                  </div>
                </div>
                {proteinResult.function && (
                  <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem', marginBottom: '0.5rem' }}>
                    <div className="section-label" style={{ marginBottom: '0.3rem' }}>ФУНКЦІЯ</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-primary)', lineHeight: 1.5 }}>{proteinResult.function}</div>
                  </div>
                )}
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
                  <div className="section-label" style={{ marginBottom: '0.3rem' }}>ПОСЛІДОВНІСТЬ (ФРАГМЕНТ)</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-secondary)', wordBreak: 'break-all' }}>{proteinResult.sequence_preview}</div>
                </div>
              </div>

              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
                Обчислено за {proteinResult.computation_ms.toFixed(1)} мс · джерело: AlphaFold DB
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
