'use client';

import { useState, useEffect } from 'react';
import {
  AlertCircle,
  BarChart2,
  CheckCircle,
  Download,
  Loader2,
  PieChart,
  Shield,
  TrendingDown,
  TrendingUp,
  Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';
import { DonutChart, SparkLine, GaugeArc } from '@/components/module/MiniChart';
import type { DonutSegment } from '@/components/module/MiniChart';

// ─── Result types (matching actual backend responses) ─────────────────────────

interface FraudResult {
  status: string;
  quantum_engine: string;
  transactions_analyzed: number;
  qubits_used: number;
  flagged_count: number;
  results: Array<{
    tx_id: string;
    risk_score: number;
    is_flagged: boolean;
    risk_factors: string[];
    decision_time_ms: number;
  }>;
  detection_accuracy_pct: number;
  avg_decision_time_ms: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface PortfolioResult {
  status: string;
  quantum_engine: string;
  assets_analyzed: number;
  qubits_used: number;
  optimal_allocation: Array<{
    symbol: string;
    weight_pct: number;
    expected_return_pct: number;
    volatility_pct: number;
    sector: string;
    budget_allocated: number;
  }>;
  expected_return_pct: number;
  portfolio_volatility_pct: number;
  sharpe_ratio: number;
  max_drawdown_pct: number;
  return_improvement_pct: number;
  risk_reduction_pct: number;
  computation_time_ms: number;
  confidence: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface RiskResult {
  status: string;
  quantum_engine: string;
  positions_count: number;
  qubits_used: number;
  var_1d: number;
  var_10d: number;
  cvar_pct: number;
  portfolio_beta: number;
  concentration_risk_score: number;
  risk_rating: string;
  recommendations: string[];
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface BSMResult {
  status: string;
  quantum_engine: string;
  option_price: number;
  call_price: number;
  put_price: number;
  d1: number;
  d2: number;
  n_d1: number;
  n_d2: number;
  intrinsic_value: number;
  time_value: number;
  greeks: { delta: number; gamma: number; vega: number; theta: number; rho: number };
  implied_vol_annualized_pct: number;
  moneyness: string;
  aqoe_vol_correction: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface FixedIncomeResult {
  status: string;
  quantum_engine: string;
  bond_price: number;
  ytm_pct: number;
  current_yield_pct: number;
  macaulay_duration_years: number;
  modified_duration: number;
  convexity: number;
  dv01: number;
  price_change_plus100bps: number;
  price_change_minus100bps: number;
  z_spread_bps: number;
  accrued_interest: number;
  clean_price: number;
  aqoe_credit_correction_bps: number;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

interface CreditRiskResult {
  status: string;
  quantum_engine: string;
  pd_pct: number;
  lgd_pct: number;
  ead: number;
  expected_loss: number;
  rwa: number;
  internal_rating: string;
  altman_zscore: number;
  capital_requirement: number;
  loan_to_collateral_pct: number;
  aqoe_macro_correction_pct: number;
  risk_band: string;
  interpretation: string;
  computation_time_ms: number;
  precision_proof?: { amplitude: number; certainty: string };
}

// ─── Synthetic data generators ────────────────────────────────────────────────

function genTransactions(n: number) {
  return Array.from({ length: Math.min(n, 1000) }, (_, i) => {
    const h = ((i * 2654435761) >>> 0) % 65536;
    return {
      tx_id: `tx-${i + 1}`,
      amount: 10 + (h % 500) * 20,
      hour_of_day: h % 24,
      is_online: h % 3 === 0,
      velocity_1h: h % 8,
      velocity_24h: h % 25,
    };
  });
}

const ASSET_SYMBOLS = [
  'AAPL','MSFT','GOOGL','AMZN','NVDA','META','TSLA','BRK','JPM','V',
  'JNJ','UNH','MA','PG','HD','CVX','MRK','ABBV','PEP','KO',
  'BAC','AVGO','COST','TMO','MCD','ACN','QCOM','TXN','DHR','LIN',
  'ADBE','NEE','PM','ORCL','HON','AMGN','IBM','GE','RTX','CAT',
];

function genAssets(n: number, budget: number) {
  const count = Math.max(2, Math.min(n, ASSET_SYMBOLS.length));
  return {
    assets: Array.from({ length: count }, (_, i) => ({
      symbol: ASSET_SYMBOLS[i % ASSET_SYMBOLS.length],
      expected_return_pct: 5 + (i * 7 + 3) % 20,
      volatility_pct: 10 + (i * 11 + 5) % 25,
      current_price: 50 + (i * 37) % 500,
      sector: ['tech', 'finance', 'health', 'energy', 'consumer'][i % 5],
    })),
    budget,
  };
}

function genPositions(n: number, portfolioValue: number) {
  const count = Math.max(1, Math.min(n, 50));
  const weight = 100 / count;
  return {
    positions: Array.from({ length: count }, (_, i) => ({
      symbol: ASSET_SYMBOLS[i % ASSET_SYMBOLS.length],
      weight_pct: Math.round(weight * 100) / 100,
      volatility_pct: 10 + (i * 11 + 5) % 25,
      beta: 0.5 + ((i * 7) % 20) * 0.1,
    })),
    portfolio_value: portfolioValue,
    confidence_level_pct: 95.0,
  };
}

function thresholdToSensitivity(t: number): 'low' | 'balanced' | 'high' {
  if (t <= 0.35) return 'high';
  if (t >= 0.70) return 'low';
  return 'balanced';
}

function riskTolToProfile(t: number): 'conservative' | 'moderate' | 'aggressive' {
  if (t <= 0.10) return 'conservative';
  if (t >= 0.35) return 'aggressive';
  return 'moderate';
}

// ─── Shared styles ────────────────────────────────────────────────────────────

const ACCENT = 'var(--amber)';

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
  display: 'flex',
  flexDirection: 'column',
  gap: '1rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-elevated)',
  border: '1px solid var(--border)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.75rem',
  padding: '0.45rem 0.6rem',
  outline: 'none',
  boxSizing: 'border-box' as const,
};

const btnStyle: React.CSSProperties = {
  width: '100%',
  padding: '0.65rem 1.25rem',
  background: 'transparent',
  border: `1px solid ${ACCENT}`,
  color: ACCENT,
  fontFamily: 'var(--font-mono)',
  fontSize: '0.65rem',
  fontWeight: 700,
  letterSpacing: '0.06em',
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: '0.5rem',
};

const btnDisabledStyle: React.CSSProperties = { ...btnStyle, opacity: 0.5, cursor: 'not-allowed' };

// ─── Shared UI atoms ─────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: 'green' | 'red' | 'neutral';
}) {
  const valueColor =
    accent === 'green' ? 'var(--mint)' :
    accent === 'red' ? 'var(--red)' :
    'var(--text-primary)';

  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{label}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: valueColor }}>{value}</p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{sub}</p>}
    </div>
  );
}

function CompetitiveEdge() {
  const items = [
    { label: 'Pricing', ours: '$299/mo', theirs: '$25K/seat/yr' },
    { label: 'Portfolio opt.', ours: 'O(1) real-time', theirs: 'Batch overnight' },
    { label: 'Compliance', ours: 'MiFID II + Basel III', theirs: 'Manual process' },
    { label: 'Crypto', ours: 'Post-quantum', theirs: 'Pre-quantum RSA' },
  ] as const;

  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${ACCENT}`, padding: '1rem 1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
        <TrendingUp size={16} style={{ color: ACCENT }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>vs Bloomberg Terminal</span>
        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>
          MiFID II + Basel III Ready
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', textAlign: 'center' }}>
        {items.map(c => (
          <div key={c.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem' }}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{c.label}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT }}>{c.ours}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textDecoration: 'line-through' }}>{c.theirs}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Tab: Fraud Detection ────────────────────────────────────────────────────

function FraudTab({
  onResult,
}: {
  onResult: (r: FraudResult, verifyInfo: { verified: boolean; certainty: number; engine: string; certId?: string }) => void;
}) {
  const pipeline = usePipeline<FraudResult>();
  const { state } = pipeline;

  const [nTx, setNTx] = useState(10000);
  const [qubits, setQubits] = useState(512);
  const [threshold, setThreshold] = useState(0.5);

  const busy =
    state.phase === 'computing' ||
    state.phase === 'verifying' ||
    state.phase === 'certifying';

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    const transactions = genTransactions(nTx);
    const sensitivity = thresholdToSensitivity(threshold);
    await pipeline.run(
      () =>
        apiClient
          .post('/finance/fraud', { transactions, sensitivity })
          .then(r => r.data),
      {
        taskType: 'finance_fraud',
        module: 'finance',
        operation: 'fraud',
        params: { n_transactions: nTx },
      },
    );
  }

  const result = state.result?.compute ?? null;
  const fraudRatePct = result
    ? (result.flagged_count / result.transactions_analyzed) * 100
    : 0;
  const fraudRateHigh = fraudRatePct > 1;

  useEffect(() => {
    if (state.phase === 'done' && result) {
      onResult(result, {
        verified: state.result?.verify?.verified ?? false,
        certainty: state.result?.verify?.certainty ?? 0,
        engine: result.quantum_engine,
        certId: state.result?.verify?.certificate_id,
      });
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.phase]);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <form onSubmit={handleRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Fraud Detection</p>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Transactions</label>
            <input
              type="number" min={10} max={10000} value={nTx}
              onChange={e => setNTx(Number(e.target.value))}
              style={inputStyle}
            />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Range: 10 – 10,000</p>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>
              Fraud Threshold: {threshold.toFixed(2)} ({thresholdToSensitivity(threshold)})
            </label>
            <input
              type="range" min={0.1} max={0.9} step={0.05} value={threshold}
              onChange={e => setThreshold(Number(e.target.value))}
              style={{ width: '100%', accentColor: ACCENT } as React.CSSProperties}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
              <span>High sensitivity (0.1)</span>
              <span>Low sensitivity (0.9)</span>
            </div>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
            <select value={qubits} onChange={e => setQubits(Number(e.target.value))} style={inputStyle}>
              {[128, 256, 512, 1023].map(q => (
                <option key={q} value={q}>{q} qubits</option>
              ))}
            </select>
          </div>

          <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
            {busy ? (
              <><Loader2 size={14} />Running…</>
            ) : (
              <><Shield size={14} />Detect Fraud</>
            )}
          </button>
        </form>

        <CompetitiveEdge />
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}

        {state.phase === 'error' && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={14} style={{ flexShrink: 0 }} />
            {state.error}
          </div>
        )}

        {state.result && (
          <>
            <VerificationBadge verify={state.result.verify} />

            {result && (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Analysis Results</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                    {result.quantum_engine}
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Transactions Analyzed" value={result.transactions_analyzed.toLocaleString()} />
                  <StatCard
                    label="Fraud Detected"
                    value={result.flagged_count.toLocaleString()}
                    sub={`${fraudRatePct.toFixed(2)}% fraud rate`}
                    accent={fraudRateHigh ? 'red' : 'neutral'}
                  />
                  <StatCard label="Detection Accuracy" value={`${result.detection_accuracy_pct.toFixed(2)}%`} accent="green" />
                  <StatCard label="Avg Decision Time" value={`${result.avg_decision_time_ms.toFixed(3)} ms`} />
                  <StatCard label="Compute Time" value={`${result.computation_time_ms.toFixed(1)} ms`} />
                  <StatCard label="Qubits Used" value={result.qubits_used.toLocaleString()} />
                </div>

                {fraudRateHigh && (
                  <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
                    <AlertCircle size={14} style={{ flexShrink: 0 }} />
                    Fraud rate exceeds 1% — elevated risk detected.
                  </div>
                )}

                <button
                  onClick={() => {
                    const blob = new Blob([JSON.stringify(state.result, null, 2)], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `fraud-report-${Date.now()}.json`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    URL.revokeObjectURL(url);
                  }}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: '1px solid var(--border)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.45rem 0.75rem' }}
                >
                  <Download size={14} />
                  Export JSON
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Portfolio Optimization ─────────────────────────────────────────────

function PortfolioTab({
  onResult,
}: {
  onResult: (r: PortfolioResult, verifyInfo: { verified: boolean; certainty: number; engine: string; certId?: string }) => void;
}) {
  const pipeline = usePipeline<PortfolioResult>();
  const { state } = pipeline;

  const [nAssets, setNAssets] = useState(10);
  const [riskTol, setRiskTol] = useState(0.15);
  const [budget, setBudget] = useState(1000000);
  const [qubits, setQubits] = useState(512);

  const busy =
    state.phase === 'computing' ||
    state.phase === 'verifying' ||
    state.phase === 'certifying';

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    const { assets } = genAssets(nAssets, budget);
    const risk_tolerance = riskTolToProfile(riskTol);
    await pipeline.run(
      () =>
        apiClient
          .post('/finance/portfolio', { assets, budget, risk_tolerance })
          .then(r => r.data),
      {
        taskType: 'finance_portfolio',
        module: 'finance',
        operation: 'portfolio',
        params: { n_assets: nAssets },
      },
    );
  }

  const result = state.result?.compute ?? null;
  const topWeights = (result?.optimal_allocation ?? [])
    .slice()
    .sort((a, b) => b.weight_pct - a.weight_pct)
    .slice(0, 5);

  useEffect(() => {
    if (state.phase === 'done' && result) {
      onResult(result, {
        verified: state.result?.verify?.verified ?? false,
        certainty: state.result?.verify?.certainty ?? 0,
        engine: result.quantum_engine,
        certId: state.result?.verify?.certificate_id,
      });
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.phase]);

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <form onSubmit={handleRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Portfolio Optimization</p>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Number of Assets</label>
            <input
              type="number" min={2} max={40} value={nAssets}
              onChange={e => setNAssets(Number(e.target.value))}
              style={inputStyle}
            />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Range: 2 – 40</p>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Budget (USD)</label>
            <input
              type="number" min={1000} value={budget}
              onChange={e => setBudget(Number(e.target.value))}
              style={inputStyle}
            />
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>
              Risk Tolerance: {riskTol.toFixed(2)} ({riskTolToProfile(riskTol)})
            </label>
            <input
              type="range" min={0.05} max={0.5} step={0.05} value={riskTol}
              onChange={e => setRiskTol(Number(e.target.value))}
              style={{ width: '100%', accentColor: ACCENT } as React.CSSProperties}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
              <span>Conservative (0.05)</span>
              <span>Aggressive (0.50)</span>
            </div>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
            <select value={qubits} onChange={e => setQubits(Number(e.target.value))} style={inputStyle}>
              {[128, 256, 512, 1023].map(q => (
                <option key={q} value={q}>{q} qubits</option>
              ))}
            </select>
          </div>

          <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
            {busy ? (
              <><Loader2 size={14} />Optimizing…</>
            ) : (
              <><PieChart size={14} />Optimize Portfolio</>
            )}
          </button>
        </form>

        <CompetitiveEdge />
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}

        {state.phase === 'error' && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={14} style={{ flexShrink: 0 }} />
            {state.error}
          </div>
        )}

        {state.result && (
          <>
            <VerificationBadge verify={state.result.verify} />

            {result && (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Optimal Portfolio</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                    {result.quantum_engine}
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Assets" value={result.assets_analyzed.toString()} />
                  <StatCard label="Expected Return" value={`${result.expected_return_pct.toFixed(2)}%`} accent="green" />
                  <StatCard label="Portfolio Volatility" value={`${result.portfolio_volatility_pct.toFixed(2)}%`} accent="red" />
                  <StatCard label="Sharpe Ratio" value={result.sharpe_ratio.toFixed(3)} accent="green" />
                  <StatCard label="Max Drawdown" value={`-${result.max_drawdown_pct.toFixed(2)}%`} accent="red" />
                  <StatCard label="Return Improvement" value={`+${result.return_improvement_pct.toFixed(2)}%`} accent="green" />
                </div>

                {topWeights.length > 0 && (
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.75rem' }}>Top 5 Allocations</p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {topWeights.map(w => (
                        <div key={w.symbol} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '4rem', flexShrink: 0 }}>
                            {w.symbol}
                          </span>
                          <div style={{ flex: 1, background: 'var(--bg-void)', height: '0.375rem', border: '1px solid var(--border)' }}>
                            <div
                              style={{ background: ACCENT, height: '100%', width: `${Math.min(w.weight_pct, 100).toFixed(1)}%`, transition: 'width 0.7s' }}
                            />
                          </div>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', width: '3rem', textAlign: 'right', flexShrink: 0 }}>
                            {w.weight_pct.toFixed(1)}%
                          </span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '5rem', textAlign: 'right', flexShrink: 0 }}>
                            +{w.expected_return_pct.toFixed(1)}% ret
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <button
                  onClick={() => {
                    const blob = new Blob([JSON.stringify(state.result, null, 2)], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `portfolio-${Date.now()}.json`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    URL.revokeObjectURL(url);
                  }}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: '1px solid var(--border)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.45rem 0.75rem' }}
                >
                  <Download size={14} />
                  Export JSON
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Risk Assessment ─────────────────────────────────────────────────────

function RiskTab({
  onResult,
}: {
  onResult: (r: RiskResult, verifyInfo: { verified: boolean; certainty: number; engine: string; certId?: string }) => void;
}) {
  const pipeline = usePipeline<RiskResult>();
  const { state } = pipeline;

  const [portValue, setPortValue] = useState(1000000);
  const [nPositions, setNPositions] = useState(10);
  const [qubits, setQubits] = useState(512);

  const busy =
    state.phase === 'computing' ||
    state.phase === 'verifying' ||
    state.phase === 'certifying';

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    const body = genPositions(nPositions, portValue);
    await pipeline.run(
      () => apiClient.post('/finance/risk', body).then(r => r.data),
      {
        taskType: 'finance_risk',
        module: 'finance',
        operation: 'risk',
        params: { portfolio_value: portValue },
      },
    );
  }

  const result = state.result?.compute ?? null;

  useEffect(() => {
    if (state.phase === 'done' && result) {
      onResult(result, {
        verified: state.result?.verify?.verified ?? false,
        certainty: state.result?.verify?.certainty ?? 0,
        engine: result.quantum_engine,
        certId: state.result?.verify?.certificate_id,
      });
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.phase]);

  function fmtUSD(n: number | undefined) {
    if (n === undefined || n === null) return '—';
    const abs = Math.abs(n);
    if (abs >= 1_000_000) return `$${(n / 1_000_000).toFixed(2)}M`;
    if (abs >= 1_000) return `$${(n / 1_000).toFixed(1)}K`;
    return `$${n.toFixed(0)}`;
  }

  const ratingColor =
    result?.risk_rating === 'LOW' ? 'var(--mint)' :
    result?.risk_rating === 'MODERATE' ? ACCENT :
    'var(--red)';

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <form onSubmit={handleRun} style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Risk Assessment</p>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Portfolio Value (USD)</label>
            <input
              type="number" min={1000} value={portValue}
              onChange={e => setPortValue(Number(e.target.value))}
              style={inputStyle}
            />
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Positions / Assets</label>
            <input
              type="number" min={1} max={50} value={nPositions}
              onChange={e => setNPositions(Number(e.target.value))}
              style={inputStyle}
            />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Range: 1 – 50</p>
          </div>

          <div>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Qubits</label>
            <select value={qubits} onChange={e => setQubits(Number(e.target.value))} style={inputStyle}>
              {[128, 256, 512, 1023].map(q => (
                <option key={q} value={q}>{q} qubits</option>
              ))}
            </select>
          </div>

          <button type="submit" disabled={busy} style={busy ? btnDisabledStyle : btnStyle}>
            {busy ? (
              <><Loader2 size={14} />Computing…</>
            ) : (
              <><BarChart2 size={14} />Assess Risk</>
            )}
          </button>
        </form>

        <CompetitiveEdge />
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {state.phase !== 'idle' && <PipelineProgress steps={state.steps} />}

        {state.phase === 'error' && (
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
            <AlertCircle size={14} style={{ flexShrink: 0 }} />
            {state.error}
          </div>
        )}

        {state.result && (
          <>
            <VerificationBadge verify={state.result.verify} />

            {result && (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Risk Report</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: ratingColor, marginLeft: 'auto' }}>
                    {result.risk_rating}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>
                    {result.quantum_engine}
                  </span>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="VaR 1-day (95%)" value={fmtUSD(result.var_1d)} accent="red" />
                  <StatCard label="VaR 10-day (Basel)" value={fmtUSD(result.var_10d)} accent="red" />
                  <StatCard label="CVaR %" value={`${result.cvar_pct.toFixed(4)}%`} accent="red" />
                  <StatCard label="Portfolio Beta" value={result.portfolio_beta.toFixed(3)} />
                  <StatCard
                    label="Concentration Risk"
                    value={result.concentration_risk_score.toFixed(4)}
                    accent={result.concentration_risk_score > 0.3 ? 'red' : 'neutral'}
                  />
                  <StatCard label="Positions" value={result.positions_count.toString()} />
                </div>

                {result.recommendations.length > 0 && (
                  <div style={{ background: 'rgba(245,158,11,0.05)', border: `1px solid ${ACCENT}`, padding: '0.75rem' }}>
                    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem' }}>
                      <TrendingDown size={14} style={{ color: ACCENT, flexShrink: 0, marginTop: '0.1rem' }} />
                      <div>
                        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: ACCENT, marginBottom: '0.25rem' }}>
                          Recommendations
                        </p>
                        <ul style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, display: 'flex', flexDirection: 'column', gap: '0.15rem', listStyle: 'none', padding: 0 }}>
                          {result.recommendations.slice(0, 3).map((r, i) => (
                            <li key={i}>• {r}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  </div>
                )}

                <button
                  onClick={() => {
                    const blob = new Blob([JSON.stringify(state.result, null, 2)], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `risk-report-${Date.now()}.json`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    URL.revokeObjectURL(url);
                  }}
                  style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: '1px solid var(--border)', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.45rem 0.75rem' }}
                >
                  <Download size={14} />
                  Export JSON
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Quick Templates ─────────────────────────────────────────────────────

interface Template {
  id: string;
  title: string;
  description: string;
  tab: 'fraud' | 'portfolio' | 'risk';
  icon: React.ReactNode;
  tag: string;
}

const TEMPLATES: Template[] = [
  {
    id: 'nasdaq10',
    title: 'NASDAQ Top 10 Portfolio',
    description: '10 assets · aggressive · $1M budget · max return strategy',
    tab: 'portfolio',
    icon: <TrendingUp size={16} />,
    tag: 'Portfolio',
  },
  {
    id: 'crypto50k',
    title: 'Crypto Fraud Scan 5K txn',
    description: '5,000 transactions · high sensitivity · balanced threshold',
    tab: 'fraud',
    icon: <Shield size={16} />,
    tag: 'Fraud',
  },
  {
    id: 'bondrisk',
    title: 'Multi-Asset Risk Profile',
    description: '20 positions · $500K portfolio · Basel III VaR 95%',
    tab: 'risk',
    icon: <BarChart2 size={16} />,
    tag: 'Risk',
  },
  {
    id: 'esgport',
    title: 'Balanced ESG Portfolio',
    description: '8 assets · moderate risk · $250K budget · conservative strategy',
    tab: 'portfolio',
    icon: <PieChart size={16} />,
    tag: 'Portfolio',
  },
];

function TemplatesTab({ onNavigate }: { onNavigate?: (tab: string) => void }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
        Quick-start templates — click to navigate to the corresponding tab.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
        {TEMPLATES.map(t => (
          <button
            key={t.id}
            onClick={() => onNavigate?.(t.tab)}
            style={{ textAlign: 'left', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.25rem' }}>
              <span style={{ color: ACCENT }}>
                {t.icon}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.1rem 0.4rem', fontWeight: 700 }}>
                {t.tag}
              </span>
            </div>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>{t.title}</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.4 }}>{t.description}</p>
          </button>
        ))}
      </div>
    </div>
  );
}

// ─── Tab: Analytics & Charts ──────────────────────────────────────────────────

const PORTFOLIO_COLORS = [
  '#f59e0b', '#10b981', '#6366f1', '#ef4444', '#8b5cf6',
  '#06b6d4', '#f97316', '#84cc16', '#ec4899', '#14b8a6',
];

function RiskHeatmap({ riskScore }: { riskScore: number }) {
  const cells = Array.from({ length: 16 }, (_, i) => {
    const row = Math.floor(i / 4);
    const col = i % 4;
    const diag = (row + (3 - col)) / 6;
    const intensity = Math.min(1, diag * riskScore * 2.5);
    return { row, col, intensity };
  });

  return (
    <div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.5rem', fontWeight: 700 }}>Risk Heatmap (Basel III grid)</p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.25rem', width: 120 }}>
        {cells.map((c, i) => {
          const r = Math.round(239 * c.intensity);
          const g = Math.round(68 * (1 - c.intensity) * 0.5);
          const b = Math.round(68 * (1 - c.intensity) * 0.5);
          return (
            <div
              key={i}
              style={{
                height: 24,
                backgroundColor: `rgb(${r}, ${g + 20}, ${b + 20})`,
                opacity: 0.2 + c.intensity * 0.8,
              }}
              title={`intensity ${(c.intensity * 100).toFixed(0)}%`}
            />
          );
        })}
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.25rem', width: 120 }}>
        <span>Low</span>
        <span>High</span>
      </div>
    </div>
  );
}

function AnalyticsTab({
  fraudResult,
  portfolioResult,
  riskResult,
  certaintySeries,
}: {
  fraudResult: FraudResult | null;
  portfolioResult: PortfolioResult | null;
  riskResult: RiskResult | null;
  certaintySeries: number[];
}) {
  const donutSegments: DonutSegment[] = portfolioResult
    ? portfolioResult.optimal_allocation.slice(0, 8).map((w, i) => ({
        label: w.symbol,
        value: w.weight_pct / 100,
        color: PORTFOLIO_COLORS[i % PORTFOLIO_COLORS.length],
      }))
    : [];

  const fraudRatePct = fraudResult
    ? (fraudResult.flagged_count / fraudResult.transactions_analyzed) * 100
    : 0;
  const riskScore = riskResult?.concentration_risk_score ?? 0;

  const hasData = fraudResult || portfolioResult || riskResult;

  if (!hasData) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: '4rem 0', gap: '0.75rem', textAlign: 'center' }}>
        <Zap size={32} style={{ color: ACCENT, opacity: 0.4 }} />
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Run a computation to see analytics</p>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
          Charts appear here after at least one fraud, portfolio, or risk calculation.
        </p>
      </div>
    );
  }

  const ratingColor =
    riskResult?.risk_rating === 'LOW' ? 'var(--mint)' :
    riskResult?.risk_rating === 'MODERATE' ? ACCENT :
    'var(--red)';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1.25rem' }}>
        {portfolioResult && donutSegments.length > 0 && (
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Portfolio Weight Distribution</p>
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
              <DonutChart
                segments={donutSegments}
                size={90}
                centerValue={`${portfolioResult.assets_analyzed}`}
                centerLabel="assets"
              />
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.375rem' }}>
                {donutSegments.slice(0, 5).map((seg, i) => (
                  <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                    <div style={{ width: '0.625rem', height: '0.625rem', flexShrink: 0, backgroundColor: seg.color }} />
                    <span style={{ color: 'var(--text-dim)' }}>{seg.label}</span>
                    <span style={{ color: 'var(--text-primary)', marginLeft: 'auto' }}>
                      {(seg.value * 100).toFixed(1)}%
                    </span>
                  </div>
                ))}
                {donutSegments.length > 5 && (
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                    +{donutSegments.length - 5} more
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        {certaintySeries.length >= 2 && (
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>
              HoloMisha Ψ Certainty Trend
            </p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Last {certaintySeries.length} computations</p>
            <SparkLine values={certaintySeries} width={200} height={50} color={ACCENT} showDots />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
              <span>{(Math.min(...certaintySeries) * 100).toFixed(1)}%</span>
              <span>latest: {(certaintySeries[certaintySeries.length - 1] * 100).toFixed(1)}%</span>
              <span>{(Math.max(...certaintySeries) * 100).toFixed(1)}%</span>
            </div>
          </div>
        )}

        {fraudResult && (
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Fraud Risk Gauge</p>
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
              <GaugeArc
                value={Math.min((fraudRatePct / 100) * 10, 1)}
                color={fraudRatePct > 1 ? 'var(--red)' : ACCENT}
                size={90}
                label="fraud rate"
              />
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>Fraud rate</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: ACCENT }}>
                    {fraudRatePct.toFixed(2)}%
                  </p>
                </div>
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>Flagged</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--red)' }}>
                    {fraudResult.flagged_count.toLocaleString()}
                  </p>
                </div>
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>Accuracy</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--mint)' }}>
                    {fraudResult.detection_accuracy_pct.toFixed(1)}%
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {riskResult && (
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Risk Exposure Map</p>
            <RiskHeatmap riskScore={riskScore} />
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', marginTop: '0.75rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>Concentration risk</span>
                <span style={{ color: 'var(--text-primary)' }}>{riskResult.concentration_risk_score.toFixed(4)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>Beta</span>
                <span style={{ color: ACCENT }}>{riskResult.portfolio_beta.toFixed(3)}</span>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                <span style={{ color: 'var(--text-dim)' }}>Rating</span>
                <span style={{ color: ratingColor, fontWeight: 700 }}>{riskResult.risk_rating}</span>
              </div>
            </div>
          </div>
        )}

        {portfolioResult && (
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Portfolio Metrics</p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {[
                { label: 'Sharpe Ratio', value: portfolioResult.sharpe_ratio.toFixed(3), good: true },
                { label: 'Expected Return', value: `${portfolioResult.expected_return_pct.toFixed(2)}%`, good: true },
                { label: 'Volatility', value: `${portfolioResult.portfolio_volatility_pct.toFixed(2)}%`, good: false },
                { label: 'Max Drawdown', value: `-${portfolioResult.max_drawdown_pct.toFixed(2)}%`, good: false },
                { label: 'Risk Reduction', value: `${portfolioResult.risk_reduction_pct.toFixed(2)}%`, good: true },
              ].map(m => (
                <div key={m.label} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{m.label}</span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: m.good ? 'var(--mint)' : 'var(--red)' }}>
                    {m.value}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Black-Scholes Options Pricer ───────────────────────────────────────

const OPTION_TYPES = ['call', 'put', 'straddle', 'strangle'] as const;

const BSM_TEMPLATES: Array<{ label: string; underlying: number; strike: number; rate: number; vol: number; days: number; type: typeof OPTION_TYPES[number]; div: number }> = [
  { label: 'NVDA ATM Call (90d)', underlying: 850, strike: 850, rate: 5.25, vol: 45, days: 90, type: 'call', div: 0.03 },
  { label: 'SPY Put Hedge (30d)', underlying: 520, strike: 500, rate: 5.25, vol: 18, days: 30, type: 'put', div: 1.3 },
  { label: 'BTC Straddle ATM (7d)', underlying: 65000, strike: 65000, rate: 5.0, vol: 80, days: 7, type: 'straddle', div: 0 },
  { label: 'Укртелеком Call (60d)', underlying: 100, strike: 105, rate: 20, vol: 35, days: 60, type: 'call', div: 0 },
];

function BlackScholesTab({ onResult }: { onResult: (r: BSMResult) => void }) {
  const [underlying, setUnderlying] = useState(850);
  const [strike, setStrike] = useState(850);
  const [rate, setRate] = useState(5.25);
  const [vol, setVol] = useState(45);
  const [days, setDays] = useState(90);
  const [optType, setOptType] = useState<typeof OPTION_TYPES[number]>('call');
  const [div, setDiv] = useState(0.03);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BSMResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  function applyTemplate(t: typeof BSM_TEMPLATES[0]) {
    setUnderlying(t.underlying);
    setStrike(t.strike);
    setRate(t.rate);
    setVol(t.vol);
    setDays(t.days);
    setOptType(t.type);
    setDiv(t.div);
  }

  async function run() {
    setLoading(true); setError(null);
    try {
      const r = await apiClient.post('/finance/blackscholes', {
        underlying_price: underlying,
        strike_price: strike,
        risk_free_rate_pct: rate,
        volatility_pct: vol,
        time_to_expiry_days: days,
        option_type: optType,
        dividend_yield_pct: div,
      });
      setResult(r.data);
      onResult(r.data);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string };
      setError(err?.response?.data?.detail ?? err?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  }

  const moneynessBadgeColor = result
    ? result.moneyness === 'ITM' ? 'var(--mint)' : result.moneyness === 'OTM' ? 'var(--red)' : ACCENT
    : ACCENT;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT, marginBottom: '1rem', letterSpacing: '0.05em' }}>
            BLACK-SCHOLES PARAMETERS
          </p>
          {[
            { label: 'Underlying Price (S) $', val: underlying, set: setUnderlying, min: 0.01, step: 1 },
            { label: 'Strike Price (K) $', val: strike, set: setStrike, min: 0.01, step: 1 },
            { label: 'Risk-free Rate (%)', val: rate, set: setRate, min: 0, max: 50, step: 0.01 },
            { label: 'Implied Volatility σ (%)', val: vol, set: setVol, min: 0.1, max: 500, step: 0.1 },
            { label: 'Days to Expiry', val: days, set: setDays, min: 1, max: 3650, step: 1 },
            { label: 'Dividend Yield (%)', val: div, set: setDiv, min: 0, max: 50, step: 0.01 },
          ].map(f => (
            <div key={f.label} style={{ marginBottom: '0.65rem' }}>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{f.label}</label>
              <input type="number" value={f.val} min={f.min} max={f.max} step={f.step}
                onChange={e => f.set(Number(e.target.value))} style={inputStyle} />
            </div>
          ))}
          <div style={{ marginBottom: '0.65rem' }}>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>Option Type</label>
            <select value={optType} onChange={e => setOptType(e.target.value as typeof OPTION_TYPES[number])} style={inputStyle}>
              {OPTION_TYPES.map(t => <option key={t} value={t}>{t.charAt(0).toUpperCase() + t.slice(1)}</option>)}
            </select>
          </div>
          {error && (
            <div style={{ display: 'flex', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
              <AlertCircle size={14} /><span>{error}</span>
            </div>
          )}
          <button onClick={run} disabled={loading} style={loading ? btnDisabledStyle : btnStyle}>
            {loading ? <><Loader2 size={14} />Computing…</> : <><Zap size={14} />Price Options</>}
          </button>
        </div>
        <div style={{ ...panelStyle, gap: '0.5rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.5rem' }}>QUICK TEMPLATES</p>
          {BSM_TEMPLATES.map(t => (
            <button key={t.label} onClick={() => applyTemplate(t)}
              style={{ ...btnStyle, border: '1px solid var(--border)', color: 'var(--text-dim)', fontSize: '0.6rem', padding: '0.4rem 0.75rem' }}
              onMouseEnter={e => (e.currentTarget.style.borderColor = ACCENT)}
              onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {result ? (
          <>
            <div style={{ ...panelStyle, gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
                <CheckCircle size={18} style={{ color: ACCENT }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  {optType.charAt(0).toUpperCase() + optType.slice(1)} — {result.moneyness}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.1rem 0.5rem', border: `1px solid ${moneynessBadgeColor}`, color: moneynessBadgeColor, fontWeight: 700, marginLeft: 'auto' }}>
                  {result.moneyness}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.quantum_engine}</span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="Option Price" value={`$${result.option_price.toFixed(4)}`} accent="green" />
                <StatCard label="Call Price" value={`$${result.call_price.toFixed(4)}`} />
                <StatCard label="Put Price" value={`$${result.put_price.toFixed(4)}`} />
                <StatCard label="Intrinsic Value" value={`$${result.intrinsic_value.toFixed(4)}`} sub={`TV $${result.time_value.toFixed(4)}`} />
              </div>
            </div>
            <div style={panelStyle}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>GREEKS (Δ Γ ν Θ ρ)</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '0.5rem' }}>
                {([
                  ['Δ Delta', result.greeks.delta.toFixed(6)],
                  ['Γ Gamma', result.greeks.gamma.toFixed(6)],
                  ['ν Vega', result.greeks.vega.toFixed(4)],
                  ['Θ Theta', result.greeks.theta.toFixed(4)],
                  ['ρ Rho', result.greeks.rho.toFixed(4)],
                ] as [string, string][]).map(([k, v]) => (
                  <StatCard key={k} label={k} value={v} />
                ))}
              </div>
            </div>
            <div style={panelStyle}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>BSM INTERNALS</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="d₁" value={result.d1.toFixed(6)} />
                <StatCard label="d₂" value={result.d2.toFixed(6)} />
                <StatCard label="N(d₁)" value={result.n_d1.toFixed(6)} />
                <StatCard label="N(d₂)" value={result.n_d2.toFixed(6)} />
                <StatCard label="σ implied (ann)" value={`${result.implied_vol_annualized_pct.toFixed(2)}%`} />
                <StatCard label="AQOE vol adj" value={`${(result.aqoe_vol_correction * 100).toFixed(4)}%`} />
                <StatCard label="Compute" value={`${result.computation_time_ms.toFixed(2)} ms`} />
                {result.precision_proof && <StatCard label="Amplitude" value={result.precision_proof.amplitude?.toFixed(6)} accent="green" />}
              </div>
            </div>
          </>
        ) : (
          <div style={{ ...panelStyle, padding: '3rem 1.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem', textAlign: 'center' }}>
            <TrendingDown size={40} style={{ color: ACCENT, opacity: 0.4 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Ready to price</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', maxWidth: '22rem' }}>
              Black-Scholes closed-form · Greeks Δ Γ ν Θ ρ · AQOE vol smile correction · call / put / straddle / strangle
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Fixed Income Analyzer ──────────────────────────────────────────────

const FI_TEMPLATES = [
  { label: 'Ukraine Eurobond 2028', face: 1000, coupon: 7.75, freq: 2, years: 4, mktPrice: 820, spread: 450 },
  { label: 'NBU T-Bill 2yr', face: 1000, coupon: 20.0, freq: 4, years: 2, mktPrice: null, spread: 0 },
  { label: 'DTEK Corp Bond 5yr', face: 1000, coupon: 8.5, freq: 2, years: 5, mktPrice: 950, spread: 280 },
  { label: 'US Treasury 10yr', face: 1000, coupon: 4.25, freq: 2, years: 10, mktPrice: null, spread: 0 },
];

function FixedIncomeTab({ onResult }: { onResult: (r: FixedIncomeResult) => void }) {
  const [face, setFace] = useState(1000);
  const [coupon, setCoupon] = useState(7.75);
  const [freq, setFreq] = useState(2);
  const [years, setYears] = useState(4);
  const [mktPrice, setMktPrice] = useState<string>('820');
  const [spread, setSpread] = useState(450);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<FixedIncomeResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    setLoading(true); setError(null);
    try {
      const body: Record<string, unknown> = {
        face_value: face,
        coupon_rate_pct: coupon,
        payment_frequency: freq,
        years_to_maturity: years,
        credit_spread_bps: spread,
      };
      const mp = parseFloat(mktPrice);
      if (!isNaN(mp) && mp > 0) body.market_price = mp;
      const r = await apiClient.post('/finance/fixed-income', body);
      setResult(r.data);
      onResult(r.data);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string };
      setError(err?.response?.data?.detail ?? err?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT, marginBottom: '1rem', letterSpacing: '0.05em' }}>
            BOND PARAMETERS
          </p>
          {[
            { label: 'Face / Par Value ($)', val: face, set: setFace, step: 100 },
            { label: 'Annual Coupon Rate (%)', val: coupon, set: setCoupon, step: 0.01, max: 50 },
            { label: 'Years to Maturity', val: years, set: setYears, step: 0.5, min: 0.1, max: 100 },
            { label: 'Credit Spread (bps)', val: spread, set: setSpread, step: 1, max: 5000 },
          ].map(f => (
            <div key={f.label} style={{ marginBottom: '0.65rem' }}>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{f.label}</label>
              <input type="number" value={f.val} step={f.step} min={f.min ?? 0} max={f.max}
                onChange={e => f.set(Number(e.target.value))} style={inputStyle} />
            </div>
          ))}
          <div style={{ marginBottom: '0.65rem' }}>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>Payment Frequency</label>
            <select value={freq} onChange={e => setFreq(Number(e.target.value))} style={inputStyle}>
              <option value={1}>Annual</option>
              <option value={2}>Semi-annual</option>
              <option value={4}>Quarterly</option>
              <option value={12}>Monthly</option>
            </select>
          </div>
          <div style={{ marginBottom: '0.65rem' }}>
            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>Market Price ($) — leave blank for par pricing</label>
            <input type="text" value={mktPrice} onChange={e => setMktPrice(e.target.value)}
              placeholder="e.g. 820" style={inputStyle} />
          </div>
          {error && (
            <div style={{ display: 'flex', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
              <AlertCircle size={14} /><span>{error}</span>
            </div>
          )}
          <button onClick={run} disabled={loading} style={loading ? btnDisabledStyle : btnStyle}>
            {loading ? <><Loader2 size={14} />Solving…</> : <><Zap size={14} />Analyze Bond</>}
          </button>
        </div>
        <div style={{ ...panelStyle, gap: '0.5rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.5rem' }}>QUICK TEMPLATES</p>
          {FI_TEMPLATES.map(t => (
            <button key={t.label}
              onClick={() => { setFace(t.face); setCoupon(t.coupon); setFreq(t.freq); setYears(t.years); setMktPrice(t.mktPrice ? String(t.mktPrice) : ''); setSpread(t.spread); }}
              style={{ ...btnStyle, border: '1px solid var(--border)', color: 'var(--text-dim)', fontSize: '0.6rem', padding: '0.4rem 0.75rem' }}
              onMouseEnter={e => (e.currentTarget.style.borderColor = ACCENT)}
              onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {result ? (
          <>
            <div style={{ ...panelStyle, gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
                <CheckCircle size={18} style={{ color: ACCENT }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  Fixed Income Analysis
                </span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.quantum_engine}</span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="Bond Price" value={`$${result.bond_price.toFixed(4)}`} accent="green" />
                <StatCard label="Clean Price" value={`$${result.clean_price.toFixed(4)}`} sub={`AI $${result.accrued_interest.toFixed(4)}`} />
                <StatCard label="YTM" value={`${result.ytm_pct.toFixed(4)}%`} accent="green" />
                <StatCard label="Current Yield" value={`${result.current_yield_pct.toFixed(4)}%`} />
              </div>
            </div>
            <div style={panelStyle}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>DURATION & RISK</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="Macaulay Duration" value={`${result.macaulay_duration_years.toFixed(4)} yr`} accent="green" />
                <StatCard label="Modified Duration" value={result.modified_duration.toFixed(4)} />
                <StatCard label="Convexity" value={result.convexity.toFixed(4)} />
                <StatCard label="DV01" value={`$${result.dv01.toFixed(6)}`} />
                <StatCard label="Δ Price +100bps" value={`$${result.price_change_plus100bps.toFixed(4)}`} accent="red" />
                <StatCard label="Δ Price −100bps" value={`$${result.price_change_minus100bps.toFixed(4)}`} accent="green" />
                <StatCard label="Z-Spread" value={`${result.z_spread_bps.toFixed(2)} bps`} />
                <StatCard label="AQOE credit adj" value={`${result.aqoe_credit_correction_bps.toFixed(4)} bps`} />
              </div>
            </div>
          </>
        ) : (
          <div style={{ ...panelStyle, padding: '3rem 1.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem', textAlign: 'center' }}>
            <BarChart2 size={40} style={{ color: ACCENT, opacity: 0.4 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Ready to analyze</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', maxWidth: '22rem' }}>
              YTM (Newton-Raphson) · Macaulay/Modified duration · Convexity · DV01 · Z-spread · ±100bps sensitivity
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Tab: Credit Risk Scorer ─────────────────────────────────────────────────

const RISK_BAND_COLOR: Record<string, string> = {
  LOW: 'var(--mint)',
  MODERATE: ACCENT,
  HIGH: '#f97316',
  CRITICAL: 'var(--red)',
};

const CR_TEMPLATES = [
  { label: 'Приватбанк Corporate', d_e: 3.2, cr: 1.4, roa: 2.1, ebitda: 28, cov: 4.5, loan: 5000000, coll: 'real_estate', collVal: 7500000, sector: 'banking', rating: 'BBB' },
  { label: 'SME Manufacturing', d_e: 1.8, cr: 1.9, roa: 6.5, ebitda: 18, cov: 3.2, loan: 500000, coll: 'equipment', collVal: 350000, sector: 'manufacturing', rating: 'BB' },
  { label: 'Retail Chain (distressed)', d_e: 6.5, cr: 0.7, roa: -4.2, ebitda: -8, cov: 0.3, loan: 2000000, coll: 'unsecured', collVal: 0, sector: 'retail', rating: 'B' },
  { label: 'Energy Corp (DTEK-type)', d_e: 2.1, cr: 1.6, roa: 8.3, ebitda: 35, cov: 6.1, loan: 10000000, coll: 'real_estate', collVal: 18000000, sector: 'energy', rating: 'BBB' },
];

function CreditRiskTab({ onResult }: { onResult: (r: CreditRiskResult) => void }) {
  const [deRatio, setDeRatio] = useState(3.2);
  const [currentRatio, setCurrentRatio] = useState(1.4);
  const [roa, setRoa] = useState(2.1);
  const [ebitdaM, setEbitdaM] = useState(28.0);
  const [coverage, setCoverage] = useState(4.5);
  const [loanAmt, setLoanAmt] = useState(5000000);
  const [collType, setCollType] = useState('real_estate');
  const [collVal, setCollVal] = useState(7500000);
  const [sector, setSector] = useState('banking');
  const [rating, setRating] = useState('BBB');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<CreditRiskResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  function applyTemplate(t: typeof CR_TEMPLATES[0]) {
    setDeRatio(t.d_e); setCurrentRatio(t.cr); setRoa(t.roa); setEbitdaM(t.ebitda);
    setCoverage(t.cov); setLoanAmt(t.loan); setCollType(t.coll); setCollVal(t.collVal);
    setSector(t.sector); setRating(t.rating);
  }

  async function run() {
    setLoading(true); setError(null);
    try {
      const r = await apiClient.post('/finance/credit-risk', {
        debt_to_equity: deRatio,
        current_ratio: currentRatio,
        roa_pct: roa,
        ebitda_margin_pct: ebitdaM,
        interest_coverage: coverage,
        loan_amount: loanAmt,
        collateral_type: collType,
        collateral_value: collVal,
        industry_sector: sector,
        country_rating: rating,
      });
      setResult(r.data);
      onResult(r.data);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string };
      setError(err?.response?.data?.detail ?? err?.message ?? 'Error');
    } finally {
      setLoading(false);
    }
  }

  const bandColor = result ? (RISK_BAND_COLOR[result.risk_band] ?? 'var(--text-primary)') : ACCENT;

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div style={panelStyle}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: ACCENT, marginBottom: '1rem', letterSpacing: '0.05em' }}>
            ALTMAN Z' + BASEL III
          </p>
          {[
            { label: 'Debt / Equity (X₁ proxy)', val: deRatio, set: setDeRatio, step: 0.01 },
            { label: 'Current Ratio (X₂ proxy)', val: currentRatio, set: setCurrentRatio, step: 0.01, min: 0 },
            { label: 'ROA (%) (X₃ proxy)', val: roa, set: setRoa, step: 0.1 },
            { label: 'EBITDA Margin (%) (X₄)', val: ebitdaM, set: setEbitdaM, step: 0.1 },
            { label: 'Interest Coverage (X₅)', val: coverage, set: setCoverage, step: 0.1 },
            { label: 'Loan / EAD ($)', val: loanAmt, set: setLoanAmt, step: 10000, min: 1 },
            { label: 'Collateral Value ($)', val: collVal, set: setCollVal, step: 10000, min: 0 },
          ].map(f => (
            <div key={f.label} style={{ marginBottom: '0.65rem' }}>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{f.label}</label>
              <input type="number" value={f.val} step={f.step} min={f.min}
                onChange={e => f.set(Number(e.target.value))} style={inputStyle} />
            </div>
          ))}
          {[
            { label: 'Collateral Type', val: collType, set: setCollType, options: [['real_estate', 'Real Estate'], ['equipment', 'Equipment'], ['guarantee', 'Guarantee'], ['unsecured', 'Unsecured']] },
            { label: 'Industry Sector', val: sector, set: setSector, options: [['banking','Banking'],['manufacturing','Manufacturing'],['retail','Retail'],['tech','Tech'],['energy','Energy'],['other','Other']] },
            { label: 'Country Rating', val: rating, set: setRating, options: ['AAA','AA','A','BBB','BB','B','CCC'].map(r => [r, r]) },
          ].map(f => (
            <div key={f.label} style={{ marginBottom: '0.65rem' }}>
              <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{f.label}</label>
              <select value={f.val} onChange={e => f.set(e.target.value)} style={inputStyle}>
                {f.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </div>
          ))}
          {error && (
            <div style={{ display: 'flex', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
              <AlertCircle size={14} /><span>{error}</span>
            </div>
          )}
          <button onClick={run} disabled={loading} style={loading ? btnDisabledStyle : btnStyle}>
            {loading ? <><Loader2 size={14} />Scoring…</> : <><Zap size={14} />Score Credit Risk</>}
          </button>
        </div>
        <div style={{ ...panelStyle, gap: '0.5rem' }}>
          <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.5rem' }}>QUICK TEMPLATES</p>
          {CR_TEMPLATES.map(t => (
            <button key={t.label} onClick={() => applyTemplate(t)}
              style={{ ...btnStyle, border: '1px solid var(--border)', color: 'var(--text-dim)', fontSize: '0.6rem', padding: '0.4rem 0.75rem' }}
              onMouseEnter={e => (e.currentTarget.style.borderColor = ACCENT)}
              onMouseLeave={e => (e.currentTarget.style.borderColor = 'var(--border)')}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {result ? (
          <>
            <div style={{ ...panelStyle, gap: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
                <CheckCircle size={18} style={{ color: bandColor }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                  {result.internal_rating} — {result.risk_band}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', padding: '0.1rem 0.5rem', border: `1px solid ${bandColor}`, color: bandColor, fontWeight: 700 }}>
                  {result.risk_band}
                </span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.quantum_engine}</span>
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.6rem 0.75rem', marginBottom: '0.5rem' }}>
                {result.interpretation}
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="Altman Z' Score" value={result.altman_zscore.toFixed(4)} accent={result.altman_zscore > 2.9 ? 'green' : result.altman_zscore < 1.23 ? 'red' : 'neutral'} />
                <StatCard label="PD %" value={`${result.pd_pct.toFixed(4)}%`} accent={result.pd_pct < 1 ? 'green' : result.pd_pct > 10 ? 'red' : 'neutral'} />
                <StatCard label="LGD %" value={`${result.lgd_pct.toFixed(2)}%`} />
                <StatCard label="EAD" value={`$${result.ead.toLocaleString()}`} />
              </div>
            </div>
            <div style={panelStyle}>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>BASEL III CAPITAL</p>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.5rem' }}>
                <StatCard label="Expected Loss" value={`$${result.expected_loss.toLocaleString()}`} accent="red" />
                <StatCard label="RWA" value={`$${result.rwa.toLocaleString()}`} />
                <StatCard label="Capital Req (8%)" value={`$${result.capital_requirement.toLocaleString()}`} />
                <StatCard label="LTC %" value={result.loan_to_collateral_pct >= 999 ? 'Unsecured' : `${result.loan_to_collateral_pct.toFixed(1)}%`} />
                <StatCard label="AQOE Macro Adj" value={`${result.aqoe_macro_correction_pct > 0 ? '+' : ''}${result.aqoe_macro_correction_pct.toFixed(4)}%`} />
                <StatCard label="Compute" value={`${result.computation_time_ms.toFixed(2)} ms`} />
                {result.precision_proof && <StatCard label="Amplitude" value={result.precision_proof.amplitude?.toFixed(6)} accent="green" />}
              </div>
            </div>
          </>
        ) : (
          <div style={{ ...panelStyle, padding: '3rem 1.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.75rem', textAlign: 'center' }}>
            <Shield size={40} style={{ color: ACCENT, opacity: 0.4 }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Ready to score</p>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', maxWidth: '22rem' }}>
              Altman Z' → PD (logistic) · LGD by collateral · EAD · RWA Basel III · Capital = 8% × RWA
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function FinancePage() {
  const history = useHistory('finance');

  const [fraudResult, setFraudResult] = useState<FraudResult | null>(null);
  const [portfolioResult, setPortfolioResult] = useState<PortfolioResult | null>(null);
  const [riskResult, setRiskResult] = useState<RiskResult | null>(null);

  const certaintySeries = history.items
    .filter(i => i.certainty !== null)
    .slice(0, 10)
    .map(i => i.certainty as number)
    .reverse();

  function handleFraudResult(
    r: FraudResult,
    info: { verified: boolean; certainty: number; engine: string; certId?: string },
  ) {
    setFraudResult(r);
    const fraudRatePct = (r.flagged_count / r.transactions_analyzed) * 100;
    history.save({
      operation: 'fraud',
      label: `${r.transactions_analyzed.toLocaleString()} txn · ${r.flagged_count} flagged`,
      amplitude: r.precision_proof?.amplitude,
      certainty: info.certainty || undefined,
      engine: info.engine,
      qubits: r.qubits_used,
      compute_ms: r.computation_time_ms,
      verified: info.verified,
      cert_id: info.certId,
      result: { fraud_rate_pct: fraudRatePct },
    });
  }

  function handlePortfolioResult(
    r: PortfolioResult,
    info: { verified: boolean; certainty: number; engine: string; certId?: string },
  ) {
    setPortfolioResult(r);
    history.save({
      operation: 'portfolio',
      label: `Sharpe ${r.sharpe_ratio.toFixed(2)} · ${r.assets_analyzed} assets`,
      amplitude: r.precision_proof?.amplitude,
      certainty: info.certainty || undefined,
      engine: info.engine,
      qubits: r.qubits_used,
      compute_ms: r.computation_time_ms,
      verified: info.verified,
      cert_id: info.certId,
    });
  }

  function handleRiskResult(
    r: RiskResult,
    info: { verified: boolean; certainty: number; engine: string; certId?: string },
  ) {
    setRiskResult(r);
    history.save({
      operation: 'risk',
      label: `${r.risk_rating} · concentration ${r.concentration_risk_score.toFixed(3)}`,
      amplitude: r.precision_proof?.amplitude,
      certainty: info.certainty || undefined,
      engine: info.engine,
      qubits: r.qubits_used,
      compute_ms: r.computation_time_ms,
      verified: info.verified,
      cert_id: info.certId,
    });
  }

  const tabs = [
    {
      id: 'fraud',
      label: 'Fraud Detection',
      icon: <Shield size={14} />,
      content: <FraudTab onResult={handleFraudResult} />,
    },
    {
      id: 'portfolio',
      label: 'Portfolio Optimization',
      icon: <PieChart size={14} />,
      content: <PortfolioTab onResult={handlePortfolioResult} />,
    },
    {
      id: 'risk',
      label: 'Risk Assessment',
      icon: <BarChart2 size={14} />,
      content: <RiskTab onResult={handleRiskResult} />,
    },
    {
      id: 'blackscholes',
      label: 'Options (B-S)',
      icon: <TrendingDown size={14} />,
      content: <BlackScholesTab onResult={r => history.save({ operation: 'blackscholes', label: `${r.moneyness} ${r.option_price.toFixed(4)} — Δ${r.greeks.delta.toFixed(3)}`, amplitude: r.precision_proof?.amplitude, engine: r.quantum_engine, compute_ms: r.computation_time_ms, verified: false })} />,
    },
    {
      id: 'fixedincome',
      label: 'Fixed Income',
      icon: <BarChart2 size={14} />,
      content: <FixedIncomeTab onResult={r => history.save({ operation: 'fixedincome', label: `YTM ${r.ytm_pct.toFixed(3)}% D_mac ${r.macaulay_duration_years.toFixed(2)}yr`, amplitude: r.precision_proof?.amplitude, engine: r.quantum_engine, compute_ms: r.computation_time_ms, verified: false })} />,
    },
    {
      id: 'creditrisk',
      label: 'Credit Risk',
      icon: <Shield size={14} />,
      content: <CreditRiskTab onResult={r => history.save({ operation: 'creditrisk', label: `${r.internal_rating} Z'=${r.altman_zscore.toFixed(2)} PD=${r.pd_pct.toFixed(2)}%`, amplitude: r.precision_proof?.amplitude, engine: r.quantum_engine, compute_ms: r.computation_time_ms, verified: false })} />,
    },
    {
      id: 'templates',
      label: 'Quick Templates',
      icon: <Zap size={14} />,
      content: <TemplatesTab />,
    },
    {
      id: 'analytics',
      label: 'Charts & Analytics',
      icon: <BarChart2 size={14} />,
      content: (
        <AnalyticsTab
          fraudResult={fraudResult}
          portfolioResult={portfolioResult}
          riskResult={riskResult}
          certaintySeries={certaintySeries}
        />
      ),
    },
  ];

  return (
    <ModuleLayout
      title="Finance Analytics"
      subtitle="Fraud detection · Portfolio optimization · Risk quantization"
      accentColor="amber"
      icon={<TrendingUp size={20} />}
      badge="MiFID II · Basel III"
      stats={[
        {
          label: 'Transactions',
          value: fraudResult
            ? fraudResult.transactions_analyzed.toLocaleString()
            : '—',
        },
        {
          label: 'Fraud flagged',
          value: fraudResult ? `${fraudResult.flagged_count}` : '—',
        },
        {
          label: 'Sharpe ratio',
          value: portfolioResult
            ? `${portfolioResult.sharpe_ratio.toFixed(3)}`
            : '—',
        },
        {
          label: 'Risk rating',
          value: riskResult ? riskResult.risk_rating : '—',
        },
      ]}
      historyModule="finance"
      tabs={tabs}
    />
  );
}
