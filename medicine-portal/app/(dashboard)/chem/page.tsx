'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import {
  Activity, Atom, Beaker, CheckCircle2, Dna, Flame, FlaskConical, GitCompareArrows, Layers, Loader2,
  Magnet, Thermometer, Waves, X, Zap,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';
import { NextStepsPanel } from '@/components/NextStepsPanel';

// ─── Types (matching api/routes/pharma.py + chemistry.py response shapes) ────

interface FoldResult {
  status: string;
  quantum_engine: string;
  sequence_length: number;
  minimum_energy_kcal_mol: number;
  structure: { alpha_helix: number; beta_sheet: number; random_coil: number };
  ramachandran_score: number;
  solvent_accessibility: number;
  thermal_stability_tm_k: number;
  ph_stability: { optimal_ph: number; stable_range_low: number; stable_range_high: number };
  ph_stability_sequence_sensitive?: boolean;
  ph_stability_note?: string | null;
  confidence: number;
  confidence_sequence_sensitive?: boolean;
  confidence_note?: string | null;
  computation_time_ms: number;
}

interface VQEResult {
  status: string;
  quantum_engine: string;
  molecule: string;
  basis_set: string;
  qubits_used: number;
  ground_state_energy_hartree: number;
  ground_state_energy_ev: number;
  iterations_to_converge: number;
  converged: boolean;
  energy_error_hartree: number;
  computation_time_ms: number;
  // K-215 (02.09.2026, audit/findings/K.md): present in the real API
  // response (POST /pharma/vqe) but never declared/rendered here -- the
  // page showed a seemingly-perfect "ЗБІЖНІСТЬ: Так" with no indication
  // this is a tabulated-reference heuristic, not ab initio chemistry.
  reference_energy_source?: string;
  methodology_notes?: string[];
}

interface ChemistryResult {
  status: string;
  operation: string;
  result: Record<string, number | string | boolean>;
  quantum_engine: string | null;
}

// ─── Universal VQE types (matching api/routes/pharma_vqe_universal.py +
// engines/universal_vqe_engine.py::VQEResult -- a DIFFERENT, real ab-initio
// pipeline from the heuristic VQEResult above; see UniversalVqeTab) ─────────

interface UniversalVQEEngineResult {
  smiles: string;
  basis_set: string;
  n_atoms: number;
  n_electrons: number;
  n_orbitals: number;
  n_qubits_used: number;
  active_space_applied: boolean;
  charge: number;
  multiplicity: number;
  hartree_fock_energy_hartree: number;
  ground_state_energy_hartree: number;
  ground_state_energy_ev: number;
  exact_ground_state_energy_hartree: number;
  exact_ground_state_energy_ev: number;
  vqe_error_hartree: number;
  converged: boolean;
  iterations: number;
  n_ansatz_parameters: number;
  ansatz: string;
  computation_time_ms: number;
  methodology_notes: string[];
  reproducibility_receipt: { receipt_hash: string; code_version: string } | null;
  // K-372 (21.09.2026, audit/findings/K.md): free byproducts of the same
  // Hartree-Fock SCF call already made for the UCCSD Hamiltonian above --
  // null for open-shell inputs (multiplicity != 1), where a closed-shell
  // HOMO/LUMO index pair is not physically meaningful.
  homo_energy_hartree: number | null;
  lumo_energy_hartree: number | null;
  homo_lumo_gap_hartree: number | null;
  homo_lumo_gap_ev: number | null;
  koopmans_ip_hartree: number | null;
  koopmans_ip_ev: number | null;
}

interface UniversalVQEJob {
  job_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  smiles: string;
  basis_set: string;
  n_qubits_used: number | null;
  ground_state_energy_hartree: number | null;
  vqe_error_hartree: number | null;
  created_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  error: string | null;
  result?: UniversalVQEEngineResult | null;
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

// 2026-08-04: was missing CH4 -- one of only 8 molecules api/routes/pharma.py's
// _REFERENCE_ENERGIES has a real (non-fallback) tabulated ground-state energy
// for, but the UI never offered it. Every other 7 were already here.
const VQE_MOLECULES = ['H2', 'LiH', 'H2O', 'BeH2', 'CH4', 'NH3', 'CO', 'N2'] as const;
const KINETICS_REACTIONS = ['CH4+O2', 'N2+H2', 'Fe+O2'] as const;
const BOND_MOLECULES = ['H2', 'CH4', 'H2O', 'NH3', 'CO2', 'N2', 'C2H4'] as const;

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.7rem 0.9rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
      <X size={15} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function Field({ label, value, title }: { label: string; value: React.ReactNode; title?: string }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }} title={title}>
      <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{value ?? '—'}</div>
    </div>
  );
}

// K-191 (01.09.2026, terminology-honesty audit): shown on hover for any
// Field whose label mentions "кубіт"/"двигун" (qubits_used/quantum_engine)
// -- these are A.B.S.O.L.U.T.E.'s own O(1) amplitude-formula parameters,
// not physical or simulated quantum hardware (see CLAUDE.md; docs/roadmaps/
// ROADMAP_MEDICINE_TERMINOLOGY_HONESTY_2026.md). JSON field names stay as-is
// (Phase 2 -- adding honest aliases is a separate, larger, non-breaking pass).
const _QUBIT_FIELD_TOOLTIP =
  "Математичний параметр розмірності O(1)-формули A.B.S.O.L.U.T.E. " +
  "(Grover-похідна аналітика), не фізичний і не симульований кубіт.";
const _ENGINE_FIELD_TOOLTIP =
  "Обчислювальний рівень, що обробив запит (Rust Native / WASM / Python) " +
  "-- назва \"quantum_engine\" історична, апаратура класична.";

// Renders exactly the three composition fractions api/routes/pharma.py's
// fold_protein returns (result.structure.{alpha_helix,beta_sheet,random_coil}) --
// no per-residue assignment or 3D coordinates exist server-side (see that
// endpoint's own docstring: "does NOT generate 3D atomic coordinates"), so
// this stays a proportional composition bar, not a structure cartoon.
function SecondaryStructureBar({ alpha, beta, coil }: { alpha: number; beta: number; coil: number }) {
  const total = alpha + beta + coil || 1;
  const segments = [
    { key: 'alpha', frac: alpha / total, color: 'var(--cyan)', label: 'α-СПІРАЛЬ' },
    { key: 'beta', frac: beta / total, color: 'var(--amber)', label: 'β-ЛИСТ' },
    { key: 'coil', frac: coil / total, color: 'var(--text-dim)', label: 'КЛУБОК' },
  ];
  let x = 0;
  return (
    <svg viewBox="0 0 100 10" preserveAspectRatio="none" style={{ width: '100%', height: '1.6rem', display: 'block' }}>
      {segments.map(s => {
        const width = s.frac * 100;
        const rect = <rect key={s.key} x={x} y={0} width={width} height={10} fill={s.color} opacity={s.frac > 0 ? 0.85 : 0} />;
        x += width;
        return rect;
      })}
    </svg>
  );
}

// pH 0-14 axis with the model's stable_range_low/high shaded, optimal_ph and
// the tested pH marked -- the only pH-related numbers fold_protein actually
// computes (api/routes/pharma.py ph_stability dict).
function PhStabilityGauge({ low, high, optimal, tested }: { low: number; high: number; optimal: number; tested: number }) {
  const toX = (ph: number) => (ph / 14) * 100;
  const inRange = tested >= low && tested <= high;
  return (
    <svg viewBox="0 0 100 22" preserveAspectRatio="none" style={{ width: '100%', height: '2.75rem', display: 'block', overflow: 'visible' }}>
      <rect x={0} y={8} width={100} height={4} fill="var(--border)" />
      <rect x={toX(low)} y={8} width={toX(high) - toX(low)} height={4} fill="var(--cyan)" opacity={0.35} />
      <line x1={toX(optimal)} y1={5} x2={toX(optimal)} y2={16} stroke="var(--mint)" strokeWidth={0.6} />
      <line x1={toX(tested)} y1={2} x2={toX(tested)} y2={20} stroke={inRange ? 'var(--text-primary)' : 'var(--red)'} strokeWidth={0.8} />
      {[0, 7, 14].map(t => (
        <text
          key={t}
          x={toX(t)}
          y={21.5}
          fontSize={2.6}
          fill="var(--text-dim)"
          textAnchor={t === 0 ? 'start' : t === 14 ? 'end' : 'middle'}
          fontFamily="var(--font-mono)"
        >{t}</text>
      ))}
    </svg>
  );
}

// ─── Fold tab ─────────────────────────────────────────────────────────────────

function FoldTab() {
  const [sequence, setSequence] = useState('MKTAYIAKQRQISFVKSHFSRQLEERLGLIEVQAPILSRVGDGTQDNLSGAEKAVQVKVKALPDAQFEVVHSLAKWKR');
  const [ph, setPh] = useState(7.4);
  const [temp, setTemp] = useState(310.15);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FoldResult | null>(null);

  async function run() {
    const seq = sequence.trim().toUpperCase();
    if (!seq) { setError('Введіть послідовність амінокислот'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/pharma/fold', { sequence: seq, ph, temperature_k: temp });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося згорнути білок'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОСЛІДОВНІСТЬ АМІНОКИСЛОТ (ОДНОБУКВЕНИЙ КОД)</div>
        <textarea value={sequence} onChange={e => setSequence(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical' }} />
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginTop: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>pH РОЗЧИНУ</div>
            <input type="number" step="0.1" value={ph} onChange={e => setPh(Number(e.target.value))} style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>ТЕМПЕРАТУРА (K)</div>
            <input type="number" step="0.1" value={temp} onChange={e => setTemp(Number(e.target.value))} style={inputStyle} />
          </div>
        </div>
        <button onClick={run} disabled={loading} style={{ marginTop: '0.9rem', padding: '0.6rem 1.4rem', background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {loading ? <Loader2 size={13} /> : <Dna size={13} />} ЗГОРНУТИ БІЛОК
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            <Field label="ДОВЖИНА" value={`${result.sequence_length} а.з.`} />
            <Field label="ЕНЕРГІЯ МІНІМУМУ" value={`${result.minimum_energy_kcal_mol} ккал/моль`} />
            <Field label="RAMACHANDRAN" value={`${result.ramachandran_score}%`} />
            <Field label="Tm (ПЛАВЛЕННЯ)" value={`${result.thermal_stability_tm_k} K`} />
            <Field label="ДОСТУПНІСТЬ РОЗЧИННИКУ" value={result.solvent_accessibility} />
            <Field label="ВПЕВНЕНІСТЬ" value={`${(result.confidence * 100).toFixed(1)}%`} />
          </div>
          {result.confidence_note && (
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
              ⚠ {result.confidence_note}
            </div>
          )}
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>ВТОРИННА СТРУКТУРА (СКЛАД)</div>
            <SecondaryStructureBar
              alpha={result.structure.alpha_helix}
              beta={result.structure.beta_sheet}
              coil={result.structure.random_coil}
            />
            <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
              {[
                { label: 'α-СПІРАЛЬ', v: result.structure.alpha_helix, color: 'var(--cyan)' },
                { label: 'β-ЛИСТ', v: result.structure.beta_sheet, color: 'var(--amber)' },
                { label: 'ВИПАДКОВИЙ КЛУБОК', v: result.structure.random_coil, color: 'var(--text-dim)' },
              ].map(s => (
                <div key={s.label} style={{ flex: 1 }}>
                  <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>{s.label}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: s.color }}>{(s.v * 100).toFixed(1)}%</div>
                </div>
              ))}
            </div>
            <div className="section-label" style={{ marginTop: '0.9rem', marginBottom: '0.35rem' }}>
              СТАБІЛЬНІСТЬ pH (тест: {ph.toFixed(1)}, оптимум {result.ph_stability.optimal_ph})
            </div>
            <PhStabilityGauge
              low={result.ph_stability.stable_range_low}
              high={result.ph_stability.stable_range_high}
              optimal={result.ph_stability.optimal_ph}
              tested={ph}
            />
            <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
              Стабільний діапазон pH: {result.ph_stability.stable_range_low}–{result.ph_stability.stable_range_high}
            </div>
            {result.ph_stability_note && (
              <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
                ⚠ {result.ph_stability_note}
              </div>
            )}
          </div>

          <NextStepsPanel helpAnchor="chem-fold" items={[]} />
        </>
      )}
    </div>
  );
}

// ─── VQE tab ──────────────────────────────────────────────────────────────────

function VqeTab() {
  // K-222 (02.09.2026): ?molecule= lets /help's "СПРОБУВАТИ" deep-link
  // pre-select a molecule instead of always landing on the default H2O.
  const searchParams = useSearchParams();
  const moleculeParam = searchParams.get('molecule');
  const [molecule, setMolecule] = useState<typeof VQE_MOLECULES[number]>(
    (VQE_MOLECULES as readonly string[]).includes(moleculeParam ?? '')
      ? (moleculeParam as typeof VQE_MOLECULES[number])
      : 'H2O'
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VQEResult | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/pharma/vqe', { molecule, basis_set: 'sto-3g' });
      setResult(r.data);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Розрахунок VQE не вдався'));
    } finally { setLoading(false); }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>МОЛЕКУЛА</div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.9rem' }}>
          {VQE_MOLECULES.map(m => (
            <button key={m} onClick={() => setMolecule(m)} style={{
              padding: '0.4rem 0.9rem', background: molecule === m ? 'var(--cyan-dim)' : 'transparent',
              border: `1px solid ${molecule === m ? 'var(--cyan)' : 'var(--border)'}`,
              color: molecule === m ? 'var(--cyan)' : 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, cursor: 'pointer',
            }}>{m}</button>
          ))}
        </div>
        <button onClick={run} disabled={loading} style={{ padding: '0.6rem 1.4rem', background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {loading ? <Loader2 size={13} /> : <Atom size={13} />} РОЗРАХУВАТИ VQE
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
          <Field label="ЕНЕРГІЯ ОСНОВНОГО СТАНУ" value={`${result.ground_state_energy_hartree.toFixed(5)} Ha`} />
          <Field label="ЕНЕРГІЯ (еВ)" value={`${result.ground_state_energy_ev.toFixed(3)} еВ`} />
          <Field label="ІТЕРАЦІЙ ДО ЗБІЖНОСТІ" value={result.iterations_to_converge} />
          <Field label="ПОХИБКА ЕНЕРГІЇ" value={result.energy_error_hartree.toExponential(2)} />
          <Field label="ЗБІЖНІСТЬ" value={result.converged ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)' }}><CheckCircle2 size={13} /> Так</span> : 'Ні'} />
          <Field label="КУБІТІВ" value={result.qubits_used} title={_QUBIT_FIELD_TOOLTIP} />
        </div>
      )}

      {result?.methodology_notes && result.methodology_notes.length > 0 && (
        <div style={{ marginTop: '0.75rem', padding: '0.6rem 0.8rem', background: 'var(--amber-dim, rgba(245,158,11,0.08))', border: '1px solid var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
          {result.methodology_notes.map((n, i) => <div key={i}>⚠ {n}</div>)}
        </div>
      )}

      {result && <NextStepsPanel helpAnchor="chem-vqe" items={[]} />}
    </div>
  );
}

// ─── Universal VQE tab ──────────────────────────────────────────────────────
// POST /pharma/ab-initio-vqe/jobs -- a real ab-initio pipeline (SMILES ->
// RDKit 3D -> PySCF Hartree-Fock -> OpenFermion Jordan-Wigner -> UCCSD-VQE
// + exact diagonalization ground truth), fully built and tested but with
// zero UI anywhere in medicine-portal until now (found auditing this
// route against the frontend). Distinct from the "VQE" tab above, which
// calls the older, honestly-heuristic POST /pharma/vqe (8-molecule
// tabulated lookup, no electronic integrals). Async job pattern requires
// active client-side polling, unlike the existing "load a finished job by
// ID from history" hooks elsewhere in this portal.

const BASIS_SETS = ['sto-3g', '6-31g', 'cc-pvdz'] as const;
const POLL_INTERVAL_MS = 2500;

function UniversalVqeResultCard({ job }: { job: UniversalVQEJob }) {
  const r = job.result;
  if (!r) return null;
  const errorPct = r.exact_ground_state_energy_hartree !== 0
    ? Math.abs(r.vqe_error_hartree / r.exact_ground_state_energy_hartree) * 100
    : 0;
  return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.6rem' }}>
        <Field label="HARTREE-FOCK" value={`${r.hartree_fock_energy_hartree.toFixed(6)} Ha`} />
        <Field label="VQE ОСНОВНИЙ СТАН" value={`${r.ground_state_energy_hartree.toFixed(6)} Ha`} />
        <Field label="ТОЧНА ДІАГОНАЛІЗАЦІЯ" value={`${r.exact_ground_state_energy_hartree.toFixed(6)} Ha`} />
        <Field
          label="ПОХИБКА VQE"
          value={<span style={{ color: r.converged ? 'var(--mint)' : 'var(--amber)' }}>{r.vqe_error_hartree.toExponential(3)} Ha ({errorPct.toFixed(2)}%)</span>}
        />
        <Field label="ЗБІЖНІСТЬ" value={r.converged ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)' }}><CheckCircle2 size={13} /> Так</span> : 'Ні'} />
        <Field label="АНСАЦ" value={r.ansatz} />
        <Field label="КУБІТІВ" value={r.n_qubits_used} />
        <Field label="ПАРАМЕТРІВ АНСАЦУ" value={r.n_ansatz_parameters} />
        <Field label="ІТЕРАЦІЙ" value={r.iterations} />
        <Field label="АТОМІВ / ЕЛЕКТРОНІВ / ОРБІТАЛЕЙ" value={`${r.n_atoms} / ${r.n_electrons} / ${r.n_orbitals}`} />
        <Field label="ЗАРЯД / МУЛЬТИПЛЕТНІСТЬ" value={`${r.charge} / ${r.multiplicity}`} />
        <Field label="ЧАС ОБЧИСЛЕННЯ" value={`${r.computation_time_ms.toFixed(0)} мс`} />
      </div>
      {r.homo_lumo_gap_ev !== null ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: '0.6rem' }}>
          <Field label="HOMO" value={`${r.homo_energy_hartree?.toFixed(6)} Ha`} />
          <Field label="LUMO" value={`${r.lumo_energy_hartree?.toFixed(6)} Ha`} />
          <Field label="ЗАЗОР HOMO-LUMO" value={`${r.homo_lumo_gap_ev?.toFixed(4)} еВ`} />
          <Field label="IP (КУПМАНС)" value={`${r.koopmans_ip_ev?.toFixed(4)} еВ`} />
        </div>
      ) : (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
          HOMO/LUMO/IP недоступні для цієї молекули (відкрита оболонка — multiplicity ≠ 1)
        </div>
      )}
      {r.active_space_applied && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)', border: '1px solid var(--amber)', padding: '0.5rem 0.7rem' }}>
          ⚠ ЗАСТОСОВАНО АКТИВНИЙ ПРОСТІР (не повна молекула)
        </div>
      )}
      {r.methodology_notes?.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          {r.methodology_notes.map((note, i) => (
            <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
              ℹ {note}
            </div>
          ))}
        </div>
      )}
      {r.reproducibility_receipt && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
          SHA-256: {r.reproducibility_receipt.receipt_hash.slice(0, 24)}…
        </div>
      )}
    </>
  );
}

function UniversalVqeTab() {
  const [smiles, setSmiles] = useState('O');
  const [basisSet, setBasisSet] = useState<typeof BASIS_SETS[number]>('sto-3g');
  const [qubitCeiling, setQubitCeiling] = useState(10);
  const [maxIterations, setMaxIterations] = useState(300);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [job, setJob] = useState<UniversalVQEJob | null>(null);

  const [history, setHistory] = useState<UniversalVQEJob[]>([]);
  const [differsFrom, setDiffersFrom] = useState<string | null>(null);

  // Live disclosure text from the endpoint itself, not hardcoded --
  // /capabilities is the source of truth for "how this differs from /pharma/vqe".
  useEffect(() => {
    apiClient.get('/pharma/ab-initio-vqe/capabilities')
      .then(r => setDiffersFrom(r.data?.differs_from?.how ?? null))
      .catch(() => { /* disclaimer is best-effort -- form still works without it */ });
    refreshHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Active polling until the job leaves queued/running -- GET /jobs/{id}
  // is the only way to observe progress (no server push / SSE on this route).
  useEffect(() => {
    if (!job || job.status === 'completed' || job.status === 'failed') return;
    const id = setInterval(async () => {
      try {
        const r = await apiClient.get(`/pharma/ab-initio-vqe/jobs/${job.job_id}`);
        setJob(r.data);
        if (r.data.status === 'completed' || r.data.status === 'failed') {
          refreshHistory();
        }
      } catch (err: unknown) {
        setSubmitError(extractApiError(err, 'Втрачено з\'єднання під час очікування завдання'));
      }
    }, POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [job?.job_id, job?.status]);

  async function refreshHistory() {
    try {
      const r = await apiClient.get('/pharma/ab-initio-vqe/jobs', { params: { limit: 10 } });
      setHistory(r.data?.jobs ?? []);
    } catch {
      /* history panel is supplementary -- form still works without it */
    }
  }

  async function submit() {
    const s = smiles.trim();
    if (!s) { setSubmitError('Введіть SMILES-рядок молекули'); return; }
    setSubmitting(true); setSubmitError(null); setJob(null);
    try {
      const r = await apiClient.post('/pharma/ab-initio-vqe/jobs', {
        smiles: s, basis_set: basisSet, qubit_ceiling: qubitCeiling, max_iterations: maxIterations,
      });
      setJob({
        job_id: r.data.job_id, status: 'queued', smiles: s, basis_set: basisSet,
        n_qubits_used: null, ground_state_energy_hartree: null, vqe_error_hartree: null,
        created_at: null, started_at: null, completed_at: null, error: null,
      });
    } catch (err: unknown) {
      setSubmitError(extractApiError(err, 'Не вдалося запустити VQE-завдання'));
    } finally { setSubmitting(false); }
  }

  async function loadJob(jobId: string) {
    try {
      const r = await apiClient.get(`/pharma/ab-initio-vqe/jobs/${jobId}`);
      setJob(r.data);
    } catch (err: unknown) {
      setSubmitError(extractApiError(err, 'Не вдалося завантажити завдання'));
    }
  }

  const isPending = job && (job.status === 'queued' || job.status === 'running');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
          <FlaskConical size={14} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">РЕАЛЬНИЙ AB-INITIO РОЗРАХУНОК, НЕ ЕВРИСТИКА</span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          SMILES → RDKit 3D-геометрія → PySCF Hartree-Fock → OpenFermion (Jordan-Wigner) → UCCSD-VQE (класична симуляція, без квантового заліза) + точна діагоналізація як незалежний еталон.
          {differsFrom && <> {differsFrom}</>}
          {' '}Розрахунок триває від секунд до кількох хвилин — не сплутуйте зі швидкою вкладкою «VQE» вище (табличний пошук лише для 8 молекул).
        </p>
      </div>

      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.4rem' }}>SMILES МОЛЕКУЛИ</div>
        <input value={smiles} onChange={e => setSmiles(e.target.value)} placeholder="напр. O (вода), CCO (етанол), c1ccccc1 (бензол)" style={inputStyle} disabled={!!isPending} />
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.75rem', marginTop: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.3rem' }}>БАЗИСНИЙ НАБІР</div>
            <select value={basisSet} onChange={e => setBasisSet(e.target.value as typeof BASIS_SETS[number])} style={inputStyle} disabled={!!isPending}>
              {BASIS_SETS.map(b => <option key={b} value={b}>{b}</option>)}
            </select>
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.3rem' }}>МЕЖА КУБІТІВ (2–12)</div>
            <input type="number" min={2} max={12} value={qubitCeiling} onChange={e => setQubitCeiling(Number(e.target.value))} style={inputStyle} disabled={!!isPending} />
          </div>
          <div>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.3rem' }}>МАКС. ІТЕРАЦІЙ</div>
            <input type="number" min={1} max={5000} value={maxIterations} onChange={e => setMaxIterations(Number(e.target.value))} style={inputStyle} disabled={!!isPending} />
          </div>
        </div>
        <button onClick={submit} disabled={submitting || !!isPending} style={{ marginTop: '0.9rem', padding: '0.6rem 1.4rem', background: 'var(--mint)', border: '1px solid var(--mint)', color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: (submitting || isPending) ? 'not-allowed' : 'pointer', opacity: (submitting || isPending) ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
          {submitting || isPending ? <Loader2 size={13} /> : <FlaskConical size={13} />} РОЗРАХУВАТИ
        </button>
      </div>

      {submitError && <ErrBox msg={submitError} />}

      {job && (
        <div style={panelStyle}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
            <span className="section-label">ЗАВДАННЯ {job.job_id.slice(0, 8)}…</span>
            {isPending && (
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700 }}>
                <Loader2 size={12} /> {job.status === 'queued' ? 'У ЧЕРЗІ' : 'ОБЧИСЛЮЄТЬСЯ'}
              </span>
            )}
            {job.status === 'completed' && (
              <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700 }}>
                <CheckCircle2 size={12} /> ЗАВЕРШЕНО
              </span>
            )}
            {job.status === 'failed' && (
              <span style={{ color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700 }}>ПОМИЛКА</span>
            )}
          </div>
          {job.status === 'failed' && job.error && <ErrBox msg={job.error} />}
          {job.status === 'completed' && job.result && <UniversalVqeResultCard job={job} />}
        </div>
      )}

      {history.length > 0 && (
        <div style={panelStyle}>
          <div className="section-label" style={{ marginBottom: '0.6rem' }}>ІСТОРІЯ ЗАПУСКІВ</div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
            {history.map(h => (
              <button key={h.job_id} onClick={() => loadJob(h.job_id)} style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem',
                padding: '0.4rem 0.7rem', background: 'var(--bg-void)', border: '1px solid var(--border)',
                color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', cursor: 'pointer', textAlign: 'left',
              }}>
                <span>{h.smiles} · {h.basis_set}</span>
                <span style={{
                  color: h.status === 'completed' ? 'var(--mint)' : h.status === 'failed' ? 'var(--red)' : 'var(--amber)',
                  fontWeight: 700,
                }}>{h.status.toUpperCase()}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      <NextStepsPanel helpAnchor="chem-universal-vqe" items={[]} />
    </div>
  );
}

// ─── Bonds/Kinetics tab ───────────────────────────────────────────────────────

function BondsKineticsTab() {
  const [bondMol, setBondMol] = useState<typeof BOND_MOLECULES[number]>('H2O');
  const [bondLoading, setBondLoading] = useState(false);
  const [bondError, setBondError] = useState<string | null>(null);
  const [bondResult, setBondResult] = useState<Record<string, any> | null>(null);

  const [reaction, setReaction] = useState<typeof KINETICS_REACTIONS[number]>('CH4+O2');
  const [tempK, setTempK] = useState(298.15);
  const [kinLoading, setKinLoading] = useState(false);
  const [kinError, setKinError] = useState<string | null>(null);
  const [kinResult, setKinResult] = useState<Record<string, any> | null>(null);

  async function runBond() {
    setBondLoading(true); setBondError(null); setBondResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'bond_analysis', molecule: bondMol });
      setBondResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setBondError(extractApiError(err, 'Не вдалося проаналізувати зв\'язок'));
    } finally { setBondLoading(false); }
  }

  async function runKinetics() {
    setKinLoading(true); setKinError(null); setKinResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'reaction_kinetics', reaction, temperature_k: tempK });
      setKinResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setKinError(extractApiError(err, 'Не вдалося розрахувати кінетику'));
    } finally { setKinLoading(false); }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '0.75rem' }}>
      {/* Bond analysis */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
          <Zap size={13} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">АНАЛІЗ ЗВ&apos;ЯЗКУ</span>
        </div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
          {BOND_MOLECULES.map(m => (
            <button key={m} onClick={() => setBondMol(m)} style={{
              padding: '0.35rem 0.7rem', background: bondMol === m ? 'var(--cyan-dim)' : 'transparent',
              border: `1px solid ${bondMol === m ? 'var(--cyan)' : 'var(--border)'}`,
              color: bondMol === m ? 'var(--cyan)' : 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: 'pointer',
            }}>{m}</button>
          ))}
        </div>
        <button onClick={runBond} disabled={bondLoading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: bondLoading ? 'not-allowed' : 'pointer', opacity: bondLoading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          {bondLoading ? <Loader2 size={12} /> : <Zap size={12} />} АНАЛІЗУВАТИ
        </button>
        {bondError && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={bondError} /></div>}
        {bondResult && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginTop: '0.75rem' }}>
            <Field label="ДОВЖИНА ЗВ'ЯЗКУ" value={`${bondResult.bond_length_angstrom} Å`} />
            <Field label="ПОРЯДОК ЗВ'ЯЗКУ" value={bondResult.bond_order} />
            <Field label="ТИП" value={bondResult.bond_type} />
            <Field label="ГІБРИДИЗАЦІЯ" value={bondResult.hybridization} />
            <Field label="ЕНЕРГІЯ ДИСОЦІАЦІЇ" value={`${bondResult.dissociation_energy_kcal} ккал/моль`} />
          </div>
        )}
        {bondResult?.estimate_note && (
          <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
            ⚠ {bondResult.estimate_note}
          </div>
        )}
      </div>

      {/* Reaction kinetics */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
          <Thermometer size={13} style={{ color: 'var(--amber)' }} />
          <span className="section-label">КІНЕТИКА РЕАКЦІЇ</span>
        </div>
        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap', marginBottom: '0.6rem' }}>
          {KINETICS_REACTIONS.map(r => (
            <button key={r} onClick={() => setReaction(r)} style={{
              padding: '0.35rem 0.7rem', background: reaction === r ? 'rgba(180,104,10,0.1)' : 'transparent',
              border: `1px solid ${reaction === r ? 'var(--amber)' : 'var(--border)'}`,
              color: reaction === r ? 'var(--amber)' : 'var(--text-secondary)',
              fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, cursor: 'pointer',
            }}>{r}</button>
          ))}
        </div>
        <div style={{ marginBottom: '0.75rem' }}>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ТЕМПЕРАТУРА (K)</div>
          <input type="number" value={tempK} onChange={e => setTempK(Number(e.target.value))} style={inputStyle} />
        </div>
        <button onClick={runKinetics} disabled={kinLoading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: kinLoading ? 'not-allowed' : 'pointer', opacity: kinLoading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
          {kinLoading ? <Loader2 size={12} /> : <Thermometer size={12} />} РОЗРАХУВАТИ
        </button>
        {kinError && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={kinError} /></div>}
        {kinResult && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginTop: '0.75rem' }}>
            <Field label="КОНСТАНТА ШВИДКОСТІ" value={kinResult.rate_constant_sci} />
            <Field label="ЕНЕРГІЯ АКТИВАЦІЇ" value={`${kinResult.activation_energy_kj_mol} кДж/моль`} />
            <Field label="ПЕРІОД НАПІВРОЗПАДУ" value={`${kinResult.half_life_s} с`} />
            <Field label="ΔH" value={`${kinResult.delta_h_kcal} ккал/моль`} />
            <Field label="ЕКЗОТЕРМІЧНА" value={kinResult.exothermic ? 'Так' : 'Ні'} />
            <Field label="ТУНЕЛЮВАННЯ" value={kinResult.quantum_tunneling_factor} />
          </div>
        )}
        {kinResult?.tunneling_correction_note && (
          <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
            ⚠ {kinResult.tunneling_correction_note}
          </div>
        )}
      </div>

      <NextStepsPanel helpAnchor="chem-bonds" items={[]} />
    </div>
  );
}

// ─── Advanced Chemistry tab ────────────────────────────────────────────────────
// Exposes 5 /chemistry operations that had zero UI (binding_energy, dynamics,
// reaction_enthalpy, electronegativity, ionization_potential) — found while
// auditing api/routes/chemistry.py::_VALID_OPERATIONS against this page.

type AdvOp = 'binding_energy' | 'dynamics' | 'reaction_enthalpy' | 'electronegativity' | 'ionization_potential' | 'mol_properties' | 'reaction_full';

function BindingEnergyPanel() {
  const [mol1, setMol1] = useState('H2O');
  const [mol2, setMol2] = useState('NH3');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'binding_energy', molecule1: mol1, molecule2: mol2 });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося розрахувати енергію зв\'язування'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Magnet size={13} style={{ color: 'var(--cyan)' }} />
        <span className="section-label">ЕНЕРГІЯ ЗВ&apos;ЯЗУВАННЯ МІЖ ДВОМА МОЛЕКУЛАМИ</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.6rem', marginBottom: '0.75rem' }}>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МОЛЕКУЛА 1</div>
          <input value={mol1} onChange={e => setMol1(e.target.value)} style={inputStyle} />
        </div>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МОЛЕКУЛА 2</div>
          <input value={mol2} onChange={e => setMol2(e.target.value)} style={inputStyle} />
        </div>
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Magnet size={12} />} РОЗРАХУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', marginTop: '0.75rem' }}>
          <Field label="ЕНЕРГІЯ ЗВ'ЯЗУВАННЯ" value={`${Number(result.binding_energy).toFixed(4)} ккал/моль`} />
          {result.entanglement_analysis && (
            <Field label="ДОМЕН (ORACLE #19)" value={String(result.entanglement_analysis.domain)} />
          )}
        </div>
      )}
      {result?.binding_energy_note && (
        <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
          ⚠ {result.binding_energy_note}
        </div>
      )}
    </div>
  );
}

function DynamicsPanel() {
  const [timeSteps, setTimeSteps] = useState(100);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'dynamics', time_steps: timeSteps });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося симулювати динаміку'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Waves size={13} style={{ color: 'var(--cyan)' }} />
        <span className="section-label">МОЛЕКУЛЯРНА ДИНАМІКА (ТРАЄКТОРІЯ)</span>
      </div>
      <div style={{ marginBottom: '0.75rem', maxWidth: '200px' }}>
        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>КРОКІВ ЧАСУ</div>
        <input type="number" min={1} max={10000} value={timeSteps} onChange={e => setTimeSteps(Number(e.target.value))} style={inputStyle} />
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Waves size={12} />} СИМУЛЮВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.5rem', marginTop: '0.75rem' }}>
          <Field label="ТОЧОК ТРАЄКТОРІЇ" value={result.trajectory_points} />
          <Field label="ПОЧАТКОВА ЕНЕРГІЯ" value={Number(result.initial_energy).toFixed(3)} />
          <Field label="КІНЦЕВА ЕНЕРГІЯ" value={Number(result.final_energy).toFixed(3)} />
        </div>
      )}
    </div>
  );
}

function ReactionEnthalpyPanel() {
  const [reactants, setReactants] = useState('CH4\nO2');
  const [products, setProducts] = useState('CO2\nH2O');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    const r1 = reactants.split('\n').map(s => s.trim()).filter(Boolean);
    const p1 = products.split('\n').map(s => s.trim()).filter(Boolean);
    if (r1.length === 0 || p1.length === 0) { setError('Вкажіть хоча б один реагент і один продукт'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'reaction_enthalpy', reactants: r1, products: p1 });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося розрахувати ентальпію реакції'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Activity size={13} style={{ color: 'var(--amber)' }} />
        <span className="section-label">ЕНТАЛЬПІЯ РЕАКЦІЇ (ЗАКОН ГЕССА)</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.6rem', marginBottom: '0.75rem' }}>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>РЕАГЕНТИ (ПО ОДНОМУ НА РЯДОК)</div>
          <textarea value={reactants} onChange={e => setReactants(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical' }} />
        </div>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ПРОДУКТИ (ПО ОДНОМУ НА РЯДОК)</div>
          <textarea value={products} onChange={e => setProducts(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical' }} />
        </div>
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Activity size={12} />} РОЗРАХУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.75rem' }}>
          <Field label="ΔH (кДж/моль)" value={Number(result.delta_h_kj).toFixed(2)} />
          <Field label="ΔH (ккал/моль)" value={Number(result.delta_h_kcal).toFixed(2)} />
          <Field label="ΔG (кДж/моль)" value={Number(result.gibbs_free_energy_kj_mol).toFixed(2)} />
          <Field label="ΔS (Дж/моль·K)" value={Number(result.entropy_change_j_mol_k).toFixed(1)} />
          <Field label="ЕКЗОТЕРМІЧНА" value={result.exothermic ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)' }}><CheckCircle2 size={13} /> Так</span> : 'Ні'} />
          <Field label="САМОДОВІЛЬНА" value={result.spontaneous ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)' }}><CheckCircle2 size={13} /> Так</span> : 'Ні'} />
          <Field label="ПРОГНОЗ" value={String(result.spontaneity_hint)} />
        </div>
      )}
      {result?.zpe_correction_note && (
        <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)' }}>
          ⚠ {result.zpe_correction_note}
        </div>
      )}
    </div>
  );
}

function ElectronegativityPanel() {
  const [mol, setMol] = useState('H2O');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'electronegativity', molecule: mol });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося розрахувати електронегативність'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <GitCompareArrows size={13} style={{ color: 'var(--mint)' }} />
        <span className="section-label">ЕЛЕКТРОНЕГАТИВНІСТЬ (ШКАЛА ПОЛІНГА)</span>
      </div>
      <div style={{ marginBottom: '0.75rem', maxWidth: '200px' }}>
        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МОЛЕКУЛА (ФОРМУЛА)</div>
        <input value={mol} onChange={e => setMol(e.target.value)} style={inputStyle} />
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--mint)', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <GitCompareArrows size={12} />} РОЗРАХУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.75rem' }}>
            <Field label="СЕРЕДНЯ EN" value={Number(result.mean_electronegativity).toFixed(3)} />
            <Field label="ІНДЕКС ПОЛЯРНОСТІ" value={Number(result.polarity_index).toFixed(3)} />
            <Field label="ТИП ЗВ'ЯЗКУ" value={String(result.predicted_bond_type)} />
            <Field label="ДИПОЛЬНИЙ МОМЕНТ" value={`${result.dipole_moment_debye_estimate} Д`} />
          </div>
          {result.element_electronegativities && (
            <div style={{ marginTop: '0.75rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              {Object.entries(result.element_electronegativities as Record<string, any>).map(([el, d]) => (
                <div key={el} style={{ border: '1px solid var(--border)', padding: '0.3rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-secondary)' }}>
                  {el}×{d.count} — EN {d.pauling_en}
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function IonizationPotentialPanel() {
  const [mol, setMol] = useState('H2O');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'ionization_potential', molecule: mol });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося розрахувати потенціал іонізації'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Zap size={13} style={{ color: 'var(--amber)' }} />
        <span className="section-label">ПОТЕНЦІАЛ ІОНІЗАЦІЇ (НАБЛИЖЕННЯ КУПМАНСА)</span>
      </div>
      <div style={{ marginBottom: '0.75rem', maxWidth: '200px' }}>
        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МОЛЕКУЛА (ФОРМУЛА)</div>
        <input value={mol} onChange={e => setMol(e.target.value)} style={inputStyle} />
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Zap size={12} />} РОЗРАХУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.75rem' }}>
          <Field label="ПОТЕНЦІАЛ ІОНІЗАЦІЇ" value={`${result.ionization_potential_ev} еВ`} />
          <Field label="СПОРІДНЕНІСТЬ ДО ЕЛЕКТРОНА" value={`${result.electron_affinity_ev} еВ`} />
          <Field label="HOMO" value={`${result.homo_energy_ev} еВ`} />
          <Field label="LUMO" value={`${result.lumo_energy_ev} еВ`} />
          <Field label="ХІМІЧНА ЖОРСТКІСТЬ" value={`${result.chemical_hardness_ev} еВ`} />
          <Field label="ЕН (МАЛЛІКЕН)" value={`${result.electronegativity_mulliken} еВ`} />
        </div>
      )}
      {result?.chemical_hardness_note && (
        <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', lineHeight: 1.6 }}>
          ⚠ {String(result.chemical_hardness_note)}
        </div>
      )}
    </div>
  );
}

// operation: 'mol_properties' -- combines electronegativity + VQE (compute_vqe())
// into one profile. This op already existed in api/routes/chemistry.py (used
// by tests/unit/test_chemistry.py::TestMolProperties) but had no UI anywhere
// in medicine-portal until now.
function MolPropertiesPanel() {
  const [mol, setMol] = useState('H2O');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'mol_properties', molecule: mol });
      setResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося розрахувати комбінований профіль'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Layers size={13} style={{ color: 'var(--cyan)' }} />
        <span className="section-label">КОМБІНОВАНИЙ ПРОФІЛЬ МОЛЕКУЛИ</span>
      </div>
      <div style={{ marginBottom: '0.75rem', maxWidth: '200px' }}>
        <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>МОЛЕКУЛА (ФОРМУЛА)</div>
        <input value={mol} onChange={e => setMol(e.target.value)} style={inputStyle} />
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Layers size={12} />} РОЗРАХУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.75rem' }}>
          <Field label="МОЛЕКУЛЯРНА МАСА" value={`${result.molecular_weight} г/моль`} />
          <Field label="К-СТЬ ЕЛЕКТРОНІВ" value={result.num_electrons} />
          <Field label="СЕРЕДНЯ ЕН" value={Number(result.electronegativity_mean).toFixed(3)} />
          <Field label="ЗАЗОР HOMO-LUMO" value={`${result.homo_lumo_gap_ev} еВ`} />
          <Field label="ЕНЕРГІЯ ОСН. СТАНУ" value={`${result.ground_state_energy_hartree} Ha`} />
          <Field label="ІНДЕКС ПОЛЯРНОСТІ" value={Number(result.polarity_index).toFixed(3)} />
          <Field label="ТИП ЗВ'ЯЗКУ" value={String(result.predicted_bond_type)} />
          <Field label="ДВИГУН" value={String(result.quantum_engine)} title={_ENGINE_FIELD_TOOLTIP} />
        </div>
      )}
      {result?.homo_lumo_gap_note && (
        <div style={{ marginTop: '0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', lineHeight: 1.6 }}>
          ⚠ {String(result.homo_lumo_gap_note)}
        </div>
      )}
    </div>
  );
}

// POST /pharma-chem/reaction -- combines the same reaction_enthalpy +
// reaction_kinetics operations already exposed above as ONE report
// (Hess's Law + Arrhenius kinetics + a synthesized spontaneity_hint) in a
// single call, instead of the user manually cross-referencing 2 separate
// tabs. Real, tested, had zero UI (found auditing api/routes/pharma_chem.py
// against this page).
function FullReactionPanel() {
  const [reactants, setReactants] = useState('CH4\nO2');
  const [products, setProducts] = useState('CO2\nH2O');
  const [tempK, setTempK] = useState(298.15);
  const [label, setLabel] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);

  async function run() {
    const r1 = reactants.split('\n').map(s => s.trim()).filter(Boolean);
    const p1 = products.split('\n').map(s => s.trim()).filter(Boolean);
    if (r1.length === 0 || p1.length === 0) { setError('Вкажіть хоча б один реагент і один продукт'); return; }
    setLoading(true); setError(null); setResult(null);
    try {
      const r = await apiClient.post('/pharma-chem/reaction', {
        reactants: r1, products: p1, temperature_k: tempK,
        reaction_label: label.trim() || undefined,
      });
      setResult(r.data.report);
    } catch (err: unknown) {
      setError(extractApiError(err, 'Не вдалося виконати повний аналіз реакції'));
    } finally { setLoading(false); }
  }

  return (
    <div style={panelStyle}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
        <Flame size={13} style={{ color: 'var(--amber)' }} />
        <span className="section-label">ПОВНИЙ АНАЛІЗ РЕАКЦІЇ (ЕНТАЛЬПІЯ + КІНЕТИКА)</span>
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', lineHeight: 1.5, margin: '0 0 0.75rem' }}>
        Той самий закон Гесса й рівняння Ареніуса, що й у сусідніх вкладках — одним викликом, одним звітом, з прогнозом самодовільності.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.6rem', marginBottom: '0.6rem' }}>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>РЕАГЕНТИ (ПО ОДНОМУ НА РЯДОК)</div>
          <textarea value={reactants} onChange={e => setReactants(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical' }} />
        </div>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ПРОДУКТИ (ПО ОДНОМУ НА РЯДОК)</div>
          <textarea value={products} onChange={e => setProducts(e.target.value)} rows={3} style={{ ...inputStyle, resize: 'vertical' }} />
        </div>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '0.6rem', marginBottom: '0.75rem' }}>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>ТЕМПЕРАТУРА (K)</div>
          <input type="number" value={tempK} onChange={e => setTempK(Number(e.target.value))} style={inputStyle} />
        </div>
        <div>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.25rem' }}>НАЗВА РЕАКЦІЇ (ОПЦІЙНО)</div>
          <input value={label} onChange={e => setLabel(e.target.value)} placeholder="напр. Горіння метану" style={inputStyle} />
        </div>
      </div>
      <button onClick={run} disabled={loading} style={{ padding: '0.5rem 1.1rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1, display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
        {loading ? <Loader2 size={12} /> : <Flame size={12} />} ПРОАНАЛІЗУВАТИ
      </button>
      {error && <div style={{ marginTop: '0.6rem' }}><ErrBox msg={error} /></div>}
      {result && (
        <>
          <div style={{ marginTop: '0.9rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
            {result.reaction}
          </div>
          <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>ТЕРМОДИНАМІКА</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.4rem', marginBottom: '0.75rem' }}>
            <Field label="ΔH (ккал/моль)" value={Number(result.thermodynamics.delta_h_kcal).toFixed(2)} />
            <Field label="ΔH (кДж/моль)" value={Number(result.thermodynamics.delta_h_kj).toFixed(2)} />
            <Field label="ZPE-ПОПРАВКА" value={`${Number(result.thermodynamics.zpe_correction_kj).toFixed(2)} кДж`} />
            <Field label="ЕКЗОТЕРМІЧНА" value={result.thermodynamics.exothermic ? <span style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', color: 'var(--mint)' }}><CheckCircle2 size={13} /> Так</span> : 'Ні'} />
            <Field label="ПРОГНОЗ" value={String(result.thermodynamics.spontaneity_hint)} />
          </div>
          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.04em' }}>КІНЕТИКА</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', marginTop: '0.4rem' }}>
            <Field label="ЕНЕРГІЯ АКТИВАЦІЇ" value={`${Number(result.kinetics.activation_energy_kcal).toFixed(2)} ккал/моль`} />
            <Field label="КОНСТАНТА ШВИДКОСТІ" value={String(result.kinetics.rate_constant_sci)} />
            <Field label="ПЕРІОД НАПІВРОЗПАДУ" value={`${result.kinetics.half_life_s} с`} />
            <Field label="ΔG (ккал/моль)" value={Number(result.kinetics.delta_g_kcal).toFixed(2)} />
            <Field label="ТУНЕЛЬНА ПОПРАВКА" value={Number(result.kinetics.tunneling_correction).toFixed(3)} />
          </div>
        </>
      )}
    </div>
  );
}

function AdvancedChemTab() {
  const [op, setOp] = useState<AdvOp>('binding_energy');

  const OPS: Array<{ id: AdvOp; label: string; icon: typeof Magnet }> = [
    { id: 'binding_energy', label: "ЕНЕРГІЯ ЗВ'ЯЗУВАННЯ", icon: Magnet },
    { id: 'dynamics', label: 'ДИНАМІКА', icon: Waves },
    { id: 'reaction_enthalpy', label: 'ЕНТАЛЬПІЯ РЕАКЦІЇ', icon: Activity },
    { id: 'reaction_full', label: 'ПОВНИЙ АНАЛІЗ РЕАКЦІЇ', icon: Flame },
    { id: 'electronegativity', label: 'ЕЛЕКТРОНЕГАТИВНІСТЬ', icon: GitCompareArrows },
    { id: 'ionization_potential', label: 'ПОТЕНЦІАЛ ІОНІЗАЦІЇ', icon: Zap },
    { id: 'mol_properties', label: 'КОМБІНОВАНИЙ ПРОФІЛЬ', icon: Layers },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
        {OPS.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setOp(id)} style={{
            display: 'flex', alignItems: 'center', gap: '0.3rem',
            padding: '0.4rem 0.8rem', background: op === id ? 'var(--cyan-dim)' : 'transparent',
            border: `1px solid ${op === id ? 'var(--cyan)' : 'var(--border)'}`,
            color: op === id ? 'var(--cyan)' : 'var(--text-secondary)',
            fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer',
          }}>
            <Icon size={12} /> {label}
          </button>
        ))}
      </div>
      {op === 'binding_energy' && <BindingEnergyPanel />}
      {op === 'dynamics' && <DynamicsPanel />}
      {op === 'reaction_enthalpy' && <ReactionEnthalpyPanel />}
      {op === 'reaction_full' && <FullReactionPanel />}
      {op === 'electronegativity' && <ElectronegativityPanel />}
      {op === 'ionization_potential' && <IonizationPotentialPanel />}
      {op === 'mol_properties' && <MolPropertiesPanel />}

      <NextStepsPanel helpAnchor="chem-advanced" items={[]} />
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function ChemPage() {
  // K-222 (02.09.2026): ?tab= lands the deep-link on the specific sub-tool.
  const searchParamsTop = useSearchParams();
  type ChemTabId = 'fold' | 'vqe' | 'universal_vqe' | 'bonds' | 'advanced';
  const chemTabParam = searchParamsTop.get('tab') as ChemTabId | null;
  const validChemTabs: ChemTabId[] = ['fold', 'vqe', 'universal_vqe', 'bonds', 'advanced'];
  const [tab, setTab] = useState<ChemTabId>(chemTabParam && validChemTabs.includes(chemTabParam) ? chemTabParam : 'fold');
  const HELP_ANCHOR_BY_CHEM_TAB: Record<ChemTabId, string> = {
    fold: 'chem-fold', vqe: 'chem-vqe', universal_vqe: 'chem-universal-vqe',
    bonds: 'chem-bonds', advanced: 'chem-advanced',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Beaker size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ХІМІЯ</h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor={HELP_ANCHOR_BY_CHEM_TAB[tab]} />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Згортання білків (AlphaFold-подібний профіль), квантова хімія (VQE), фізико-хімічні властивості зв&apos;язків і реакцій та розширені інструменти (енергія зв&apos;язування, динаміка, ентальпія, електронегативність, іонізація).
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
        {[
          { id: 'fold' as const, label: 'ЗГОРТАННЯ БІЛКА', icon: Dna },
          { id: 'vqe' as const, label: 'VQE', icon: Atom },
          { id: 'universal_vqe' as const, label: 'UNIVERSAL VQE (AB-INITIO)', icon: FlaskConical },
          { id: 'bonds' as const, label: "ЗВ'ЯЗКИ ТА КІНЕТИКА", icon: Zap },
          { id: 'advanced' as const, label: 'РОЗШИРЕНА ХІМІЯ', icon: GitCompareArrows },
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

      {tab === 'fold' && <FoldTab />}
      {tab === 'vqe' && <VqeTab />}
      {tab === 'universal_vqe' && <UniversalVqeTab />}
      {tab === 'bonds' && <BondsKineticsTab />}
      {tab === 'advanced' && <AdvancedChemTab />}
    </div>
  );
}
