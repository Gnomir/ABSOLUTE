'use client';

import { useState } from 'react';
import {
  Atom, Beaker, CheckCircle2, Dna, Loader2, Thermometer, X, Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';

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
  confidence: number;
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

const VQE_MOLECULES = ['H2', 'LiH', 'H2O', 'BeH2', 'NH3', 'CO', 'N2'] as const;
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
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося згорнути білок');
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
          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>ВТОРИННА СТРУКТУРА</div>
            <div style={{ display: 'flex', gap: '0.75rem' }}>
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
            <div style={{ marginTop: '0.75rem', paddingTop: '0.6rem', borderTop: '1px solid var(--border)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
              Стабільний діапазон pH: {result.ph_stability.stable_range_low}–{result.ph_stability.stable_range_high} (оптимум {result.ph_stability.optimal_ph})
            </div>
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
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setError(e?.response?.data?.detail ?? e?.message ?? 'Розрахунок VQE не вдався');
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
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setBondError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося проаналізувати зв\'язок');
    } finally { setBondLoading(false); }
  }

  async function runKinetics() {
    setKinLoading(true); setKinError(null); setKinResult(null);
    try {
      const r = await apiClient.post('/chemistry', { operation: 'reaction_kinetics', reaction, temperature_k: tempK });
      setKinResult((r.data as ChemistryResult).result);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setKinError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося розрахувати кінетику');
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
      </div>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function ChemPage() {
  const [tab, setTab] = useState<'fold' | 'vqe' | 'bonds'>('fold');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Beaker size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ХІМІЯ</h1>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Згортання білків (AlphaFold-подібний профіль), квантова хімія (VQE) та фізико-хімічні властивості зв&apos;язків і реакцій.
        </p>
      </div>

      <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
        {[
          { id: 'fold' as const, label: 'ЗГОРТАННЯ БІЛКА', icon: Dna },
          { id: 'vqe' as const, label: 'VQE', icon: Atom },
          { id: 'bonds' as const, label: "ЗВ'ЯЗКИ ТА КІНЕТИКА", icon: Zap },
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
    </div>
  );
}
