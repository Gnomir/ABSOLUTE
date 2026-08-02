'use client';

import { useState } from 'react';
import {
  AlertCircle, AlertTriangle, Award, Beaker, CheckCircle2, ChevronDown, ChevronUp,
  Coins, Download, FlaskConical, Loader2, Shield, Sparkles, Target, X,
} from 'lucide-react';
import apiClient from '@/lib/api-client';

// ─── Types (matching api/routes/pharma.py response shapes exactly) ───────────

interface PainsAlert {
  type: string;
  count: number;
  details: string[];
}

interface ScreenHit {
  id: string;
  smiles: string;
  binding_energy_kcal_mol: number;
  ic50_nm: number;
  pic50: number;
  drug_potency_class: string;
  qed_score: number;
  lipinski_compliant: boolean;
  herg_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  cyp3a4_risk: 'HIGH' | 'MEDIUM' | 'LOW';
  pains_alert: PainsAlert;
  is_anomalous?: boolean;
  anomaly_score?: number;
  is_pareto_optimal?: boolean;
}

interface ScreenResult {
  status: string;
  quantum_engine: string;
  compounds_screened: number;
  hits: ScreenHit[];
  hit_rate_pct: number;
  best_binding_energy: number;
  best_ic50_nm: number;
  best_pic50: number;
  potent_hits_count: number;
  anomalous_hits_count: number | null;
  pareto_optimal_hits_count: number | null;
  computation_time_ms: number;
}

interface ToxicityResult {
  status: string;
  smiles: string;
  predictions: Record<string, number>;
  model_info: { held_out_roc_auc?: number; macro_roc_auc?: number; [k: string]: unknown };
  computation_time_ms: number;
}

interface BudgetSelectResult {
  status: string;
  k_select: number;
  compounds_considered: number;
  selected_ids: string[];
  energy: number;
  is_feasible: boolean;
  mean_pairwise_similarity: number;
  elapsed_ms: number;
}

interface AdmetResult {
  id: string;
  caco2_class: string;
  estimated_bioavailability_pct: number;
  bcs_class: string;
  bbb_class: string;
  plasma_protein_binding_pct: number;
  vd_l_kg: number;
  cyp3a4_risk: string;
  metabolic_stability: string;
  estimated_half_life_h: number;
  excretion_route: string;
  herg_risk: string;
  ames_mutagenicity_risk: string;
  hepatotoxicity_risk: string;
  overall_drug_likeness: number;
  verdict: 'PROMISING' | 'BORDERLINE' | 'POOR';
  improvement_suggestions: string[];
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

const RISK_COLOR: Record<string, string> = {
  HIGH: 'var(--red)', LOW: 'var(--mint)', MEDIUM: 'var(--amber)',
};

const VERDICT_COLOR: Record<string, string> = {
  PROMISING: 'var(--mint)', BORDERLINE: 'var(--amber)', POOR: 'var(--red)',
};

const DEFAULT_COMPOUNDS = `Ibuprofen
Aspirin
Paracetamol
Caffeine
Naproxen`;

function ErrBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(200,42,42,0.06)', border: '1px solid var(--red)', padding: '0.7rem 0.9rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.72rem' }}>
      <AlertCircle size={15} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function AdmetPanel({ admet }: { admet: AdmetResult }) {
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.9rem', marginTop: '0.4rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.7rem' }}>
        <Shield size={13} style={{ color: VERDICT_COLOR[admet.verdict] }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: VERDICT_COLOR[admet.verdict] }}>
          {admet.verdict === 'PROMISING' ? 'ПЕРСПЕКТИВНО' : admet.verdict === 'BORDERLINE' ? 'НА МЕЖІ' : 'СЛАБКО'}
        </span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
          (лікоподібність {(admet.overall_drug_likeness * 100).toFixed(0)}%)
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.5rem', marginBottom: '0.7rem' }}>
        {[
          { label: 'CACO-2', value: admet.caco2_class },
          { label: 'БІОДОСТУПНІСТЬ', value: `${admet.estimated_bioavailability_pct}%` },
          { label: 'BCS КЛАС', value: admet.bcs_class },
          { label: 'ГЕМАТОЕНЦЕФАЛІЧНИЙ БАР\'ЄР', value: admet.bbb_class },
          { label: "ЗВ'ЯЗУВАННЯ З БІЛКАМИ ПЛАЗМИ", value: `${admet.plasma_protein_binding_pct}%` },
          { label: 'ПЕРІОД НАПІВВИВЕДЕННЯ', value: `${admet.estimated_half_life_h} год` },
          { label: 'ШЛЯХ ВИВЕДЕННЯ', value: admet.excretion_route },
          { label: 'МЕТАБОЛІЧНА СТАБІЛЬНІСТЬ', value: admet.metabolic_stability },
        ].map(f => (
          <div key={f.label}>
            <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.15rem' }}>{f.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)' }}>{f.value}</div>
          </div>
        ))}
      </div>
      <div style={{ display: 'flex', gap: '0.6rem', marginBottom: '0.7rem', flexWrap: 'wrap' }}>
        {[
          { label: 'hERG', value: admet.herg_risk },
          { label: 'AMES (МУТАГЕННІСТЬ)', value: admet.ames_mutagenicity_risk },
          { label: 'ГЕПАТОТОКСИЧНІСТЬ', value: admet.hepatotoxicity_risk },
        ].map(f => (
          <div key={f.label} style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', border: `1px solid ${RISK_COLOR[f.value] ?? 'var(--border)'}`, padding: '0.2rem 0.5rem' }}>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{f.label}</span>
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: RISK_COLOR[f.value] ?? 'var(--text-primary)' }}>{f.value}</span>
          </div>
        ))}
      </div>
      {admet.improvement_suggestions.length > 0 && (
        <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.6rem' }}>
          <div className="section-label" style={{ fontSize: '0.5rem', marginBottom: '0.3rem' }}>РЕКОМЕНДАЦІЇ</div>
          {admet.improvement_suggestions.map((s, i) => (
            <div key={i} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>· {s}</div>
          ))}
        </div>
      )}
    </div>
  );
}

const TOX21_LABELS: Record<string, string> = {
  'NR-AR': 'Андрогеновий рец.', 'NR-AR-LBD': 'AR (LBD)', 'NR-AhR': 'Ah рецептор',
  'NR-Aromatase': 'Ароматаза', 'NR-ER': 'Естрогеновий рец.', 'NR-ER-LBD': 'ER (LBD)',
  'NR-PPAR-gamma': 'PPAR-γ', 'SR-ARE': 'Окисний стрес (ARE)', 'SR-ATAD5': 'ДНК-репарація',
  'SR-HSE': 'Тепловий шок', 'SR-MMP': 'Мітохондрії (MMP)', 'SR-p53': 'p53 (пошкодження ДНК)',
};

function Tox21Panel({ tox }: { tox: ToxicityResult }) {
  const auc = tox.model_info?.held_out_roc_auc ?? tox.model_info?.macro_roc_auc;
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.9rem', marginTop: '0.4rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.7rem' }}>
        <FlaskConical size={13} style={{ color: 'var(--cyan)' }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>
          AQUA TOXICITY PREDICTOR
        </span>
        {typeof auc === 'number' && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
            (навчена модель, held-out ROC-AUC {auc.toFixed(3)})
          </span>
        )}
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.4rem' }}>
        {Object.entries(tox.predictions).map(([task, prob]) => {
          const color = prob >= 0.66 ? 'var(--red)' : prob >= 0.33 ? 'var(--amber)' : 'var(--mint)';
          return (
            <div key={task} style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)', minWidth: '110px' }} title={task}>
                {TOX21_LABELS[task] ?? task}
              </span>
              <div style={{ flex: 1, height: '5px', background: 'var(--bg-panel)', border: '1px solid var(--border-dim)' }}>
                <div style={{ width: `${Math.round(prob * 100)}%`, height: '100%', background: color }} />
              </div>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', fontWeight: 700, color, minWidth: '32px', textAlign: 'right' }}>
                {(prob * 100).toFixed(0)}%
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function HitRow({ hit, budgetSelected }: { hit: ScreenHit; budgetSelected: boolean }) {
  const [expanded, setExpanded] = useState(false);
  const [admet, setAdmet] = useState<AdmetResult | null>(null);
  const [admetLoading, setAdmetLoading] = useState(false);
  const [admetError, setAdmetError] = useState<string | null>(null);

  const [toxExpanded, setToxExpanded] = useState(false);
  const [tox, setTox] = useState<ToxicityResult | null>(null);
  const [toxLoading, setToxLoading] = useState(false);
  const [toxError, setToxError] = useState<string | null>(null);

  async function toggleAdmet() {
    if (expanded) { setExpanded(false); return; }
    setExpanded(true);
    if (admet || admetLoading) return;
    setAdmetLoading(true);
    setAdmetError(null);
    try {
      const r = await apiClient.post('/pharma/admet-smiles', { smiles: hit.smiles, name: hit.id });
      setAdmet(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setAdmetError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося отримати ADMET');
    } finally {
      setAdmetLoading(false);
    }
  }

  async function toggleTox() {
    if (toxExpanded) { setToxExpanded(false); return; }
    setToxExpanded(true);
    if (tox || toxLoading) return;
    setToxLoading(true);
    setToxError(null);
    try {
      const r = await apiClient.post('/pharma/toxicity-predict', { smiles: hit.smiles });
      setTox(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setToxError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося отримати прогноз токсичності');
    } finally {
      setToxLoading(false);
    }
  }

  return (
    <div style={{ borderBottom: '1px solid var(--border-dim)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', padding: '0.55rem 0.3rem', flexWrap: 'wrap' }}>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 600, color: 'var(--text-primary)', minWidth: '55px' }}>{hit.id}</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--mint)', fontWeight: 700 }}>{hit.binding_energy_kcal_mol.toFixed(2)} ккал/моль</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>IC50 {hit.ic50_nm.toFixed(1)} нМ · pIC50 {hit.pic50}</span>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>QED {hit.qed_score}</span>
        {hit.lipinski_compliant
          ? <CheckCircle2 size={13} style={{ color: 'var(--mint)' }} />
          : <X size={13} style={{ color: 'var(--red)' }} />}
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: RISK_COLOR[hit.herg_risk] }}>hERG:{hit.herg_risk}</span>
        {hit.pains_alert.type !== 'NONE' && (
          <span title={hit.pains_alert.details.join(', ')} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--amber)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <AlertTriangle size={11} /> PAINS
          </span>
        )}
        {hit.is_pareto_optimal && (
          <span title="Парето-оптимальний хіт" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <Award size={11} /> ПАРЕТО
          </span>
        )}
        {hit.is_anomalous && (
          <span title="Статистичний викид у цій партії" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <Sparkles size={11} /> АНОМАЛІЯ
          </span>
        )}
        {budgetSelected && (
          <span title="Обрано в бюджетний набір" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.2rem', color: 'var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.55rem' }}>
            <Coins size={11} /> БЮДЖЕТ
          </span>
        )}
        <button
          onClick={toggleTox}
          style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.25rem 0.5rem', cursor: 'pointer' }}
        >
          <FlaskConical size={11} /> AQUA {toxExpanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        </button>
        <button
          onClick={toggleAdmet}
          style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', padding: '0.25rem 0.5rem', cursor: 'pointer' }}
        >
          <Beaker size={11} /> БЕЗПЕКА {expanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        </button>
      </div>
      {toxExpanded && (
        toxLoading ? (
          <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
            <Loader2 size={12} /> ЗАВАНТАЖЕННЯ ПРОГНОЗУ AQUA…
          </div>
        ) : toxError ? (
          <div style={{ padding: '0.5rem 0' }}><ErrBox msg={toxError} /></div>
        ) : tox ? (
          <Tox21Panel tox={tox} />
        ) : null
      )}
      {expanded && (
        admetLoading ? (
          <div style={{ padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
            <Loader2 size={12} /> ЗАВАНТАЖЕННЯ ADMET…
          </div>
        ) : admetError ? (
          <div style={{ padding: '0.5rem 0' }}><ErrBox msg={admetError} /></div>
        ) : admet ? (
          <AdmetPanel admet={admet} />
        ) : null
      )}
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function ScreenPage() {
  const [target, setTarget] = useState('ACE2');
  const [compoundsText, setCompoundsText] = useState(DEFAULT_COMPOUNDS);
  const [threshold, setThreshold] = useState(-7.0);
  const [paretoSelect, setParetoSelect] = useState(false);
  const [detectAnomalies, setDetectAnomalies] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScreenResult | null>(null);
  const [notFound, setNotFound] = useState<string[]>([]);

  const [exportFormat, setExportFormat] = useState<'csv' | 'tsv'>('csv');
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const [kSelect, setKSelect] = useState(3);
  const [diversityWeight, setDiversityWeight] = useState(1.0);
  const [budgetRunning, setBudgetRunning] = useState(false);
  const [budgetResult, setBudgetResult] = useState<BudgetSelectResult | null>(null);
  const [budgetError, setBudgetError] = useState<string | null>(null);

  async function runScreen() {
    const names = compoundsText.split('\n').map(s => s.trim()).filter(Boolean);
    if (names.length === 0) { setError('Введіть хоча б одну сполуку'); return; }

    setLoading(true);
    setError(null);
    setResult(null);
    setNotFound([]);
    setBudgetResult(null);
    setBudgetError(null);
    try {
      const lookupResp = await apiClient.post('/pharma-chem/batch-lookup', { molecules: names, top_n: names.length });
      const allResults: Array<{ query: string; smiles: string | null; found: boolean }> = lookupResp.data?.all_results ?? [];
      const resolved = allResults.filter(r => r.found && r.smiles);
      setNotFound(allResults.filter(r => !r.found).map(r => r.query));

      if (resolved.length === 0) {
        setError('Жодну зі сполук не вдалося знайти в PubChem');
        return;
      }

      const screenResp = await apiClient.post('/pharma/screen-smiles', {
        compounds: resolved.map(r => r.smiles),
        target_protein: target.trim() || 'unknown',
        binding_threshold_kcal: threshold,
        apply_lipinski_filter: true,
        detect_anomalies: detectAnomalies,
        pareto_select: paretoSelect,
      });
      setResult(screenResp.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setError(e?.response?.data?.detail ?? e?.message ?? 'Скринінг не вдався');
    } finally {
      setLoading(false);
    }
  }

  async function runExport() {
    if (!result || result.hits.length === 0) return;
    setExporting(true);
    setExportError(null);
    try {
      const r = await apiClient.post('/pharma/export',
        { hits: result.hits, format: exportFormat, filename: 'aqoe_screening_hits' },
        { responseType: 'blob' },
      );
      const blob = new Blob([r.data], { type: exportFormat === 'csv' ? 'text/csv' : 'text/tab-separated-values' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aqoe_screening_hits.${exportFormat}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setExportError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося експортувати');
    } finally {
      setExporting(false);
    }
  }

  async function runBudgetSelect() {
    if (!result || result.hits.length === 0) return;
    setBudgetRunning(true);
    setBudgetError(null);
    setBudgetResult(null);
    try {
      const r = await apiClient.post('/pharma/screen/select-budget', {
        hits: result.hits, k_select: kSelect, diversity_weight: diversityWeight,
      });
      setBudgetResult(r.data);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setBudgetError(e?.response?.data?.detail ?? e?.message ?? 'Не вдалося обрати бюджетний набір');
    } finally {
      setBudgetRunning(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <Target size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>ДОСЛІДИТИ</h1>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          Скринінг сполук проти білка-мішені: зв'язування, IC50, лікоподібність, ризики токсичності. Для кожного хіта — розгортання повної ADMET-безпеки.
        </p>
      </div>

      <div style={panelStyle}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>БІЛОК-МІШЕНЬ</div>
            <input value={target} onChange={e => setTarget(e.target.value)} placeholder="ACE2, EGFR, KRAS_G12C…" style={inputStyle} />
          </div>
          <div>
            <div className="section-label" style={{ marginBottom: '0.4rem' }}>ПОРІГ ЗВ&apos;ЯЗУВАННЯ (ККАЛ/МОЛЬ)</div>
            <input type="number" step="0.5" value={threshold} onChange={e => setThreshold(Number(e.target.value))} style={inputStyle} />
          </div>
        </div>
        <div style={{ marginBottom: '0.75rem' }}>
          <div className="section-label" style={{ marginBottom: '0.4rem' }}>СПОЛУКИ (НАЗВИ, ПО ОДНІЙ НА РЯДОК)</div>
          <textarea
            value={compoundsText}
            onChange={e => setCompoundsText(e.target.value)}
            rows={5}
            style={{ ...inputStyle, resize: 'vertical', fontFamily: 'var(--font-mono)' }}
          />
        </div>
        <div style={{ display: 'flex', gap: '1.25rem', marginBottom: '0.9rem', flexWrap: 'wrap' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={paretoSelect} onChange={e => setParetoSelect(e.target.checked)} />
            ПАРЕТО-ВІДБІР (звязування · QED · токсичність)
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-secondary)', cursor: 'pointer' }}>
            <input type="checkbox" checked={detectAnomalies} onChange={e => setDetectAnomalies(e.target.checked)} />
            ВИЯВЛЕННЯ АНОМАЛІЙ (потрібно ≥10 хітів)
          </label>
        </div>
        <button
          onClick={runScreen}
          disabled={loading}
          style={{
            padding: '0.65rem 1.5rem', background: 'var(--mint)', border: '1px solid var(--mint)',
            color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700,
            cursor: loading ? 'not-allowed' : 'pointer', opacity: loading ? 0.6 : 1,
            display: 'flex', alignItems: 'center', gap: '0.4rem',
          }}
        >
          {loading ? <Loader2 size={14} /> : <Target size={14} />} ЗАПУСТИТИ СКРИНІНГ
        </button>
      </div>

      {error && <ErrBox msg={error} />}

      {notFound.length > 0 && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--amber)' }}>
          Не знайдено в PubChem: {notFound.join(', ')}
        </div>
      )}

      {result && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.6rem' }}>
            {[
              { label: 'ПРОСКРИНОВАНО', value: String(result.compounds_screened) },
              { label: 'ХІТІВ ЗНАЙДЕНО', value: `${result.hits.length} (${result.hit_rate_pct}%)` },
              { label: 'КРАЩЕ ЗВ\'ЯЗУВАННЯ', value: `${result.best_binding_energy.toFixed(2)} ккал/моль` },
              { label: 'СИЛЬНОДІЮЧИХ (pIC50≥7)', value: String(result.potent_hits_count) },
            ].map(s => (
              <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.65rem 0.85rem' }}>
                <div className="section-label" style={{ fontSize: '0.52rem', marginBottom: '0.25rem' }}>{s.label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
              </div>
            ))}
          </div>

          {result.hits.length > 0 && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
                <div>
                  <div className="section-label" style={{ marginBottom: '0.4rem' }}>ЕКСПОРТ</div>
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center' }}>
                    <select value={exportFormat} onChange={e => setExportFormat(e.target.value as 'csv' | 'tsv')} style={{ ...inputStyle, width: 'auto', padding: '0.4rem 0.5rem' }}>
                      <option value="csv">CSV</option>
                      <option value="tsv">TSV</option>
                    </select>
                    <button
                      onClick={runExport}
                      disabled={exporting}
                      style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.4rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer', opacity: exporting ? 0.5 : 1 }}
                    >
                      {exporting ? <Loader2 size={12} /> : <Download size={12} />} ЗАВАНТАЖИТИ {result.hits.length} ХІТІВ
                    </button>
                  </div>
                  {exportError && <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{exportError}</div>}
                </div>

                <div>
                  <div className="section-label" style={{ marginBottom: '0.4rem' }}>БЮДЖЕТНИЙ ВІДБІР (K-ІЗ-N)</div>
                  <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'center', flexWrap: 'wrap' }}>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>K:</label>
                    <input type="number" min={1} max={result.hits.length} value={kSelect} onChange={e => setKSelect(Number(e.target.value))} style={{ ...inputStyle, width: '55px', padding: '0.4rem 0.5rem' }} />
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>Різноманітність:</label>
                    <input type="number" min={0} max={100} step={0.5} value={diversityWeight} onChange={e => setDiversityWeight(Number(e.target.value))} style={{ ...inputStyle, width: '55px', padding: '0.4rem 0.5rem' }} />
                    <button
                      onClick={runBudgetSelect}
                      disabled={budgetRunning || kSelect > result.hits.length}
                      style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', padding: '0.4rem 0.7rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, cursor: 'pointer', opacity: (budgetRunning || kSelect > result.hits.length) ? 0.5 : 1 }}
                    >
                      {budgetRunning ? <Loader2 size={12} /> : <Coins size={12} />} ОБРАТИ
                    </button>
                  </div>
                  {budgetError && <div style={{ marginTop: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--red)' }}>{budgetError}</div>}
                  {budgetResult && (
                    <div style={{ marginTop: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: budgetResult.is_feasible ? 'var(--mint)' : 'var(--amber)' }}>
                      Обрано {budgetResult.selected_ids.length} з {budgetResult.compounds_considered} · енергія {budgetResult.energy.toFixed(3)} ·
                      середня схожість {budgetResult.mean_pairwise_similarity.toFixed(3)} · {budgetResult.elapsed_ms.toFixed(1)} мс
                      {!budgetResult.is_feasible && ' · НЕ ДОПУСТИМО'}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          <div style={panelStyle}>
            <div className="section-label" style={{ marginBottom: '0.5rem' }}>ХІТИ (відсортовано за силою зв&apos;язування)</div>
            {result.hits.length === 0 ? (
              <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                Жодна сполука не перетнула поріг зв&apos;язування — спробуйте менш суворий поріг
              </div>
            ) : (
              <div>
                {result.hits.map(hit => (
                  <HitRow key={hit.id} hit={hit} budgetSelected={budgetResult?.selected_ids.includes(hit.id) ?? false} />
                ))}
              </div>
            )}
          </div>

          <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.56rem', color: 'var(--text-dim)' }}>
            Обчислено за {result.computation_time_ms.toFixed(1)} мс · {result.quantum_engine}
          </div>
        </>
      )}
    </div>
  );
}
