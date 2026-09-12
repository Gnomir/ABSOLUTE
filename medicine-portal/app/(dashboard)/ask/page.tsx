'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  AlertCircle, ArrowLeftRight, Atom, BarChart3, Beaker, ChevronDown, Dna, ExternalLink, FlaskConical,
  Loader2, Search,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';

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
    homo_lumo_gap_note?: string | null;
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

interface AnalyzeProfile {
  molecule: string;
  basis_set: string;
  quantum_engine: string;
  vqe: {
    ground_state_energy_hartree: number;
    ground_state_energy_ev: number;
    homo_energy_ev: number;
    lumo_energy_ev: number;
    homo_lumo_gap_ev: number;
    homo_lumo_gap_molecule_sensitive?: boolean;
    homo_lumo_gap_note?: string | null;
    n_electrons: number;
    qubits_used: number;
    iterations: number;
    converged: boolean;
  };
  electronegativity: {
    mean_en: number;
    en_difference: number;
    polarity_index: number;
    predicted_bond_type: string;
    dipole_estimate_debye: number;
  };
  ionization: {
    ip_ev: number;
    electron_affinity_ev: number;
    chemical_hardness_ev: number;
    chemical_hardness_molecule_sensitive?: boolean;
    chemical_hardness_note?: string | null;
    electronegativity_mulliken: number;
  };
  computation_time_ms: number;
  // 2026-08-11: rating from the SAME blind validation POST /pharma-chem/validate
  // runs (against 40 published-literature reference molecules) — not a fresh,
  // unverified claim. See docs/roadmaps/ROADMAP_VALIDATION_DRIVEN_TRUST_2026.md.
  validated_accuracy?: Record<string, string>;
}

interface BatchProteinHit {
  query: string;
  uniprot_id?: string;
  protein_name?: string;
  organism?: string;
  sequence_length?: number;
  plddt_score?: number;
  confidence_tier?: string;
  has_structure?: boolean;
  found: boolean;
  error?: string;
}

interface CompareResult {
  molecule_a: string;
  molecule_b: string;
  quantum_engine: string;
  comparison: {
    ground_state_energy_hartree: { a: number; b: number; delta_b_minus_a: number };
    homo_lumo_gap_ev: { a: number; b: number; delta: number; wider_gap: string; note?: string | null };
    electronegativity: { a: number; b: number; delta: number; more_polar: string };
    ionization_potential_ev: { a: number; b: number; delta: number; harder_molecule: string; note?: string | null };
    bond_type: { a: string; b: string };
    n_electrons: { a: number; b: number; more_electrons: string };
  };
  computation_time_ms: number;
  validated_accuracy?: Record<string, string>;
}

const RATING_COLOR: Record<string, string> = {
  EXCELLENT: 'var(--mint)', GOOD: 'var(--mint)', FAIR: 'var(--amber)',
  POOR: 'var(--red)', 'N/A': 'var(--text-dim)', UNVALIDATED: 'var(--text-dim)',
};

function ValidatedAccuracyNote({ accuracy }: { accuracy?: Record<string, string> }) {
  if (!accuracy) return null;
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.6rem' }}>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>
        Перевірена точність (проти 40 реальних довідникових молекул):
      </span>
      {Object.entries(accuracy).map(([prop, rating]) => (
        <span key={prop} style={{
          fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: 700,
          color: RATING_COLOR[rating] ?? 'var(--text-dim)',
          border: `1px solid ${RATING_COLOR[rating] ?? 'var(--border)'}`,
          padding: '0.1rem 0.4rem',
        }}>
          {prop.replace(/_/g, ' ')}: {rating}
        </span>
      ))}
    </div>
  );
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
  // K-222 (02.09.2026): deep-link from /help "СПРОБУВАТИ З ЦИМ ПРИКЛАДОМ" —
  // ?tab=compound|protein|compare&q=<query> pre-fills the matching field
  // instead of always landing on the hardcoded defaults.
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get('tab') as 'compound' | 'protein' | 'compare' | null) ?? 'compound';
  const initialQ = searchParams.get('q');
  const [tab, setTab] = useState<'compound' | 'protein' | 'compare'>(initialTab);

  // Compound state
  const [compoundQuery, setCompoundQuery] = useState(initialTab === 'compound' && initialQ ? initialQ : 'Ibuprofen');
  const [compoundLoading, setCompoundLoading] = useState(false);
  const [compoundResult, setCompoundResult] = useState<CompoundResult | null>(null);
  const [compoundError, setCompoundError] = useState<string | null>(null);

  // Deep-profile state — 2026-08-11: POST /pharma-chem/analyze existed on the
  // backend (full VQE + electronegativity + ionization profile, distinct
  // from lookup's condensed summary) with zero UI. Reuses the formula this
  // same tab's lookup already resolved, so it's one extra click, not a
  // second search.
  const [analyzeLoading, setAnalyzeLoading] = useState(false);
  const [analyzeResult, setAnalyzeResult] = useState<AnalyzeProfile | null>(null);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);

  // GET /pharma-chem/molecules — 24-formula curated VQE library, also had
  // zero UI. Surfaced as quick-pick chips so users know which formulas this
  // page's VQE-backed tools (lookup, analyze, compare) actually recognize
  // instead of guessing.
  const [knownMolecules, setKnownMolecules] = useState<{ formula: string; n_electrons: number }[]>([]);
  useEffect(() => {
    apiClient.get('/pharma-chem/molecules')
      .then(({ data }) => setKnownMolecules((data.molecules || []).slice(0, 12)))
      .catch(() => {});
  }, []);

  // GET /pharma-chem/stats -- real per-operation usage analytics (count, avg
  // amplitude, avg compute time, last run) from module_results, had zero UI
  // (K-238 audit finding). Fetched once on mount; the panel below is
  // collapsed by default so it doesn't compete with the actual tools.
  const [chemStats, setChemStats] = useState<{ operation: string; count: number; avg_amplitude: number; avg_compute_ms: number; last_run: string | null }[] | null>(null);
  const [chemStatsOpen, setChemStatsOpen] = useState(false);
  useEffect(() => {
    apiClient.get('/pharma-chem/stats')
      .then(({ data }) => setChemStats(data.operations ?? []))
      .catch(() => {});
  }, []);

  // Protein state — comma-separated input transparently switches lookup ->
  // batch-lookup (POST /pharma-chem/protein-batch, up to 50) so this one
  // field covers both the single-protein and batch cases.
  const [proteinQuery, setProteinQuery] = useState(initialTab === 'protein' && initialQ ? initialQ : 'insulin');
  // K-208 (02.09.2026): backend now defaults organism to "human" when this
  // is empty (an unfiltered "EGFR" query was live-verified to return the
  // Apis mellifera ortholog) -- exposed here so a researcher can override
  // it for a non-human target instead of being silently stuck with human.
  const [proteinOrganism, setProteinOrganism] = useState('');
  const [proteinLoading, setProteinLoading] = useState(false);
  const [proteinResult, setProteinResult] = useState<ProteinResult | null>(null);
  const [proteinBatchResult, setProteinBatchResult] = useState<BatchProteinHit[] | null>(null);
  const [proteinError, setProteinError] = useState<string | null>(null);

  // Compare state — 2026-08-11: POST /pharma-chem/compare existed on the
  // backend with zero UI. It needs a chemical formula (not a free-text name
  // like /pharma-chem/lookup accepts), so each side is resolved through the
  // same /pharma-chem/lookup this page's compound tab already uses, then fed
  // into /compare — lets users type names ("Aspirin", "Caffeine") instead of
  // memorizing formulas.
  const [compareA, setCompareA] = useState('Aspirin');
  const [compareB, setCompareB] = useState('Caffeine');
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);

  async function runCompoundLookup() {
    if (!compoundQuery.trim()) return;
    setCompoundLoading(true);
    setCompoundError(null);
    setCompoundResult(null);
    setAnalyzeResult(null);
    setAnalyzeError(null);
    try {
      const r = await apiClient.post('/pharma-chem/lookup', {
        molecule: compoundQuery.trim(),
        run_admet: true,
      });
      setCompoundResult(r.data);
    } catch (err: unknown) {
      setCompoundError(extractApiError(err, 'Не вдалося знайти сполуку'));
    } finally {
      setCompoundLoading(false);
    }
  }

  async function runDeepAnalyze() {
    const formula = compoundResult?.resolved.formula;
    if (!formula) return;
    setAnalyzeLoading(true);
    setAnalyzeError(null);
    setAnalyzeResult(null);
    try {
      const r = await apiClient.post('/pharma-chem/analyze', {
        molecule: { formula, smiles: compoundResult?.resolved.smiles || undefined },
      });
      setAnalyzeResult(r.data.profile);
    } catch (err: unknown) {
      setAnalyzeError(extractApiError(err, 'Не вдалося виконати поглиблений аналіз'));
    } finally {
      setAnalyzeLoading(false);
    }
  }

  async function runProteinLookup() {
    if (!proteinQuery.trim()) return;
    const names = proteinQuery.split(',').map(s => s.trim()).filter(Boolean);
    setProteinLoading(true);
    setProteinError(null);
    setProteinResult(null);
    setProteinBatchResult(null);
    try {
      const organism = proteinOrganism.trim() || undefined;
      if (names.length > 1) {
        const r = await apiClient.post('/pharma-chem/protein-batch', { proteins: names.slice(0, 50), organism });
        setProteinBatchResult(r.data.results);
      } else {
        const r = await apiClient.post('/pharma-chem/protein', { protein: proteinQuery.trim(), organism });
        setProteinResult(r.data);
      }
    } catch (err: unknown) {
      setProteinError(extractApiError(err, 'Не вдалося знайти білок'));
    } finally {
      setProteinLoading(false);
    }
  }

  async function runCompare() {
    if (!compareA.trim() || !compareB.trim()) return;
    setCompareLoading(true);
    setCompareError(null);
    setCompareResult(null);
    try {
      const [ra, rb] = await Promise.all([
        apiClient.post('/pharma-chem/lookup', { molecule: compareA.trim() }),
        apiClient.post('/pharma-chem/lookup', { molecule: compareB.trim() }),
      ]);
      const fa = (ra.data as CompoundResult).resolved.formula;
      const fb = (rb.data as CompoundResult).resolved.formula;
      if (!fa || !fb) {
        throw new Error('Не вдалося визначити хімічну формулу однієї зі сполук');
      }
      const r = await apiClient.post('/pharma-chem/compare', {
        molecule_a: { formula: fa },
        molecule_b: { formula: fb },
      });
      setCompareResult(r.data.comparison);
    } catch (err: unknown) {
      setCompareError(extractApiError(err, 'Не вдалося порівняти сполуки'));
    } finally {
      setCompareLoading(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Search size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ЗАПИТАТИ</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={`ask-${tab}`} />
          </span>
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
          { id: 'compare' as const, label: 'ПОРІВНЯТИ', icon: ArrowLeftRight },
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

      {chemStats && chemStats.length > 0 && (
        <div style={panelStyle}>
          <button
            onClick={() => setChemStatsOpen(v => !v)}
            style={{
              display: 'flex', alignItems: 'center', gap: '0.4rem', width: '100%',
              background: 'transparent', border: 'none', cursor: 'pointer', padding: 0,
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-secondary)',
            }}
          >
            <BarChart3 size={13} style={{ color: 'var(--cyan)' }} />
            МОЯ СТАТИСТИКА ВИКОРИСТАННЯ
            <ChevronDown size={12} style={{ marginLeft: 'auto', transform: chemStatsOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s' }} />
          </button>
          {chemStatsOpen && (
            <div style={{ marginTop: '0.6rem', overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)' }}>
                    {['ОПЕРАЦІЯ', 'ВИКЛИКІВ', 'СЕР. АМПЛІТУДА', 'СЕР. ЧАС (МС)', 'ОСТАННІЙ ЗАПУСК'].map(h => (
                      <th key={h} style={{ textAlign: 'left', padding: '0.35rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {chemStats.map(s => (
                    <tr key={s.operation} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                      <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-primary)' }}>{s.operation}</td>
                      <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-secondary)' }}>{s.count}</td>
                      <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-secondary)' }}>{s.avg_amplitude.toFixed(4)}</td>
                      <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-secondary)' }}>{s.avg_compute_ms.toFixed(2)}</td>
                      <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>{s.last_run ? new Date(s.last_run).toLocaleString('uk-UA') : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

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
            {knownMolecules.length > 0 && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap', marginTop: '0.65rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', textTransform: 'uppercase' }}>Відомі VQE-формули:</span>
                {knownMolecules.map(m => (
                  <button
                    key={m.formula}
                    onClick={() => setCompoundQuery(m.formula)}
                    style={{
                      padding: '0.2rem 0.5rem', background: 'transparent', border: '1px solid var(--border)',
                      color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem',
                      cursor: 'pointer',
                    }}
                  >
                    {m.formula}
                  </button>
                ))}
              </div>
            )}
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
                  {compoundResult.aqoe_computation.homo_lumo_gap_note && (
                    <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--amber)' }}>
                      ⚠ {compoundResult.aqoe_computation.homo_lumo_gap_note}
                    </div>
                  )}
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

              {!analyzeResult && (
                <button
                  onClick={runDeepAnalyze}
                  disabled={analyzeLoading || !compoundResult.resolved.formula}
                  style={{
                    padding: '0.5rem 1rem', background: 'transparent', border: '1px solid var(--border)',
                    color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
                    cursor: analyzeLoading ? 'not-allowed' : 'pointer', opacity: analyzeLoading ? 0.5 : 1,
                    display: 'flex', alignItems: 'center', gap: '0.35rem', alignSelf: 'flex-start',
                  }}
                >
                  {analyzeLoading ? <Loader2 size={12} /> : <ChevronDown size={12} />} ПОГЛИБЛЕНИЙ АНАЛІЗ (VQE + ІОНІЗАЦІЯ)
                </button>
              )}

              {analyzeError && <ErrBox msg={analyzeError} />}

              {analyzeResult && (
                <div style={panelStyle}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                    <Atom size={13} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">ПОГЛИБЛЕНИЙ ПРОФІЛЬ — {analyzeResult.molecule} ({analyzeResult.basis_set})</span>
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.6rem' }}>
                    <Field label="HOMO (еВ)" value={analyzeResult.vqe.homo_energy_ev.toFixed(3)} />
                    <Field label="LUMO (еВ)" value={analyzeResult.vqe.lumo_energy_ev.toFixed(3)} />
                    <Field label="ЕЛЕКТРОНІВ" value={analyzeResult.vqe.n_electrons} />
                    <Field label="ЗБІЖНІСТЬ VQE" value={`${analyzeResult.vqe.converged ? '✓' : '✗'} за ${analyzeResult.vqe.iterations} ітер.`} />
                    <Field label="ТИП ЗВ'ЯЗКУ" value={analyzeResult.electronegativity.predicted_bond_type} />
                    <Field label="ДИПОЛЬНИЙ МОМЕНТ" value={`${analyzeResult.electronegativity.dipole_estimate_debye.toFixed(2)} Д`} />
                    <Field label="ПОТЕНЦІАЛ ІОНІЗАЦІЇ" value={`${analyzeResult.ionization.ip_ev.toFixed(3)} еВ`} />
                    <Field label="СПОРІДНЕНІСТЬ ДО ЕЛЕКТРОНА" value={`${analyzeResult.ionization.electron_affinity_ev.toFixed(3)} еВ`} />
                    <Field label="ХІМІЧНА ТВЕРДІСТЬ" value={`${analyzeResult.ionization.chemical_hardness_ev.toFixed(3)} еВ`} />
                  </div>
                  {analyzeResult.vqe.homo_lumo_gap_note && (
                    <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                      ⚠ HOMO-LUMO зазор ({analyzeResult.vqe.homo_lumo_gap_ev.toFixed(3)} еВ): {analyzeResult.vqe.homo_lumo_gap_note}
                    </div>
                  )}
                  {analyzeResult.ionization.chemical_hardness_note && (
                    <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                      ⚠ Хімічна твердість ({analyzeResult.ionization.chemical_hardness_ev.toFixed(3)} еВ): {analyzeResult.ionization.chemical_hardness_note}
                    </div>
                  )}
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', marginTop: '0.6rem' }}>
                    Обчислено за {analyzeResult.computation_time_ms.toFixed(1)} мс · {analyzeResult.quantum_engine}
                  </div>
                  <ValidatedAccuracyNote accuracy={analyzeResult.validated_accuracy} />
                </div>
              )}
            </>
          )}
          {compoundResult && (
            <NextStepsPanel
              helpAnchor="ask-compound"
              items={[
                { text: 'Перевірити цю сполуку проти конкретної білка-мішені (скринінг + ADMET)', href: '/screen' },
                { text: 'Зберегти сполуку у власну бібліотеку', href: '/library' },
              ]}
            />
          )}
        </div>
      )}

      {tab === 'protein' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>НАЗВА, ГЕН АБО UNIPROT ID — КІЛЬКА ЧЕРЕЗ КОМУ ДЛЯ ПАКЕТНОГО ПОШУКУ (ДО 50)</div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                value={proteinQuery}
                onChange={e => setProteinQuery(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && runProteinLookup()}
                placeholder="insulin, BRCA1, P01308… або: insulin, hemoglobin, p53"
                style={{ ...inputStyle, flex: 1 }}
              />
              <input
                value={proteinOrganism}
                onChange={e => setProteinOrganism(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && runProteinLookup()}
                placeholder="організм: human (за замовч.)"
                title="За назвою гена без уточнення система шукає серед усіх видів і бере перший релевантний UniProt-запис — не обов'язково людський. За замовчуванням тут застосовується фільтр 'human'; впишіть 'mouse', 'E.coli' тощо, щоб знайти інший вид, або UniProt ID напряму для точного запису."
                style={{ ...inputStyle, width: '11rem', flexShrink: 0 }}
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

          {proteinBatchResult && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <Dna size={14} style={{ color: '#a78bfa' }} />
                <span className="section-label">ПАКЕТНИЙ ПОШУК — {proteinBatchResult.filter(r => r.found).length}/{proteinBatchResult.length} ЗНАЙДЕНО</span>
              </div>
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                      {['ЗАПИТ', 'НАЗВА БІЛКА', 'UNIPROT ID', 'ОРГАНІЗМ', 'ДОВЖИНА', 'pLDDT', 'AlphaFold'].map(h => (
                        <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {proteinBatchResult.map((r, i) => (
                      <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{r.query}</td>
                        {r.found ? (
                          <>
                            <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)' }}>{r.protein_name ?? '—'}</td>
                            <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-secondary)', fontFamily: 'monospace' }}>{r.uniprot_id ?? '—'}</td>
                            <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{r.organism ?? '—'}</td>
                            <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{r.sequence_length ? `${r.sequence_length} а.з.` : '—'}</td>
                            <td style={{ padding: '0.4rem 0.5rem', color: r.confidence_tier ? PLDDT_COLOR[r.confidence_tier] ?? 'var(--text-primary)' : 'var(--text-primary)', fontWeight: 700 }}>{r.plddt_score?.toFixed(1) ?? '—'}</td>
                            <td style={{ padding: '0.4rem 0.5rem', color: r.has_structure ? 'var(--mint)' : 'var(--text-dim)' }}>{r.has_structure ? '✓' : '—'}</td>
                          </>
                        ) : (
                          <td colSpan={6} style={{ padding: '0.4rem 0.5rem', color: 'var(--red)' }}>не знайдено{r.error ? ` — ${r.error}` : ''}</td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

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
          {(proteinResult || proteinBatchResult) && (
            <NextStepsPanel
              helpAnchor="ask-protein"
              items={[
                { text: 'Знайти сполуки-кандидати проти цієї мішені (скринінг)', href: '/screen' },
                { text: 'Дослідити згортання цього білка (VQE)', href: '/chem' },
              ]}
            />
          )}
        </div>
      )}

      {tab === 'compare' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={panelStyle}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 1fr', gap: '0.75rem', alignItems: 'end' }}>
              <div>
                <div className="section-label" style={{ marginBottom: '0.5rem' }}>СПОЛУКА A</div>
                <input value={compareA} onChange={e => setCompareA(e.target.value)} placeholder="Aspirin" style={inputStyle} />
              </div>
              <ArrowLeftRight size={16} style={{ color: 'var(--text-dim)', marginBottom: '0.6rem' }} />
              <div>
                <div className="section-label" style={{ marginBottom: '0.5rem' }}>СПОЛУКА B</div>
                <input value={compareB} onChange={e => setCompareB(e.target.value)} placeholder="Caffeine" style={inputStyle} />
              </div>
            </div>
            <button
              onClick={runCompare}
              disabled={compareLoading || !compareA.trim() || !compareB.trim()}
              style={{
                marginTop: '0.9rem', padding: '0.6rem 1.25rem', background: 'transparent', border: '1px solid var(--mint)',
                color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700,
                cursor: compareLoading ? 'not-allowed' : 'pointer', opacity: compareLoading ? 0.5 : 1,
                display: 'flex', alignItems: 'center', gap: '0.4rem',
              }}
            >
              {compareLoading ? <Loader2 size={14} /> : <ArrowLeftRight size={14} />} ПОРІВНЯТИ
            </button>
          </div>

          {compareError && <ErrBox msg={compareError} />}

          {compareResult && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <Atom size={14} style={{ color: 'var(--cyan)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  {compareResult.molecule_a} проти {compareResult.molecule_b}
                </span>
              </div>
              <div style={{ overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                  <thead>
                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                      {['ПОКАЗНИК', 'A', 'B', 'Δ (B−A)'].map(h => (
                        <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.5rem', color: 'var(--text-dim)', fontWeight: 700 }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      { label: 'ЕНЕРГІЯ ОСН. СТАНУ (Ha)', a: compareResult.comparison.ground_state_energy_hartree.a.toFixed(5), b: compareResult.comparison.ground_state_energy_hartree.b.toFixed(5), d: compareResult.comparison.ground_state_energy_hartree.delta_b_minus_a },
                      { label: 'HOMO-LUMO ЗАЗОР (еВ)', a: compareResult.comparison.homo_lumo_gap_ev.a.toFixed(3), b: compareResult.comparison.homo_lumo_gap_ev.b.toFixed(3), d: compareResult.comparison.homo_lumo_gap_ev.delta, note: `ширший у ${compareResult.comparison.homo_lumo_gap_ev.wider_gap}` },
                      { label: 'ЕЛЕКТРОНЕГАТИВНІСТЬ', a: compareResult.comparison.electronegativity.a.toFixed(3), b: compareResult.comparison.electronegativity.b.toFixed(3), d: compareResult.comparison.electronegativity.delta, note: `полярніша ${compareResult.comparison.electronegativity.more_polar}` },
                      { label: 'ПОТЕНЦІАЛ ІОНІЗАЦІЇ (еВ)', a: compareResult.comparison.ionization_potential_ev.a.toFixed(3), b: compareResult.comparison.ionization_potential_ev.b.toFixed(3), d: compareResult.comparison.ionization_potential_ev.delta, note: `твердіша ${compareResult.comparison.ionization_potential_ev.harder_molecule}` },
                      { label: 'ЕЛЕКТРОНІВ', a: compareResult.comparison.n_electrons.a, b: compareResult.comparison.n_electrons.b, d: compareResult.comparison.n_electrons.b - compareResult.comparison.n_electrons.a },
                      { label: 'ТИП ЗВ\'ЯЗКУ', a: compareResult.comparison.bond_type.a, b: compareResult.comparison.bond_type.b, d: '—' },
                    ].map(row => (
                      <tr key={row.label} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{row.label}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{row.a}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{row.b}</td>
                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--cyan)' }}>
                          {row.d}{'note' in row && row.note ? <div style={{ color: 'var(--text-dim)', fontSize: '0.56rem' }}>{row.note}</div> : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {compareResult.comparison.homo_lumo_gap_ev.note && (
                <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                  ⚠ HOMO-LUMO зазор: {compareResult.comparison.homo_lumo_gap_ev.note}
                </div>
              )}
              {compareResult.comparison.ionization_potential_ev.note && (
                <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                  ⚠ Хімічна твердість: {compareResult.comparison.ionization_potential_ev.note}
                </div>
              )}
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', marginTop: '0.6rem' }}>
                Обчислено за {compareResult.computation_time_ms.toFixed(1)} мс · {compareResult.quantum_engine}
              </div>
              <ValidatedAccuracyNote accuracy={compareResult.validated_accuracy} />
            </div>
          )}
          {compareResult && (
            <NextStepsPanel
              helpAnchor="ask-compare"
              items={[
                { text: 'Зберегти одну з цих сполук у бібліотеку', href: '/library' },
                { text: 'Перевірити обидві проти конкретної мішені (скринінг)', href: '/screen' },
              ]}
            />
          )}
        </div>
      )}
    </div>
  );
}
