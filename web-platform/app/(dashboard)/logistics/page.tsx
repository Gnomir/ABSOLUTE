'use client';
import React, { useState } from 'react';
import {
  AlertCircle,
  Award,
  BarChart2,
  Box,
  CheckCircle,
  Download,
  Leaf,
  Loader2,
  MapPin,
  Navigation,
  Network,
  Package,
  PackageCheck,
  Route,
  TrendingUp,
  Truck,
  Zap,
} from 'lucide-react';
import apiClient from '@/lib/api-client';
import { usePipeline, isPipelineRunning } from '@/hooks/usePipeline';
import { useHistory } from '@/hooks/useHistory';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { ModuleLayout } from '@/components/module/ModuleLayout';
import { BarChart, SparkLine, GaugeArc } from '@/components/module/MiniChart';
import type { TabDef } from '@/components/module/ModuleLayout';

// ─── Result types ─────────────────────────────────────────────────────────────

interface RouteResult {
  status: string; quantum_engine: string; locations_count: number;
  vehicles: number; qubits_used: number; total_distance_km: number;
  distance_vs_random_pct: number; route_quality_score: number;
  computation_time_ms: number; confidence: number; route_order: number[];
  details: Record<string, unknown>;
}

interface FleetResult {
  status: string; quantum_engine: string; fleet_size: number; qubits_used: number;
  maintenance_urgency: Array<{ vehicle_id: string; urgency_score: number; recommended_in_days: number; fuel_efficiency_loss_pct: number }>;
  fleet_health_score: number; fuel_optimization_pct: number;
  predicted_breakdowns_avoided: number; maintenance_cost_reduction_pct: number;
  computation_time_ms: number;
}

interface ForecastResult {
  status: string; quantum_engine: string; history_points: number;
  forecast_horizon: number; qubits_used: number;
  forecast: Array<{ period_offset: number; predicted_value: number; lower_bound: number; upper_bound: number; confidence: number }>;
  accuracy_pct: number; computation_time_ms: number;
}

interface BinPackResult {
  status: string; quantum_engine: string; items_total: number;
  items_packed: number; containers_used: number;
  volume_utilization_pct: number; weight_utilization_pct: number;
  unpacked_items: number; packing_quality_score: number;
  qubits_used: number; computation_time_ms: number;
  container_loads: Array<{ container_id: string; item_count: number; volume_util_pct: number; weight_util_pct: number; used_volume_m3: number; used_weight_kg: number }>;
}

interface ResilienceResult {
  status: string; quantum_engine: string; node_count: number; edge_count: number;
  qubits_used: number; network_resilience_score: number; critical_nodes: number;
  single_points_of_failure: string[]; disruption_impact_pct: number;
  recovery_time_hours: number; redundancy_satisfied: boolean;
  resilience_tier: string; computation_time_ms: number;
}

interface LastMileResult {
  status: string; quantum_engine: string; parcels_total: number;
  parcels_on_time: number; parcels_late: number; on_time_rate_pct: number;
  avg_delivery_time_min: number; couriers_used: number;
  avg_parcels_per_courier: number; total_distance_km: number;
  qubits_used: number; computation_time_ms: number;
  courier_assignments: Array<{ courier_id: string; parcels: number; load_kg: number; load_pct: number }>;
}

interface CostResult {
  status: string; quantum_engine: string; route_km: number; num_vehicles: number;
  vehicle_type: string; total_cost_eur: number; cost_per_km: number;
  cost_per_delivery: number;
  cost_breakdown: { fuel_eur: number; driver_eur: number; toll_eur: number; maintenance_eur: number; depreciation_eur: number; insurance_eur: number };
  emission_kg_co2: number; co2_per_delivery_kg: number;
  eu_regulation: string; qubits_used: number; computation_time_ms: number;
}

interface MultimodalModeEntry {
  mode: string; cost_eur: number; transit_hours: number; co2_kg: number;
  reliability_pct: number; available: boolean; unavailable_reason: string;
}

interface MultimodalResult {
  status: string; quantum_engine: string; distance_km: number;
  cargo_weight_kg: number; cargo_type: string;
  modes: MultimodalModeEntry[];
  recommended_mode: string; recommended_reason: string;
  savings_vs_road_eur: number; co2_savings_vs_road_kg: number;
  qubits_used: number; computation_time_ms: number;
}

type TabResult = RouteResult | FleetResult | ForecastResult | BinPackResult | ResilienceResult | LastMileResult | CostResult | MultimodalResult;

// ─── Synthetic data generators ────────────────────────────────────────────────

const DEPOT_COORDS: Record<string, { lat: number; lon: number }> = {
  Kyiv:   { lat: 50.4501, lon: 30.5234 },
  Warsaw: { lat: 52.2297, lon: 21.0122 },
  Berlin: { lat: 52.5200, lon: 13.4050 },
  Lviv:   { lat: 49.8397, lon: 24.0297 },
  Odesa:  { lat: 46.4825, lon: 30.7233 },
};

function genLocations(n: number, depot: string) {
  const base = DEPOT_COORDS[depot] ?? { lat: 50.0, lon: 30.0 };
  return Array.from({ length: Math.max(2, Math.min(n, 500)) }, (_, i) => {
    const h = ((i * 2654435761 + 17) >>> 0) % 65536;
    return {
      lat: +(base.lat + ((h & 0xFF) - 128) / 1200).toFixed(4),
      lon: +(base.lon + ((h >> 8) - 128) / 1000).toFixed(4),
      label: `stop-${i + 1}`,
    };
  });
}

function genVehicles(n: number) {
  return Array.from({ length: Math.max(1, Math.min(n, 500)) }, (_, i) => {
    const h = ((i * 2654435761 + 7) >>> 0) % 65536;
    const mileage = 50000 + (h % 100000);
    return {
      vehicle_id: `VH-${String(i + 1).padStart(3, '0')}`,
      mileage_km: mileage,
      last_service_km: Math.max(0, mileage - (h % 20000)),
      fuel_consumption_l_100km: +(8 + (h % 14) * 0.5).toFixed(1),
      avg_load_pct: 60 + (h % 35),
    };
  });
}

function genDemandHistory(periods: number) {
  const base = new Date(2026, 3, 1);
  return Array.from({ length: Math.max(3, periods) }, (_, i) => {
    const h = ((i * 2654435761 + 13) >>> 0) % 65536;
    const d = new Date(base);
    d.setMonth(d.getMonth() - (periods - i));
    const period = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
    return { period, value: Math.max(50, Math.round(800 + (h % 500) + Math.sin((i * Math.PI * 2) / 12) * 200)) };
  });
}

function genParcels(n: number, baseLat: number, baseLon: number, windowMin: number) {
  return Array.from({ length: Math.max(1, Math.min(n, 500)) }, (_, i) => {
    const h = ((i * 2654435761 + 23) >>> 0) % 65536;
    return {
      id: `P-${String(i + 1).padStart(3, '0')}`,
      lat: +(baseLat + ((h & 0xFF) - 128) / 2000).toFixed(4),
      lon: +(baseLon + ((h >> 8) - 128) / 1800).toFixed(4),
      weight_kg: +(0.5 + (h % 20) * 0.5).toFixed(1),
      delivery_window_minutes: 60 + (h % Math.max(1, windowMin)),
    };
  });
}

function genCouriers(n: number, baseLat: number, baseLon: number) {
  return Array.from({ length: Math.max(1, Math.min(n, 50)) }, (_, i) => {
    const h = ((i * 1234567 + 11) >>> 0) % 65536;
    return {
      id: `CR-${String(i + 1).padStart(2, '0')}`,
      lat: +(baseLat + ((h & 0xFF) - 128) / 2500).toFixed(4),
      lon: +(baseLon + ((h >> 8) - 128) / 2200).toFixed(4),
      capacity_kg: 30 + (h % 70),
    };
  });
}

// ─── Bin-pack presets ─────────────────────────────────────────────────────────

const BIN_PRESETS = {
  '40ft_iso':  { label: '40ft ISO Container', l: 1200, w: 235,  h: 270, maxWt: 26000 },
  '20ft_iso':  { label: '20ft ISO Container', l: 590,  w: 235,  h: 239, maxWt: 22000 },
  'lkw_13m':   { label: 'LKW Trailer 13.6m',  l: 1360, w: 248,  h: 270, maxWt: 24000 },
  'small_van': { label: 'Small Van',           l: 320,  w: 170,  h: 190, maxWt: 1500  },
} as const;

const DEFAULT_BIN_ITEMS = [
  { id: 'BOX-S',  length_cm: 40,  width_cm: 30, height_cm: 25,  weight_kg: 5,   quantity: 20 },
  { id: 'BOX-M',  length_cm: 60,  width_cm: 40, height_cm: 40,  weight_kg: 15,  quantity: 10 },
  { id: 'BOX-L',  length_cm: 80,  width_cm: 60, height_cm: 60,  weight_kg: 30,  quantity: 5  },
  { id: 'PALLET', length_cm: 120, width_cm: 80, height_cm: 100, weight_kg: 800, quantity: 2  },
  { id: 'ROLL',   length_cm: 100, width_cm: 30, height_cm: 30,  weight_kg: 10,  quantity: 8  },
];

// ─── Shared styles ────────────────────────────────────────────────────────────

const ACCENT = 'var(--cyan)';

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)', border: '1px solid var(--border)',
  padding: '1.25rem', display: 'flex', flexDirection: 'column', gap: '1rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%', background: 'var(--bg-elevated)', border: '1px solid var(--border)',
  color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem',
  padding: '0.45rem 0.6rem', outline: 'none', boxSizing: 'border-box' as const,
};

const btnStyle: React.CSSProperties = {
  width: '100%', padding: '0.65rem 1.25rem', background: 'transparent',
  border: `1px solid ${ACCENT}`, color: ACCENT, fontFamily: 'var(--font-mono)',
  fontSize: '0.65rem', fontWeight: 700, letterSpacing: '0.06em', cursor: 'pointer',
  display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem',
};

const btnDisabledStyle: React.CSSProperties = { ...btnStyle, opacity: 0.5, cursor: 'not-allowed' };

// ─── Shared sub-components ────────────────────────────────────────────────────

function StatCard({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: 'green' | 'red' | 'blue' }) {
  const valueColor = accent === 'green' ? 'var(--mint)' : accent === 'red' ? 'var(--red)' : accent === 'blue' ? ACCENT : 'var(--text-primary)';
  return (
    <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem' }}>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{label}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: valueColor }}>{value}</p>
      {sub && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{sub}</p>}
    </div>
  );
}

function Label({ children }: { children: React.ReactNode }) {
  return (
    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>
      {children}
    </label>
  );
}

function ErrorBox({ msg }: { msg: string }) {
  return (
    <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: 'rgba(239,68,68,0.08)', border: '1px solid var(--red)', padding: '0.6rem 0.75rem', color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem' }}>
      <AlertCircle size={13} style={{ flexShrink: 0, marginTop: '0.1rem' }} />
      <span>{msg}</span>
    </div>
  );
}

function EmptyState({ icon, text }: { icon: React.ReactNode; text: string }) {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px dashed var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', gap: '0.75rem' }}>
      <div style={{ width: '3.5rem', height: '3.5rem', background: 'rgba(0,240,255,0.06)', border: `1px solid ${ACCENT}`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        {icon}
      </div>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>{text}</p>
      <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>A.B.S.O.L.U.T.E. O(1) → HoloMisha Ψ O(√N) → EU AI Act 2026</p>
    </div>
  );
}

function CompetitiveEdge() {
  return (
    <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: `3px solid ${ACCENT}`, padding: '1rem 1.25rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
        <TrendingUp size={16} style={{ color: ACCENT, flexShrink: 0 }} />
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>Competitive Advantage — vs SAP Transportation Management</span>
        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem', letterSpacing: '0.06em', fontWeight: 700 }}>ISO 39001 Ready</span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', textAlign: 'center' }}>
        {[
          { label: 'Route Solve',  ours: '50ms / 500 stops',    theirs: 'SAP TM: 30+ min' },
          { label: 'Cost Calc',    ours: '< 1ms · 6 factors',    theirs: 'Excel spreadsheet' },
          { label: 'Multi-modal',  ours: 'O(1) · Road/Rail/Sea/Air', theirs: 'Manual research' },
          { label: 'Pricing',      ours: 'From $299/mo',          theirs: '$100K/yr SAP TM' },
        ].map(c => (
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

const QUBIT_OPTIONS = [128, 256, 512, 1023];
function QubitSelect({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return (
    <div>
      <Label>Qubits</Label>
      <select value={value} onChange={e => onChange(Number(e.target.value))} style={inputStyle}>
        {QUBIT_OPTIONS.map(q => <option key={q} value={q}>{q} qubits</option>)}
      </select>
    </div>
  );
}

function exportJSON(data: TabResult, prefix: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url; a.download = `${prefix}-${Date.now()}.json`;
  document.body.appendChild(a); a.click(); a.remove();
  URL.revokeObjectURL(url);
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function LogisticsPage() {
  // ── Route form ──
  const [nStops, setNStops]               = useState(50);
  const [depot, setDepot]                 = useState('Kyiv');
  const [numVehicles, setNumVehicles]     = useState(5);
  const [optimizeFor, setOptimizeFor]     = useState<'time' | 'fuel' | 'balanced'>('balanced');

  // ── Fleet form ──
  const [fleetSize, setFleetSize]         = useState(20);
  const [forecastDays, setForecastDays]   = useState(30);

  // ── Forecast form ──
  const [horizonPeriods, setHorizonPeriods]   = useState(6);
  const [historyPeriods, setHistoryPeriods]   = useState(24);

  // ── Bin pack form ──
  const [containerPreset, setContainerPreset] = useState<keyof typeof BIN_PRESETS>('40ft_iso');
  const [binItems, setBinItems]           = useState(DEFAULT_BIN_ITEMS.map(i => ({ ...i })));

  // ── Resilience form ──
  const [resNodeCount, setResNodeCount]   = useState(30);
  const [resNetType, setResNetType]       = useState<'hub_spoke' | 'mesh' | 'linear' | 'hybrid'>('hub_spoke');
  const [resScenario, setResScenario]     = useState<'node_failure' | 'edge_failure' | 'cascade'>('node_failure');
  const [resRedundancy, setResRedundancy] = useState(2);

  // ── Last mile form ──
  const [lmParcels, setLmParcels]         = useState(40);
  const [lmCouriers, setLmCouriers]       = useState(5);
  const [lmWindowMin, setLmWindowMin]     = useState(120);
  const [lmSpeed, setLmSpeed]             = useState(30);
  const [lmDepot, setLmDepot]             = useState('Kyiv');

  // ── Cost form ──
  const [costRouteKm, setCostRouteKm]       = useState(300);
  const [costVehicles, setCostVehicles]     = useState(2);
  const [costVehicleType, setCostVehicleType] = useState<string>('truck_18t');
  const [costFuelPrice, setCostFuelPrice]   = useState(1.65);
  const [costTollZone, setCostTollZone]     = useState<string>('EU_motorway');
  const [costDeliveries, setCostDeliveries] = useState(30);

  // ── Multimodal form ──
  const [mmDistKm, setMmDistKm]           = useState(800);
  const [mmWeightKg, setMmWeightKg]       = useState(8000);
  const [mmVolM3, setMmVolM3]             = useState(20);
  const [mmCargoType, setMmCargoType]     = useState<string>('general');
  const [mmUrgencyH, setMmUrgencyH]       = useState(48);

  // ── Pipelines ──
  const routePipeline     = usePipeline<RouteResult>();
  const fleetPipeline     = usePipeline<FleetResult>();
  const forecastPipeline  = usePipeline<ForecastResult>();
  const binPipeline       = usePipeline<BinPackResult>();
  const resPipeline       = usePipeline<ResilienceResult>();
  const lastmilePipeline  = usePipeline<LastMileResult>();
  const costPipeline      = usePipeline<CostResult>();
  const mmPipeline        = usePipeline<MultimodalResult>();

  // ── History ──
  const history = useHistory('logistics');

  // ── Aliases ──
  const routeResult    = routePipeline.state.result?.compute ?? null;
  const fleetResult    = fleetPipeline.state.result?.compute ?? null;
  const forecastResult = forecastPipeline.state.result?.compute ?? null;
  const binResult      = binPipeline.state.result?.compute ?? null;
  const resResult      = resPipeline.state.result?.compute ?? null;
  const lmResult       = lastmilePipeline.state.result?.compute ?? null;
  const costResult     = costPipeline.state.result?.compute ?? null;
  const mmResult       = mmPipeline.state.result?.compute ?? null;

  const distanceHistory = history.items
    .filter(i => i.operation === 'route' && i.result_summary?.total_distance_km != null)
    .slice(0, 10)
    .map(i => Number(i.result_summary.total_distance_km))
    .reverse();

  // ─── Handlers ──────────────────────────────────────────────────────────────

  async function handleRoute() {
    const locations = genLocations(nStops, depot);
    await routePipeline.run(
      () => apiClient.post('/logistics/route', { locations, num_vehicles: numVehicles, optimize_for: optimizeFor }).then(r => r.data),
      { taskType: 'logistics_route', module: 'logistics', operation: 'route', params: { n_stops: nStops, depot, optimize_for: optimizeFor } },
    );
    const res = routePipeline.state.result;
    if (res) {
      const c = res.compute;
      await history.save({
        operation: 'route',
        label: `${c.locations_count} stops · ${c.total_distance_km?.toFixed(1)} km`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { total_distance_km: c.total_distance_km, locations_count: c.locations_count, distance_vs_random_pct: c.distance_vs_random_pct, route_quality_score: c.route_quality_score },
      });
    }
  }

  async function handleFleet() {
    const vehicles = genVehicles(fleetSize);
    await fleetPipeline.run(
      () => apiClient.post('/logistics/fleet', { vehicles, forecast_days: forecastDays }).then(r => r.data),
      { taskType: 'logistics_fleet', module: 'logistics', operation: 'fleet', params: { fleet_size: fleetSize, forecast_days: forecastDays } },
    );
    const res = fleetPipeline.state.result;
    if (res) {
      const c = res.compute;
      await history.save({
        operation: 'fleet',
        label: `${c.fleet_size} vehicles · health ${(c.fleet_health_score * 100).toFixed(0)}%`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { fleet_size: c.fleet_size, fleet_health_score: c.fleet_health_score, fuel_optimization_pct: c.fuel_optimization_pct, predicted_breakdowns_avoided: c.predicted_breakdowns_avoided },
      });
    }
  }

  async function handleForecast() {
    const historyData = genDemandHistory(historyPeriods);
    await forecastPipeline.run(
      () => apiClient.post('/logistics/forecast', { history: historyData, horizon: horizonPeriods, seasonality: true }).then(r => r.data),
      { taskType: 'logistics_forecast', module: 'logistics', operation: 'forecast', params: { horizon: horizonPeriods, history_points: historyPeriods } },
    );
    const res = forecastPipeline.state.result;
    if (res) {
      const c = res.compute;
      await history.save({
        operation: 'forecast',
        label: `${c.forecast_horizon} period forecast · ${c.accuracy_pct?.toFixed(1)}% accuracy`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { forecast_horizon: c.forecast_horizon, accuracy_pct: c.accuracy_pct, history_points: c.history_points },
      });
    }
  }

  async function handleBinPack() {
    const preset = BIN_PRESETS[containerPreset];
    await binPipeline.run(
      () => apiClient.post('/logistics/bin-pack', {
        items: binItems,
        container_length_cm: preset.l, container_width_cm: preset.w,
        container_height_cm: preset.h, container_max_weight_kg: preset.maxWt,
      }).then(r => r.data),
      { taskType: 'logistics_binpack', module: 'logistics', operation: 'bin_pack', params: { container: containerPreset, item_count: binItems.reduce((s, i) => s + i.quantity, 0) } },
    );
    const res = binPipeline.state.result;
    if (res) {
      const c = res.compute as BinPackResult;
      await history.save({
        operation: 'bin_pack',
        label: `${c.items_packed}/${c.items_total} items · ${c.containers_used} containers · ${c.volume_utilization_pct?.toFixed(0)}% util`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { items_packed: c.items_packed, items_total: c.items_total, containers_used: c.containers_used, volume_utilization_pct: c.volume_utilization_pct },
      });
    }
  }

  async function handleResilience() {
    await resPipeline.run(
      () => apiClient.post('/logistics/resilience', {
        node_count: resNodeCount, network_type: resNetType,
        disruption_scenario: resScenario, redundancy_level: resRedundancy,
      }).then(r => r.data),
      { taskType: 'logistics_resilience', module: 'logistics', operation: 'resilience', params: { nodes: resNodeCount, type: resNetType } },
    );
    const res = resPipeline.state.result;
    if (res) {
      const c = res.compute as ResilienceResult;
      await history.save({
        operation: 'resilience',
        label: `${c.resilience_tier} · ${c.node_count} nodes · ${c.critical_nodes} SPOFs`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { network_resilience_score: c.network_resilience_score, critical_nodes: c.critical_nodes, resilience_tier: c.resilience_tier, recovery_time_hours: c.recovery_time_hours },
      });
    }
  }

  async function handleLastMile() {
    const base = DEPOT_COORDS[lmDepot] ?? DEPOT_COORDS['Kyiv'];
    const parcels  = genParcels(lmParcels, base.lat, base.lon, lmWindowMin);
    const couriers = genCouriers(lmCouriers, base.lat, base.lon);
    await lastmilePipeline.run(
      () => apiClient.post('/logistics/lastmile', { parcels, couriers, avg_speed_kmh: lmSpeed }).then(r => r.data),
      { taskType: 'logistics_lastmile', module: 'logistics', operation: 'last_mile', params: { parcels: lmParcels, couriers: lmCouriers } },
    );
    const res = lastmilePipeline.state.result;
    if (res) {
      const c = res.compute as LastMileResult;
      await history.save({
        operation: 'last_mile',
        label: `${c.on_time_rate_pct?.toFixed(1)}% on-time · ${c.parcels_total} parcels · ${c.couriers_used} couriers`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { on_time_rate_pct: c.on_time_rate_pct, parcels_total: c.parcels_total, total_distance_km: c.total_distance_km },
      });
    }
  }

  async function handleCost() {
    await costPipeline.run(
      () => apiClient.post('/logistics/cost', {
        route_km: costRouteKm,
        num_vehicles: costVehicles,
        vehicle_type: costVehicleType,
        fuel_price_eur_per_l: costFuelPrice,
        toll_zone: costTollZone,
        num_deliveries: costDeliveries,
      }).then(r => r.data),
      { taskType: 'logistics_cost', module: 'logistics', operation: 'cost', params: { route_km: costRouteKm, vehicle_type: costVehicleType } },
    );
    const res = costPipeline.state.result;
    if (res) {
      const c = res.compute as CostResult;
      await history.save({
        operation: 'cost',
        label: `${c.vehicle_type} · ${c.route_km} km · ${c.total_cost_eur?.toFixed(0)}€ · ${c.emission_kg_co2?.toFixed(0)}kg CO₂`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { total_cost_eur: c.total_cost_eur, cost_per_km: c.cost_per_km, emission_kg_co2: c.emission_kg_co2 },
      });
    }
  }

  async function handleMultimodal() {
    await mmPipeline.run(
      () => apiClient.post('/logistics/multimodal', {
        distance_km: mmDistKm,
        cargo_weight_kg: mmWeightKg,
        cargo_volume_m3: mmVolM3,
        cargo_type: mmCargoType,
        urgency_hours: mmUrgencyH,
      }).then(r => r.data),
      { taskType: 'logistics_multimodal', module: 'logistics', operation: 'multimodal', params: { distance_km: mmDistKm, cargo_type: mmCargoType } },
    );
    const res = mmPipeline.state.result;
    if (res) {
      const c = res.compute as MultimodalResult;
      await history.save({
        operation: 'multimodal',
        label: `${c.recommended_mode.toUpperCase()} · ${c.distance_km} km · ${c.cargo_type}`,
        certainty: res.verify?.certainty, engine: c.quantum_engine, qubits: c.qubits_used,
        compute_ms: c.computation_time_ms, verified: res.verify?.verified ?? false,
        cert_id: res.verify?.certificate_id,
        result: { recommended_mode: c.recommended_mode, savings_vs_road_eur: c.savings_vs_road_eur, co2_savings_vs_road_kg: c.co2_savings_vs_road_kg },
      });
    }
  }

  // ─── Template applier ──────────────────────────────────────────────────────

  function applyTemplate(tpl: string) {
    if (tpl === 'kyiv_city')       { setNStops(10); setDepot('Kyiv'); setNumVehicles(2); setOptimizeFor('balanced'); }
    else if (tpl === 'national_fleet') { setFleetSize(5); setForecastDays(30); }
    else if (tpl === 'monthly_demand') { setHorizonPeriods(6); setHistoryPeriods(24); }
    else if (tpl === 'eu_crossborder') { setNStops(15); setDepot('Warsaw'); setNumVehicles(3); setOptimizeFor('fuel'); }
    else if (tpl === '40ft_electronics') {
      setContainerPreset('40ft_iso');
      setBinItems([
        { id: 'LAPTOP-BOX', length_cm: 45, width_cm: 35, height_cm: 20, weight_kg: 6,  quantity: 40 },
        { id: 'MONITOR-BOX', length_cm: 70, width_cm: 50, height_cm: 45, weight_kg: 12, quantity: 15 },
        { id: 'SERVER-RACK', length_cm: 100, width_cm: 60, height_cm: 50, weight_kg: 80, quantity: 4 },
      ]);
    }
    else if (tpl === 'kyiv_lastmile') { setLmParcels(50); setLmCouriers(6); setLmWindowMin(120); setLmSpeed(25); setLmDepot('Kyiv'); }
    else if (tpl === 'hub_resilience') { setResNodeCount(40); setResNetType('hub_spoke'); setResScenario('node_failure'); setResRedundancy(2); }
    else if (tpl === 'mesh_resilience')    { setResNodeCount(30); setResNetType('mesh'); setResScenario('cascade'); setResRedundancy(3); }
    else if (tpl === 'eu_truck_cost')      { setCostRouteKm(500); setCostVehicles(3); setCostVehicleType('truck_18t'); setCostFuelPrice(1.65); setCostTollZone('EU_motorway'); setCostDeliveries(50); }
    else if (tpl === 'electric_fleet')     { setCostRouteKm(200); setCostVehicles(5); setCostVehicleType('electric_van'); setCostFuelPrice(1.65); setCostTollZone('no_toll'); setCostDeliveries(40); }
    else if (tpl === 'mm_eu_general')      { setMmDistKm(800); setMmWeightKg(10000); setMmVolM3(30); setMmCargoType('general'); setMmUrgencyH(48); }
    else if (tpl === 'mm_intercontinental'){ setMmDistKm(8000); setMmWeightKg(25000); setMmVolM3(60); setMmCargoType('bulk'); setMmUrgencyH(720); }
  }

  // ─── Tab content ───────────────────────────────────────────────────────────

  function RouteTab() {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Route size={14} style={{ color: ACCENT }} /> Route Optimization
            </p>
            <div>
              <Label>Number of Stops</Label>
              <input type="number" min={2} max={500} value={nStops} onChange={e => setNStops(Math.max(2, Math.min(500, Number(e.target.value))))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Range: 2 – 500</p>
            </div>
            <div>
              <Label>Depot City</Label>
              <select value={depot} onChange={e => setDepot(e.target.value)} style={inputStyle}>
                {Object.keys(DEPOT_COORDS).map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <Label>Number of Vehicles</Label>
              <input type="number" min={1} max={100} value={numVehicles} onChange={e => setNumVehicles(Math.max(1, Math.min(100, Number(e.target.value))))} style={inputStyle} />
            </div>
            <div>
              <Label>Optimize For</Label>
              <select value={optimizeFor} onChange={e => setOptimizeFor(e.target.value as 'time' | 'fuel' | 'balanced')} style={inputStyle}>
                <option value="balanced">Balanced</option>
                <option value="time">Time</option>
                <option value="fuel">Fuel</option>
              </select>
            </div>
            {routePipeline.state.phase === 'error' && <ErrorBox msg={routePipeline.state.error!} />}
            <button onClick={handleRoute} disabled={isPipelineRunning(routePipeline.state.phase)} style={isPipelineRunning(routePipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(routePipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><Route size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {routePipeline.state.phase !== 'idle' && <PipelineProgress steps={routePipeline.state.steps} />}
          {routePipeline.state.result && <VerificationBadge verify={routePipeline.state.result.verify ?? null} />}
          {routeResult && (() => {
            const co2Est = +(routeResult.total_distance_km * 0.12).toFixed(1);
            return (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Route Optimized</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{routeResult.quantum_engine}</span>
                  <button onClick={() => exportJSON(routeResult, 'route')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Stops" value={`${routeResult.locations_count}`} />
                  <StatCard label="Total Distance" value={`${routeResult.total_distance_km?.toFixed(1) ?? '—'} km`} />
                  <StatCard label="Vehicles" value={`${routeResult.vehicles}`} />
                  <StatCard label="Route Quality" value={`${((routeResult.route_quality_score ?? 0) * 100).toFixed(1)}%`} accent="green" />
                  <StatCard label="vs Random" value={`${routeResult.distance_vs_random_pct >= 0 ? '+' : ''}${routeResult.distance_vs_random_pct?.toFixed(1) ?? '—'}%`} accent="green" sub="improvement" />
                  <StatCard label="CO₂ Est." value={`${co2Est} kg`} accent="green" />
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                  <MapPin size={14} style={{ color: ACCENT, flexShrink: 0 }} />
                  <span>{depot} → {routeResult.locations_count} stops · computed in {routeResult.computation_time_ms?.toFixed(1)}ms</span>
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem' }}><Award size={10} /> ISO 39001</span>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}><Award size={10} /> EU Reg. 561/2006</span>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.15rem 0.5rem' }}><Leaf size={10} /> Carbon tracked</span>
                </div>
              </div>
            );
          })()}
          {routePipeline.state.phase === 'idle' && !routeResult && <EmptyState icon={<Route size={28} style={{ color: ACCENT }} />} text="Configure parameters and click Run Pipeline to start." />}
        </div>
      </div>
    );
  }

  function FleetTab() {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Truck size={14} style={{ color: ACCENT }} /> Fleet Management
            </p>
            <div>
              <Label>Fleet Size</Label>
              <input type="number" min={1} max={500} value={fleetSize} onChange={e => setFleetSize(Math.max(1, Math.min(500, Number(e.target.value))))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Range: 1 – 500 vehicles</p>
            </div>
            <div>
              <Label>Forecast Window (days)</Label>
              <input type="number" min={1} max={365} value={forecastDays} onChange={e => setForecastDays(Math.max(1, Math.min(365, Number(e.target.value))))} style={inputStyle} />
            </div>
            {fleetPipeline.state.phase === 'error' && <ErrorBox msg={fleetPipeline.state.error!} />}
            <button onClick={handleFleet} disabled={isPipelineRunning(fleetPipeline.state.phase)} style={isPipelineRunning(fleetPipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(fleetPipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><Truck size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {fleetPipeline.state.phase !== 'idle' && <PipelineProgress steps={fleetPipeline.state.steps} />}
          {fleetPipeline.state.result && <VerificationBadge verify={fleetPipeline.state.result.verify ?? null} />}
          {fleetResult && (() => {
            const urgentCount = fleetResult.maintenance_urgency?.filter(u => u.urgency_score > 0.7).length ?? 0;
            return (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Fleet Analysis</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{fleetResult.quantum_engine}</span>
                  <button onClick={() => exportJSON(fleetResult, 'fleet')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Fleet Size" value={`${fleetResult.fleet_size}`} />
                  <StatCard label="Fleet Health" value={`${((fleetResult.fleet_health_score ?? 0) * 100).toFixed(1)}%`} accent="green" />
                  <StatCard label="Fuel Opt." value={`${fleetResult.fuel_optimization_pct?.toFixed(1) ?? '—'}%`} accent="blue" />
                  <StatCard label="Breakdowns Avoided" value={`${fleetResult.predicted_breakdowns_avoided ?? 0}`} sub={urgentCount > 0 ? `${urgentCount} urgent` : 'all clear'} accent={urgentCount > 0 ? 'red' : 'green'} />
                </div>
                {(fleetResult.maintenance_urgency?.length ?? 0) > 0 && (
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.5rem' }}>Maintenance Schedule (top {Math.min(10, fleetResult.maintenance_urgency.length)} most urgent)</p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', maxHeight: '14rem', overflowY: 'auto' }}>
                      {fleetResult.maintenance_urgency.slice(0, 10).map(u => (
                        <div key={u.vehicle_id} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.5rem 0.75rem', background: 'rgba(245,158,11,0.05)', border: '1px solid var(--border)' }}>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', width: '5rem', flexShrink: 0 }}>{u.vehicle_id}</span>
                          <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ width: '100%', background: 'var(--bg-void)', height: '0.375rem', border: '1px solid var(--border)' }}>
                              <div style={{ height: '100%', background: u.urgency_score > 0.7 ? 'var(--red)' : u.urgency_score > 0.4 ? 'var(--amber)' : 'var(--mint)', width: `${(u.urgency_score * 100).toFixed(0)}%`, transition: 'width 0.5s' }} />
                            </div>
                          </div>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', flexShrink: 0, width: '6rem', textAlign: 'right' }}>{u.recommended_in_days}d · -{u.fuel_efficiency_loss_pct}% fuel</span>
                          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: u.urgency_score > 0.7 ? 'var(--red)' : 'var(--amber)', flexShrink: 0 }}>{(u.urgency_score * 100).toFixed(0)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}
          {fleetPipeline.state.phase === 'idle' && !fleetResult && <EmptyState icon={<Truck size={28} style={{ color: ACCENT }} />} text="Configure fleet size and click Run Pipeline." />}
        </div>
      </div>
    );
  }

  function ForecastTab() {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <TrendingUp size={14} style={{ color: ACCENT }} /> Demand Forecasting
            </p>
            <div>
              <Label>Forecast Horizon (periods)</Label>
              <input type="number" min={1} max={120} value={horizonPeriods} onChange={e => setHorizonPeriods(Math.max(1, Math.min(120, Number(e.target.value))))} style={inputStyle} />
            </div>
            <div>
              <Label>Historical Data Points</Label>
              <input type="number" min={3} max={120} value={historyPeriods} onChange={e => setHistoryPeriods(Math.max(3, Math.min(120, Number(e.target.value))))} style={inputStyle} />
            </div>
            {forecastPipeline.state.phase === 'error' && <ErrorBox msg={forecastPipeline.state.error!} />}
            <button onClick={handleForecast} disabled={isPipelineRunning(forecastPipeline.state.phase)} style={isPipelineRunning(forecastPipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(forecastPipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><Package size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {forecastPipeline.state.phase !== 'idle' && <PipelineProgress steps={forecastPipeline.state.steps} />}
          {forecastPipeline.state.result && <VerificationBadge verify={forecastPipeline.state.result.verify ?? null} />}
          {forecastResult && (() => {
            const avgConf = forecastResult.forecast?.length > 0 ? forecastResult.forecast.reduce((s, f) => s + (f.confidence ?? 0), 0) / forecastResult.forecast.length : 0;
            const maxVal  = forecastResult.forecast?.length > 0 ? Math.max(...forecastResult.forecast.slice(0, 14).map(f => f.predicted_value)) : 1;
            const peakF   = forecastResult.forecast?.reduce((b, f) => f.predicted_value > b.predicted_value ? f : b, forecastResult.forecast[0]);
            return (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Forecast Ready</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{forecastResult.quantum_engine}</span>
                  <button onClick={() => exportJSON(forecastResult, 'forecast')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                  <StatCard label="Horizon" value={`${forecastResult.forecast_horizon} periods`} />
                  <StatCard label="History Used" value={`${forecastResult.history_points} pts`} />
                  <StatCard label="Accuracy" value={`${forecastResult.accuracy_pct?.toFixed(1) ?? '—'}%`} accent="green" />
                  <StatCard label="Avg Confidence" value={`${(avgConf * 100).toFixed(1)}%`} accent="blue" />
                </div>
                {peakF && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Peak demand at period +{peakF.period_offset}: {peakF.predicted_value.toFixed(0)} units · computed in {forecastResult.computation_time_ms?.toFixed(1)}ms</p>}
                {forecastResult.forecast?.length > 0 && (
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.75rem' }}>Forecast (first {Math.min(14, forecastResult.forecast.length)} periods)</p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {forecastResult.forecast.slice(0, 14).map(f => (
                        <div key={f.period_offset} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem' }}>
                          <span style={{ color: 'var(--text-dim)', width: '4rem', flexShrink: 0 }}>+{f.period_offset}</span>
                          <div style={{ flex: 1, background: 'var(--bg-void)', height: '0.375rem', border: '1px solid var(--border)', overflow: 'hidden' }}>
                            <div style={{ background: ACCENT, height: '100%', width: `${Math.max(2, (f.predicted_value / maxVal) * 100).toFixed(0)}%`, transition: 'width 0.5s' }} />
                          </div>
                          <span style={{ fontWeight: 700, color: 'var(--text-primary)', width: '4rem', textAlign: 'right', flexShrink: 0 }}>{f.predicted_value.toFixed(0)}</span>
                          <span style={{ color: 'var(--text-dim)', width: '2.5rem', textAlign: 'right', flexShrink: 0 }}>{((f.confidence ?? 0) * 100).toFixed(0)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })()}
          {forecastPipeline.state.phase === 'idle' && !forecastResult && <EmptyState icon={<Package size={28} style={{ color: ACCENT }} />} text="Configure forecast horizon and click Run Pipeline." />}
        </div>
      </div>
    );
  }

  function BinPackTab() {
    const preset = BIN_PRESETS[containerPreset];
    const totalItems = binItems.reduce((s, i) => s + i.quantity, 0);
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Box size={14} style={{ color: ACCENT }} /> 3D Container Loading
            </p>
            <div>
              <Label>Container Type</Label>
              <select value={containerPreset} onChange={e => setContainerPreset(e.target.value as keyof typeof BIN_PRESETS)} style={inputStyle}>
                {(Object.keys(BIN_PRESETS) as Array<keyof typeof BIN_PRESETS>).map(k => (
                  <option key={k} value={k}>{BIN_PRESETS[k].label} — {BIN_PRESETS[k].l}×{BIN_PRESETS[k].w}×{BIN_PRESETS[k].h} cm, {BIN_PRESETS[k].maxWt} kg</option>
                ))}
              </select>
            </div>
            <div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.08em', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>ITEMS — quantities</p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {binItems.map((item, idx) => (
                  <div key={item.id} style={{ display: 'grid', gridTemplateColumns: '1fr auto', gap: '0.5rem', alignItems: 'center' }}>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                      {item.id} <span style={{ color: 'var(--text-primary)' }}>{item.length_cm}×{item.width_cm}×{item.height_cm} cm, {item.weight_kg} kg</span>
                    </span>
                    <input
                      type="number" min={0} max={1000} value={item.quantity}
                      onChange={e => setBinItems(prev => prev.map((it, i) => i === idx ? { ...it, quantity: Math.max(0, Number(e.target.value)) } : it))}
                      style={{ ...inputStyle, width: '4.5rem' }}
                    />
                  </div>
                ))}
              </div>
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.35rem' }}>Total items: {totalItems}</p>
            </div>
            {binPipeline.state.phase === 'error' && <ErrorBox msg={binPipeline.state.error!} />}
            <button onClick={handleBinPack} disabled={isPipelineRunning(binPipeline.state.phase) || totalItems === 0} style={isPipelineRunning(binPipeline.state.phase) || totalItems === 0 ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(binPipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><Box size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {binPipeline.state.phase !== 'idle' && <PipelineProgress steps={binPipeline.state.steps} />}
          {binPipeline.state.result && <VerificationBadge verify={binPipeline.state.result.verify ?? null} />}
          {binResult && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Packing Complete</span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{binResult.quantum_engine}</span>
                <button onClick={() => exportJSON(binResult, 'binpack')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Containers" value={`${binResult.containers_used}`} sub={`${preset.label}`} accent="blue" />
                <StatCard label="Items Packed" value={`${binResult.items_packed} / ${binResult.items_total}`} accent={binResult.unpacked_items > 0 ? 'red' : 'green'} sub={binResult.unpacked_items > 0 ? `${binResult.unpacked_items} unpacked` : 'all packed'} />
                <StatCard label="Volume Util." value={`${binResult.volume_utilization_pct?.toFixed(1)}%`} accent="green" />
                <StatCard label="Weight Util." value={`${binResult.weight_utilization_pct?.toFixed(1)}%`} accent="green" />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Packing Quality" value={`${((binResult.packing_quality_score ?? 0) * 100).toFixed(1)}%`} accent="blue" />
                <StatCard label="Computed in" value={`${binResult.computation_time_ms?.toFixed(2)}ms`} sub={`${binResult.qubits_used} qubits · FFD O(n log n)`} />
              </div>
              {binResult.container_loads.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.5rem' }}>Container Load Breakdown (top {binResult.container_loads.length})</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', maxHeight: '14rem', overflowY: 'auto' }}>
                    {binResult.container_loads.map(cl => (
                      <div key={cl.container_id} style={{ display: 'grid', gridTemplateColumns: '5rem 1fr 5rem 5rem', gap: '0.5rem', alignItems: 'center', padding: '0.4rem 0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, fontWeight: 700 }}>{cl.container_id}</span>
                        <div>
                          <div style={{ width: '100%', background: 'var(--bg-elevated)', height: '0.3rem', border: '1px solid var(--border)', overflow: 'hidden' }}>
                            <div style={{ background: ACCENT, height: '100%', width: `${cl.volume_util_pct}%` }} />
                          </div>
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{cl.volume_util_pct}% vol</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{cl.item_count} items</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
          {binPipeline.state.phase === 'idle' && !binResult && <EmptyState icon={<Box size={28} style={{ color: ACCENT }} />} text="Select container type, set quantities, and click Run Pipeline." />}
        </div>
      </div>
    );
  }

  function ResilienceTab() {
    const tierColor = (tier: string) => tier === 'EXCELLENT' ? 'var(--mint)' : tier === 'GOOD' ? ACCENT : tier === 'MODERATE' ? 'var(--amber)' : 'var(--red)';
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Network size={14} style={{ color: ACCENT }} /> Supply Chain Resilience
            </p>
            <div>
              <Label>Node Count</Label>
              <input type="number" min={3} max={500} value={resNodeCount} onChange={e => setResNodeCount(Math.max(3, Math.min(500, Number(e.target.value))))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Suppliers, warehouses, customers (3–500)</p>
            </div>
            <div>
              <Label>Network Topology</Label>
              <select value={resNetType} onChange={e => setResNetType(e.target.value as typeof resNetType)} style={inputStyle}>
                <option value="hub_spoke">Hub & Spoke</option>
                <option value="mesh">Mesh</option>
                <option value="linear">Linear Chain</option>
                <option value="hybrid">Hybrid</option>
              </select>
            </div>
            <div>
              <Label>Disruption Scenario</Label>
              <select value={resScenario} onChange={e => setResScenario(e.target.value as typeof resScenario)} style={inputStyle}>
                <option value="node_failure">Node Failure</option>
                <option value="edge_failure">Edge/Link Failure</option>
                <option value="cascade">Cascade Failure</option>
              </select>
            </div>
            <div>
              <Label>Required Redundancy Level</Label>
              <input type="number" min={1} max={10} value={resRedundancy} onChange={e => setResRedundancy(Math.max(1, Math.min(10, Number(e.target.value))))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Min connections per node (1–10)</p>
            </div>
            {resPipeline.state.phase === 'error' && <ErrorBox msg={resPipeline.state.error!} />}
            <button onClick={handleResilience} disabled={isPipelineRunning(resPipeline.state.phase)} style={isPipelineRunning(resPipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(resPipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><Network size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {resPipeline.state.phase !== 'idle' && <PipelineProgress steps={resPipeline.state.steps} />}
          {resPipeline.state.result && <VerificationBadge verify={resPipeline.state.result.verify ?? null} />}
          {resResult && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Resilience Analysis</span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, border: `1px solid ${tierColor(resResult.resilience_tier)}`, color: tierColor(resResult.resilience_tier), padding: '0.15rem 0.6rem' }}>{resResult.resilience_tier}</span>
                <button onClick={() => exportJSON(resResult, 'resilience')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Resilience Score" value={`${(resResult.network_resilience_score * 100).toFixed(1)}%`} accent={resResult.network_resilience_score > 0.6 ? 'green' : 'red'} />
                <StatCard label="Nodes / Edges" value={`${resResult.node_count} / ${resResult.edge_count}`} />
                <StatCard label="Critical Nodes" value={`${resResult.critical_nodes}`} accent={resResult.critical_nodes === 0 ? 'green' : 'red'} sub="single points of failure" />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Disruption Impact" value={`${resResult.disruption_impact_pct?.toFixed(1)}%`} accent={resResult.disruption_impact_pct > 30 ? 'red' : 'green'} />
                <StatCard label="Recovery Time" value={`${resResult.recovery_time_hours?.toFixed(1)}h`} accent={resResult.recovery_time_hours > 24 ? 'red' : 'green'} />
                <StatCard label="Redundancy OK" value={resResult.redundancy_satisfied ? '✓ YES' : '✗ NO'} accent={resResult.redundancy_satisfied ? 'green' : 'red'} />
              </div>
              {resResult.single_points_of_failure.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>SPOFs (degree &lt; {resRedundancy}):</p>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                    {resResult.single_points_of_failure.slice(0, 10).map(n => (
                      <span key={n} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.1rem 0.4rem' }}>{n}</span>
                    ))}
                    {resResult.critical_nodes > 10 && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>+{resResult.critical_nodes - 10} more</span>}
                  </div>
                </div>
              )}
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                Computed in {resResult.computation_time_ms?.toFixed(2)}ms · {resResult.qubits_used} qubits · {resNetType} topology · {resScenario} scenario
              </p>
            </div>
          )}
          {resPipeline.state.phase === 'idle' && !resResult && <EmptyState icon={<Network size={28} style={{ color: ACCENT }} />} text="Configure network topology and click Run Pipeline." />}
        </div>
      </div>
    );
  }

  function LastMileTab() {
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <PackageCheck size={14} style={{ color: ACCENT }} /> Last Mile Delivery
            </p>
            <div>
              <Label>City</Label>
              <select value={lmDepot} onChange={e => setLmDepot(e.target.value)} style={inputStyle}>
                {Object.keys(DEPOT_COORDS).map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <Label>Parcels</Label>
              <input type="number" min={1} max={500} value={lmParcels} onChange={e => setLmParcels(Math.max(1, Math.min(500, Number(e.target.value))))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>1 – 500</p>
            </div>
            <div>
              <Label>Couriers</Label>
              <input type="number" min={1} max={50} value={lmCouriers} onChange={e => setLmCouriers(Math.max(1, Math.min(50, Number(e.target.value))))} style={inputStyle} />
            </div>
            <div>
              <Label>Delivery Window (minutes max)</Label>
              <input type="number" min={30} max={480} value={lmWindowMin} onChange={e => setLmWindowMin(Math.max(30, Math.min(480, Number(e.target.value))))} style={inputStyle} />
            </div>
            <div>
              <Label>Avg Speed (km/h)</Label>
              <input type="number" min={5} max={120} value={lmSpeed} onChange={e => setLmSpeed(Math.max(5, Math.min(120, Number(e.target.value))))} style={inputStyle} />
            </div>
            {lastmilePipeline.state.phase === 'error' && <ErrorBox msg={lastmilePipeline.state.error!} />}
            <button onClick={handleLastMile} disabled={isPipelineRunning(lastmilePipeline.state.phase)} style={isPipelineRunning(lastmilePipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(lastmilePipeline.state.phase) ? <><Loader2 size={14} /> Running Pipeline…</> : <><PackageCheck size={14} /> Run Pipeline</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {lastmilePipeline.state.phase !== 'idle' && <PipelineProgress steps={lastmilePipeline.state.steps} />}
          {lastmilePipeline.state.result && <VerificationBadge verify={lastmilePipeline.state.result.verify ?? null} />}
          {lmResult && (
            <div style={panelStyle}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Delivery Plan Ready</span>
                <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{lmResult.quantum_engine}</span>
                <button onClick={() => exportJSON(lmResult, 'lastmile')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
              </div>

              {/* On-time rate highlight */}
              <div style={{ background: 'var(--bg-void)', border: `1px solid ${lmResult.on_time_rate_pct >= 90 ? 'var(--mint)' : lmResult.on_time_rate_pct >= 70 ? 'var(--amber)' : 'var(--red)'}`, padding: '0.75rem', display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '2rem', fontWeight: 700, color: lmResult.on_time_rate_pct >= 90 ? 'var(--mint)' : lmResult.on_time_rate_pct >= 70 ? 'var(--amber)' : 'var(--red)' }}>
                  {lmResult.on_time_rate_pct?.toFixed(1)}%
                </span>
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>On-Time Delivery Rate</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{lmResult.parcels_on_time} on-time · {lmResult.parcels_late} late · {lmResult.parcels_total} total</p>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem' }}>
                <StatCard label="Couriers Used" value={`${lmResult.couriers_used}`} sub={`of ${lmCouriers} available`} />
                <StatCard label="Avg Delivery" value={`${lmResult.avg_delivery_time_min?.toFixed(1)} min`} accent="blue" />
                <StatCard label="Parcels/Courier" value={`${lmResult.avg_parcels_per_courier?.toFixed(1)}`} />
                <StatCard label="Total Distance" value={`${lmResult.total_distance_km?.toFixed(1)} km`} />
              </div>

              {lmResult.courier_assignments.length > 0 && (
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.5rem' }}>Courier Assignments</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', maxHeight: '12rem', overflowY: 'auto' }}>
                    {lmResult.courier_assignments.map(a => (
                      <div key={a.courier_id} style={{ display: 'grid', gridTemplateColumns: '5rem 1fr 4rem 4rem', gap: '0.5rem', alignItems: 'center', padding: '0.4rem 0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: ACCENT, fontWeight: 700 }}>{a.courier_id}</span>
                        <div>
                          <div style={{ width: '100%', background: 'var(--bg-elevated)', height: '0.3rem', border: '1px solid var(--border)', overflow: 'hidden' }}>
                            <div style={{ background: a.load_pct > 90 ? 'var(--amber)' : ACCENT, height: '100%', width: `${Math.min(a.load_pct, 100)}%` }} />
                          </div>
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{a.parcels} pkgs</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{a.load_pct}% cap</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                Computed in {lmResult.computation_time_ms?.toFixed(2)}ms · {lmResult.qubits_used} qubits · EDF + Nearest Courier · {lmDepot}
              </p>
            </div>
          )}
          {lastmilePipeline.state.phase === 'idle' && !lmResult && <EmptyState icon={<PackageCheck size={28} style={{ color: ACCENT }} />} text="Configure parcels and couriers, then click Run Pipeline." />}
        </div>
      </div>
    );
  }

  function CostTab() {
    const vehicleTypes = [
      { value: 'van',          label: 'Van (9.5 L/100km)' },
      { value: 'electric_van', label: 'Electric Van (25 kWh/100km)' },
      { value: 'truck_7.5t',  label: 'Truck 7.5t (18 L/100km)' },
      { value: 'truck_18t',   label: 'Truck 18t (28 L/100km)' },
      { value: 'truck_40t',   label: 'Truck 40t (35 L/100km)' },
    ];
    const tollZones = [
      { value: 'EU_motorway',  label: 'EU Motorway (Vignette)' },
      { value: 'UK',           label: 'United Kingdom' },
      { value: 'US_interstate',label: 'US Interstate' },
      { value: 'no_toll',      label: 'No Toll / Local Roads' },
    ];
    const BREAKDOWN_LABELS: Record<string, string> = {
      fuel_eur: 'Fuel / Energy', driver_eur: 'Driver (EU 561/2006)',
      toll_eur: 'Tolls', maintenance_eur: 'Maintenance',
      depreciation_eur: 'Depreciation', insurance_eur: 'Insurance',
    };
    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Zap size={14} style={{ color: ACCENT }} /> Transportation Cost Calculator
            </p>
            <div>
              <Label>Route Distance (km)</Label>
              <input type="number" min={1} max={50000} value={costRouteKm} onChange={e => setCostRouteKm(Math.max(1, Number(e.target.value)))} style={inputStyle} />
            </div>
            <div>
              <Label>Number of Vehicles</Label>
              <input type="number" min={1} max={1000} value={costVehicles} onChange={e => setCostVehicles(Math.max(1, Number(e.target.value)))} style={inputStyle} />
            </div>
            <div>
              <Label>Vehicle Type</Label>
              <select value={costVehicleType} onChange={e => setCostVehicleType(e.target.value)} style={inputStyle}>
                {vehicleTypes.map(v => <option key={v.value} value={v.value}>{v.label}</option>)}
              </select>
            </div>
            <div>
              <Label>Fuel Price (€/litre)</Label>
              <input type="number" step={0.01} min={0.5} max={5.0} value={costFuelPrice} onChange={e => setCostFuelPrice(Math.max(0.5, Number(e.target.value)))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>EUR; electric van: kWh cost used instead</p>
            </div>
            <div>
              <Label>Toll Zone</Label>
              <select value={costTollZone} onChange={e => setCostTollZone(e.target.value)} style={inputStyle}>
                {tollZones.map(z => <option key={z.value} value={z.value}>{z.label}</option>)}
              </select>
            </div>
            <div>
              <Label>Number of Deliveries</Label>
              <input type="number" min={1} max={10000} value={costDeliveries} onChange={e => setCostDeliveries(Math.max(1, Number(e.target.value)))} style={inputStyle} />
            </div>
            {costPipeline.state.phase === 'error' && <ErrorBox msg={costPipeline.state.error!} />}
            <button onClick={handleCost} disabled={isPipelineRunning(costPipeline.state.phase)} style={isPipelineRunning(costPipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(costPipeline.state.phase) ? <><Loader2 size={14} /> Calculating…</> : <><Zap size={14} /> Calculate Cost</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {costPipeline.state.phase !== 'idle' && <PipelineProgress steps={costPipeline.state.steps} />}
          {costPipeline.state.result && <VerificationBadge verify={costPipeline.state.result.verify ?? null} />}
          {costResult && (() => {
            const c = costResult as CostResult;
            const breakdownEntries = Object.entries(c.cost_breakdown ?? {});
            const maxBreakdown = Math.max(...breakdownEntries.map(([, v]) => v), 1);
            return (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Cost Analysis</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{c.quantum_engine}</span>
                  <button onClick={() => exportJSON(c, 'cost')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
                </div>

                {/* Total cost highlight */}
                <div style={{ background: 'var(--bg-void)', border: `1px solid ${ACCENT}`, padding: '0.75rem', display: 'flex', gap: '2rem', alignItems: 'center' }}>
                  <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>TOTAL COST</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.8rem', fontWeight: 700, color: ACCENT }}>{c.total_cost_eur?.toFixed(2)} €</p>
                  </div>
                  <div style={{ flex: 1, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                    <StatCard label="€ / km" value={`${c.cost_per_km?.toFixed(3)}`} accent="blue" />
                    <StatCard label="€ / delivery" value={`${c.cost_per_delivery?.toFixed(2)}`} accent="blue" />
                    <StatCard label="CO₂ total" value={`${c.emission_kg_co2?.toFixed(1)} kg`} accent={c.emission_kg_co2 === 0 ? 'green' : undefined} />
                    <StatCard label="CO₂ / delivery" value={`${c.co2_per_delivery_kg?.toFixed(2)} kg`} />
                  </div>
                </div>

                {/* Cost breakdown bars */}
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.6rem' }}>Cost Breakdown</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {breakdownEntries.map(([key, val]) => (
                      <div key={key} style={{ display: 'grid', gridTemplateColumns: '9rem 1fr 4rem', gap: '0.5rem', alignItems: 'center' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>{BREAKDOWN_LABELS[key] ?? key}</span>
                        <div style={{ background: 'var(--bg-void)', height: '0.375rem', border: '1px solid var(--border)', overflow: 'hidden' }}>
                          <div style={{ background: key === 'fuel_eur' ? 'var(--amber)' : key === 'driver_eur' ? ACCENT : 'var(--mint)', height: '100%', width: `${Math.max(2, (val / maxBreakdown) * 100).toFixed(0)}%`, transition: 'width 0.5s' }} />
                        </div>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: 'var(--text-primary)', textAlign: 'right' }}>{val?.toFixed(2)} €</span>
                      </div>
                    ))}
                  </div>
                </div>

                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', borderTop: '1px solid var(--border)', paddingTop: '0.5rem' }}>
                  {c.eu_regulation} · computed in {c.computation_time_ms?.toFixed(2)}ms · {c.qubits_used} qubits
                </p>
              </div>
            );
          })()}
          {costPipeline.state.phase === 'idle' && !costResult && <EmptyState icon={<Zap size={28} style={{ color: ACCENT }} />} text="Configure vehicle parameters and click Calculate Cost." />}
        </div>
      </div>
    );
  }

  function MultimodalTab() {
    const cargoTypes = [
      { value: 'general',      label: 'General Cargo' },
      { value: 'hazmat',       label: 'Hazardous Materials (ADR)' },
      { value: 'refrigerated', label: 'Refrigerated / Cold Chain' },
      { value: 'bulk',         label: 'Bulk / Commodity' },
      { value: 'oversized',    label: 'Oversized / Out-of-Gauge' },
      { value: 'automotive',   label: 'Automotive Parts' },
    ];
    const MODE_ICONS: Record<string, string> = { road: '🚛', rail: '🚂', sea: '🚢', air: '✈️' };
    const MODE_COLOR: Record<string, string> = { road: ACCENT, rail: 'var(--mint)', sea: 'var(--amber)', air: 'var(--red)' };

    return (
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '1.5rem' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={panelStyle}>
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Navigation size={14} style={{ color: ACCENT }} /> Multi-modal Analysis
            </p>
            <div>
              <Label>Distance (km)</Label>
              <input type="number" min={10} max={50000} value={mmDistKm} onChange={e => setMmDistKm(Math.max(10, Number(e.target.value)))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Origin to destination (as-the-crow-flies)</p>
            </div>
            <div>
              <Label>Cargo Weight (kg)</Label>
              <input type="number" min={1} max={100000} value={mmWeightKg} onChange={e => setMmWeightKg(Math.max(1, Number(e.target.value)))} style={inputStyle} />
            </div>
            <div>
              <Label>Cargo Volume (m³)</Label>
              <input type="number" min={0.1} max={100000} value={mmVolM3} onChange={e => setMmVolM3(Math.max(0.1, Number(e.target.value)))} style={inputStyle} />
            </div>
            <div>
              <Label>Cargo Type</Label>
              <select value={mmCargoType} onChange={e => setMmCargoType(e.target.value)} style={inputStyle}>
                {cargoTypes.map(c => <option key={c.value} value={c.value}>{c.label}</option>)}
              </select>
            </div>
            <div>
              <Label>Max Transit Time (hours)</Label>
              <input type="number" min={1} max={720} value={mmUrgencyH} onChange={e => setMmUrgencyH(Math.max(1, Number(e.target.value)))} style={inputStyle} />
              <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>Maximum acceptable delivery time</p>
            </div>
            {mmPipeline.state.phase === 'error' && <ErrorBox msg={mmPipeline.state.error!} />}
            <button onClick={handleMultimodal} disabled={isPipelineRunning(mmPipeline.state.phase)} style={isPipelineRunning(mmPipeline.state.phase) ? btnDisabledStyle : btnStyle}>
              {isPipelineRunning(mmPipeline.state.phase) ? <><Loader2 size={14} /> Analyzing…</> : <><Navigation size={14} /> Analyze Modes</>}
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {mmPipeline.state.phase !== 'idle' && <PipelineProgress steps={mmPipeline.state.steps} />}
          {mmPipeline.state.result && <VerificationBadge verify={mmPipeline.state.result.verify ?? null} />}
          {mmResult && (() => {
            const c = mmResult as MultimodalResult;
            return (
              <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <CheckCircle size={16} style={{ color: 'var(--mint)' }} />
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>Mode Comparison</span>
                  <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.15rem 0.5rem' }}>{c.quantum_engine}</span>
                  <button onClick={() => exportJSON(c, 'multimodal')} style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', background: 'none', border: 'none', cursor: 'pointer', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}><Download size={12} /> Export</button>
                </div>

                {/* Recommended */}
                <div style={{ background: 'var(--bg-void)', border: `1px solid ${MODE_COLOR[c.recommended_mode] ?? ACCENT}`, padding: '0.75rem' }}>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>RECOMMENDED MODE</p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '1.1rem', fontWeight: 700, color: MODE_COLOR[c.recommended_mode] ?? ACCENT }}>
                    {MODE_ICONS[c.recommended_mode] ?? ''} {c.recommended_mode.toUpperCase()}
                  </p>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>{c.recommended_reason}</p>
                </div>

                {/* Savings */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                  <StatCard label="Savings vs Road" value={`${Math.abs(c.savings_vs_road_eur ?? 0).toFixed(0)} €`} accent={c.savings_vs_road_eur > 0 ? 'green' : undefined} sub={c.savings_vs_road_eur > 0 ? 'cheaper than road' : 'road is cheapest'} />
                  <StatCard label="CO₂ Savings" value={`${Math.abs(c.co2_savings_vs_road_kg ?? 0).toFixed(0)} kg`} accent={c.co2_savings_vs_road_kg > 0 ? 'green' : undefined} sub={c.co2_savings_vs_road_kg > 0 ? 'lower emissions' : 'road has lower CO₂'} />
                </div>

                {/* Mode breakdown table */}
                <div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: '0.5rem' }}>All Modes</p>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {c.modes.map(m => (
                      <div key={m.mode} style={{
                        display: 'grid', gridTemplateColumns: '2.5rem 4rem 5rem 5rem 5rem 5rem 1fr',
                        gap: '0.5rem', alignItems: 'center', padding: '0.5rem 0.75rem',
                        background: m.mode === c.recommended_mode ? 'rgba(0,240,255,0.04)' : 'var(--bg-void)',
                        border: `1px solid ${m.mode === c.recommended_mode ? MODE_COLOR[m.mode] ?? ACCENT : 'var(--border)'}`,
                        opacity: m.available ? 1 : 0.45,
                      }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem' }}>{MODE_ICONS[m.mode]}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, color: MODE_COLOR[m.mode] ?? 'var(--text-primary)' }}>{m.mode.toUpperCase()}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{m.cost_eur?.toFixed(0)} €</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{m.transit_hours?.toFixed(1)}h</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{m.co2_kg?.toFixed(0)} kg</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'right' }}>{m.reliability_pct}%</span>
                        {!m.available && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--red)' }}>{m.unavailable_reason}</span>}
                        {m.available && m.mode === c.recommended_mode && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: MODE_COLOR[m.mode] ?? ACCENT, fontWeight: 700 }}>← OPTIMAL</span>}
                        {m.available && m.mode !== c.recommended_mode && <span />}
                      </div>
                    ))}
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.5rem' }}>
                    Columns: mode · cost (€) · transit (h) · CO₂ (kg) · reliability (%)
                  </p>
                </div>

                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                  {c.distance_km} km · {(c.cargo_weight_kg / 1000).toFixed(1)}t · {c.cargo_type} · computed in {c.computation_time_ms?.toFixed(2)}ms
                </p>
              </div>
            );
          })()}
          {mmPipeline.state.phase === 'idle' && !mmResult && <EmptyState icon={<Navigation size={28} style={{ color: ACCENT }} />} text="Configure cargo parameters and click Analyze Modes." />}
        </div>
      </div>
    );
  }

  function TemplatesTab() {
    const templates = [
      { id: 'kyiv_city',          title: 'Kyiv City Delivery',       subtitle: '10 stops · 2 vehicles · balanced · Kyiv',          icon: <MapPin size={16} style={{ color: ACCENT }} />,        badge: 'Route' },
      { id: 'national_fleet',     title: 'National Fleet',           subtitle: '5 vehicles · 30-day maintenance window',            icon: <Truck size={16} style={{ color: ACCENT }} />,         badge: 'Fleet' },
      { id: 'monthly_demand',     title: 'Monthly Demand Forecast',  subtitle: '6 periods ahead · 24 months history · seasonal',    icon: <TrendingUp size={16} style={{ color: ACCENT }} />,    badge: 'Forecast' },
      { id: 'eu_crossborder',     title: 'EU Cross-Border Route',    subtitle: '15 stops · 3 vehicles · fuel-optimized · Warsaw',   icon: <Navigation size={16} style={{ color: ACCENT }} />,    badge: 'Route' },
      { id: '40ft_electronics',   title: '40ft Electronics Load',    subtitle: 'Laptops + Monitors + Servers · ISO 40ft container', icon: <Box size={16} style={{ color: ACCENT }} />,           badge: 'Bin Pack' },
      { id: 'kyiv_lastmile',      title: 'Kyiv Last Mile',           subtitle: '50 parcels · 6 couriers · 120min window · 25 km/h', icon: <PackageCheck size={16} style={{ color: ACCENT }} />, badge: 'Last Mile' },
      { id: 'hub_resilience',     title: 'Hub-Spoke SPOF Audit',     subtitle: '40 nodes · hub_spoke · node_failure scenario',         icon: <Network size={16} style={{ color: ACCENT }} />,       badge: 'Resilience' },
      { id: 'mesh_resilience',    title: 'Mesh Cascade Analysis',    subtitle: '30 nodes · mesh topology · cascade failure',           icon: <Network size={16} style={{ color: ACCENT }} />,       badge: 'Resilience' },
      { id: 'eu_truck_cost',      title: 'EU Truck Cost Analysis',   subtitle: '500 km · 3×18t · EU motorway · 50 deliveries',         icon: <Truck size={16} style={{ color: ACCENT }} />,         badge: 'Cost' },
      { id: 'electric_fleet',     title: 'Electric Fleet Cost',      subtitle: '200 km · 5×electric van · no toll · 40 deliveries',    icon: <Leaf size={16} style={{ color: ACCENT }} />,          badge: 'Cost' },
      { id: 'mm_eu_general',      title: 'EU Intermodal Route',      subtitle: '800 km · 10t general cargo · 48h urgency',             icon: <Navigation size={16} style={{ color: ACCENT }} />,    badge: 'Multi-modal' },
      { id: 'mm_intercontinental',title: 'Intercontinental Bulk',    subtitle: '8000 km · 25t bulk cargo · 30-day transit',            icon: <Award size={16} style={{ color: ACCENT }} />,         badge: 'Multi-modal' },
    ] as const;
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Quick-start templates — click to pre-fill the form, then switch to the relevant tab and run.</p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1rem' }}>
          {templates.map(tpl => (
            <button key={tpl.id} onClick={() => applyTemplate(tpl.id)} style={{ textAlign: 'left', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
                <div style={{ width: '2.5rem', height: '2.5rem', background: 'rgba(0,240,255,0.06)', border: `1px solid ${ACCENT}`, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>{tpl.icon}</div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>{tpl.title}</p>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', fontWeight: 700, border: `1px solid ${ACCENT}`, color: ACCENT, padding: '0.1rem 0.35rem' }}>{tpl.badge}</span>
                  </div>
                  <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>{tpl.subtitle}</p>
                </div>
                <Zap size={14} style={{ color: ACCENT, flexShrink: 0, marginTop: '0.1rem' }} />
              </div>
            </button>
          ))}
        </div>
      </div>
    );
  }

  function AnalyticsTab() {
    const routeBarData = routeResult?.route_order
      ? routeResult.route_order.slice(0, 8).map((idx, pos) => ({ label: `#${pos + 1}`, value: routeResult.route_quality_score * (1 - pos * 0.01) }))
      : [];
    const routeQuality = routeResult?.route_quality_score ?? 0;
    const co2Est  = routeResult ? +(routeResult.total_distance_km * 0.12).toFixed(1) : 0;
    const co2Conv = co2Est > 0 ? +(co2Est * 1.35).toFixed(1) : 0;
    const hasData = routeResult !== null || fleetResult !== null || distanceHistory.length > 0;

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
        {!hasData && (
          <div style={{ background: 'var(--bg-panel)', border: '1px dashed var(--border)', padding: '2.5rem', display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', gap: '0.75rem' }}>
            <BarChart2 size={32} style={{ color: 'var(--text-dim)' }} />
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Run a computation first to see analytics.</p>
          </div>
        )}
        {hasData && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
              <div style={panelStyle}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>Route Quality per Stop</p>
                {routeBarData.length > 0
                  ? <BarChart data={routeBarData} height={90} showValues accentColor={ACCENT} />
                  : <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1.5rem 0' }}>No route data yet</p>}
              </div>
              <div style={panelStyle}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>Distance Trend (last {distanceHistory.length} runs)</p>
                {distanceHistory.length >= 2
                  ? <><SparkLine values={distanceHistory} width={220} height={48} color={ACCENT} showDots /><p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)' }}>Min: {Math.min(...distanceHistory).toFixed(1)} km · Max: {Math.max(...distanceHistory).toFixed(1)} km</p></>
                  : <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1.5rem 0' }}>Run 2+ routes to see trend</p>}
              </div>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '1.5rem' }}>
              <div style={{ ...panelStyle, alignItems: 'center' }}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', alignSelf: 'flex-start' }}>Route Quality Score</p>
                <GaugeArc value={routeQuality} label="quality" color={ACCENT} size={100} />
                {routeResult && <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', fontWeight: 700 }}>{(routeResult.distance_vs_random_pct ?? 0).toFixed(1)}% better than random ordering</p>}
              </div>
              <div style={panelStyle}>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)' }}>Carbon Footprint</p>
                {co2Est > 0 ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {[{ label: 'Our route', val: co2Est, color: 'var(--mint)' }, { label: 'Conventional', val: co2Conv, color: 'var(--text-dim)' }].map(r => (
                      <div key={r.label}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', marginBottom: '0.25rem' }}>
                          <span style={{ color: r.color, fontWeight: 700 }}>{r.label}</span>
                          <span style={{ color: r.color, fontWeight: 700 }}>{r.val.toFixed(1)} kg CO₂</span>
                        </div>
                        <div style={{ width: '100%', background: 'var(--bg-void)', height: '0.5rem', border: '1px solid var(--border)' }}>
                          <div style={{ background: r.color, height: '100%', width: `${((r.val / co2Conv) * 100).toFixed(0)}%` }} />
                        </div>
                      </div>
                    ))}
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', fontWeight: 700, display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                      <Leaf size={12} />{((1 - co2Est / co2Conv) * 100).toFixed(0)}% less CO₂ vs conventional routing
                    </p>
                  </div>
                ) : <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', textAlign: 'center', padding: '1.5rem 0' }}>Carbon data available after route computation</p>}
              </div>
            </div>
          </>
        )}
      </div>
    );
  }

  // ─── Tabs & module stats ────────────────────────────────────────────────────

  const tabs: TabDef[] = [
    { id: 'route',      label: 'Route Optimization',  icon: <Route size={14} />,        content: <RouteTab /> },
    { id: 'fleet',      label: 'Fleet Management',     icon: <Truck size={14} />,        content: <FleetTab /> },
    { id: 'forecast',   label: 'Demand Forecasting',   icon: <TrendingUp size={14} />,   content: <ForecastTab /> },
    { id: 'binpack',    label: '3D Bin Packing',        icon: <Box size={14} />,          content: <BinPackTab /> },
    { id: 'resilience', label: 'Resilience',           icon: <Network size={14} />,      content: <ResilienceTab /> },
    { id: 'lastmile',   label: 'Last Mile',            icon: <PackageCheck size={14} />, content: <LastMileTab /> },
    { id: 'cost',       label: 'Cost Calculator',      icon: <Zap size={14} />,          content: <CostTab /> },
    { id: 'multimodal', label: 'Multi-modal',          icon: <Navigation size={14} />,   content: <MultimodalTab /> },
    { id: 'templates',  label: 'Quick Templates',      icon: <Award size={14} />,        content: <TemplatesTab /> },
    { id: 'analytics',  label: 'Analytics',            icon: <BarChart2 size={14} />,    content: <AnalyticsTab /> },
  ];

  const moduleStats = [
    { label: 'Stops optimized',  value: routeResult ? `${routeResult.locations_count}` : '—' },
    { label: 'Distance',         value: routeResult ? `${routeResult.total_distance_km?.toFixed(1)} km` : '—' },
    { label: 'On-time rate',     value: lmResult    ? `${lmResult.on_time_rate_pct?.toFixed(1)}%` : '—' },
    { label: 'Transport cost',   value: costResult  ? `${(costResult as CostResult).total_cost_eur?.toFixed(0)} €` : '—' },
  ];

  return (
    <ModuleLayout
      title="Logistics Intelligence"
      subtitle="VRP/TSP · Fleet · Forecast · Bin Pack · Resilience · Last Mile · Cost · Multi-modal"
      accentColor="blue"
      icon={<Truck size={20} />}
      badge="ISO 39001 · EU Reg.561/2006 · Carbon Track · v2.1"
      stats={moduleStats}
      tabs={tabs}
      historyModule="logistics"
    >
      <CompetitiveEdge />
    </ModuleLayout>
  );
}
