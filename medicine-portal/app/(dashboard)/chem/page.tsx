'use client';

import { useState } from 'react';
import {
  Activity, Atom, Beaker, CheckCircle2, Dna, Flame, GitCompareArrows, Layers, Loader2,
  Magnet, Thermometer, Waves, X, Zap,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';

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
}

interface ChemistryResult {
  status: string;
  operation: string;
  result: Record<string, number | string | boolean>;
  quantum_engine: string | null;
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

function Field({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem' }}>
      <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.2rem' }}>{label}</div>
      <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-primary)' }}>{value ?? '—'}</div>
    </div>
  );
}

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
        </>
      )}
    </div>
  );
}

// ─── VQE tab ──────────────────────────────────────────────────────────────────

function VqeTab() {
  const [molecule, setMolecule] = useState<typeof VQE_MOLECULES[number]>('H2O');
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
          <Field label="КУБІТІВ" value={result.qubits_used} />
        </div>
      )}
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
          <Field label="ДВИГУН" value={String(result.quantum_engine)} />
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
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function ChemPage() {
  const [tab, setTab] = useState<'fold' | 'vqe' | 'bonds' | 'advanced'>('fold');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Beaker size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ХІМІЯ</h1>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Згортання білків (AlphaFold-подібний профіль), квантова хімія (VQE), фізико-хімічні властивості зв&apos;язків і реакцій та розширені інструменти (енергія зв&apos;язування, динаміка, ентальпія, електронегативність, іонізація).
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', flexWrap: 'wrap' }}>
        {[
          { id: 'fold' as const, label: 'ЗГОРТАННЯ БІЛКА', icon: Dna },
          { id: 'vqe' as const, label: 'VQE', icon: Atom },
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
      {tab === 'bonds' && <BondsKineticsTab />}
      {tab === 'advanced' && <AdvancedChemTab />}
    </div>
  );
}
