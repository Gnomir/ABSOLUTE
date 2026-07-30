'use client';

import { ModuleLayout } from '@/components/module/ModuleLayout';
import { PipelineProgress } from '@/components/module/PipelineProgress';
import { VerificationBadge } from '@/components/module/VerificationBadge';
import { useHistory } from '@/hooks/useHistory';
import { usePipeline, isPipelineRunning } from '@/hooks/usePipeline';
import apiClient from '@/lib/api-client';
import {
    AlertCircle, CheckCircle2, Cloud, Droplets, Flame,
    Loader2, Thermometer, Waves, Wind, Zap,
} from 'lucide-react';
import { useEffect, useState } from 'react';

// ─── Types matching actual backend ────────────────────────────────────────────

type ClimateRegion =
    | 'gulf_stream' | 'el_nino' | 'arctic' | 'tropical_pacific'
    | 'mediterranean' | 'monsoon_asia' | 'sahara' | 'amazon'
    | 'siberian' | 'antarctic';

type DisasterType =
    | 'hurricane' | 'flood' | 'drought' | 'wildfire'
    | 'heat_wave' | 'tsunami_risk' | 'blizzard' | 'tornado';

type RiskLevel = 'minimal' | 'low' | 'medium' | 'high' | 'critical';

interface ClimateRiskAssessment {
    disaster_type: DisasterType;
    probability: number;
    confidence: number;
    risk_level: RiskLevel;
    early_warning_hours: number;
    recommended_action: string;
    certification_id?: string;
    timestamp: number;
}

interface ClimatePredictionResponse {
    request_id: string;
    region: ClimateRegion;
    horizon_hours: number;
    risk_assessments: ClimateRiskAssessment[];
    bounding_oracle_latency_ms: number;
    spatial_search_latency_ms: number;
    total_sensors_processed: number;
    certification_valid: boolean;
    blockchain_hash?: string;
    timestamp: number;
}

interface OceanTurbulenceMetric {
    region: ClimateRegion;
    spiral_deviation: number;
    phi_resonance: number;
    turbulence_intensity: number;
    anomaly_detected: boolean;
    vortex_center?: { lat: number; lon: number };
    vortex_radius_km?: number;
    rotation_speed_ms?: number;
    timestamp: number;
}

interface UrbanHeatIslandResult {
    city_name: string;
    current_heat_index: number;
    optimized_heat_index: number;
    heat_reduction_pct: number;
    recommended_planting_sites: { lat: number; lon: number; morton_code?: number }[];
    voronoi_cells_count: number;
    hexagonal_symmetry_score: number;
    estimated_cost_usd: number;
    lives_impacted: number;
    timestamp: number;
}

// ─── Constants ────────────────────────────────────────────────────────────────

const REGIONS: ClimateRegion[] = [
    'gulf_stream', 'el_nino', 'arctic', 'tropical_pacific',
    'mediterranean', 'monsoon_asia', 'sahara', 'amazon',
    'siberian', 'antarctic',
];

const DISASTER_TYPES: DisasterType[] = [
    'hurricane', 'flood', 'drought', 'wildfire',
    'heat_wave', 'tsunami_risk', 'blizzard', 'tornado',
];

// ─── Shared inline styles ─────────────────────────────────────────────────────

const inputStyle: React.CSSProperties = {
    width: '100%',
    background: 'var(--bg-elevated)',
    border: '1px solid var(--border)',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    padding: '0.45rem 0.6rem',
    outline: 'none',
    boxSizing: 'border-box',
};

const panelStyle: React.CSSProperties = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    padding: '1.25rem',
    display: 'flex',
    flexDirection: 'column',
    gap: '1rem',
};

const btnPrimary: React.CSSProperties = {
    width: 'auto',
    padding: '0.65rem 1.25rem',
    background: 'transparent',
    border: '1px solid var(--mint)',
    color: 'var(--mint)',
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

// ─── Risk level colour helpers ────────────────────────────────────────────────

const RISK_COLOR: Record<RiskLevel, string> = {
    minimal: '#22c55e',
    low:     '#eab308',
    medium:  '#f97316',
    high:    'var(--red)',
    critical:'#a855f7',
};

function regionLabel(r: ClimateRegion) {
    return r.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

function disasterLabel(d: DisasterType) {
    return d.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

// ─── StatCard ─────────────────────────────────────────────────────────────────

function StatCard({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
    return (
        <div
            style={{
                background: highlight ? 'rgba(0,255,133,0.06)' : 'var(--bg-void)',
                border: `1px solid ${highlight ? 'var(--mint)' : 'var(--border)'}`,
                padding: '0.75rem',
            }}
        >
            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.25rem' }}>{label}</p>
            <p style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '1rem',
                fontWeight: 700,
                color: highlight ? 'var(--mint)' : 'var(--text-primary)',
                lineHeight: 1.2,
            }}>{value}</p>
        </div>
    );
}

// ─── EU Compliance badge ──────────────────────────────────────────────────────

function ClimateComplianceBadge() {
    return (
        <div
            style={{
                background: 'var(--bg-panel)',
                border: '1px solid var(--border)',
                borderLeft: '3px solid var(--mint)',
                padding: '1rem 1.25rem',
            }}
        >
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
                <div style={{ padding: '0.5rem', background: 'rgba(0,255,133,0.08)', border: '1px solid var(--mint)', flexShrink: 0 }}>
                    <Zap size={18} style={{ color: 'var(--mint)' }} />
                </div>
                <div style={{ flex: 1 }}>
                    <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem', marginTop: 0 }}>EU AI Act Article 9 Compliant</h4>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>
                        Climate early warning systems classified as high-risk AI. Our implementation ensures:
                    </p>
                    <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                        {[
                            'O(1) Bounding Oracle — constant-time risk probability',
                            'Mathematical certainty ≥ 97% confidence threshold',
                            'Morton code Z-Curve O(log N) spatial pruning',
                            'Deterministic results — zero variance between runs',
                        ].map(item => (
                            <li key={item} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>
                                <span style={{ width: '6px', height: '6px', background: 'var(--mint)', flexShrink: 0, display: 'inline-block' }} />
                                {item}
                            </li>
                        ))}
                    </ul>
                </div>
            </div>
        </div>
    );
}

// ─── Disaster icon ────────────────────────────────────────────────────────────

function DisasterIcon({ type }: { type: DisasterType }) {
    if (type === 'hurricane' || type === 'tornado' || type === 'blizzard') return <Wind size={14} />;
    if (type === 'flood' || type === 'tsunami_risk') return <Droplets size={14} />;
    if (type === 'wildfire') return <Flame size={14} />;
    if (type === 'heat_wave' || type === 'drought') return <Thermometer size={14} />;
    return <AlertCircle size={14} />;
}

// ─── Predict results ──────────────────────────────────────────────────────────

function PredictionResultsDisplay({ result }: { result: ClimatePredictionResponse }) {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <StatCard label="Region" value={regionLabel(result.region)} highlight />
                <StatCard label="Horizon" value={`${result.horizon_hours}h`} />
                <StatCard label="Bounding Oracle" value={`${result.bounding_oracle_latency_ms.toFixed(1)}ms`} />
                <StatCard label="Sensors Processed" value={result.total_sensors_processed.toLocaleString()} />
            </div>

            {result.certification_valid && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.5rem 0.75rem', background: 'rgba(0,255,133,0.06)', border: '1px solid var(--mint)', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--mint)' }}>
                    <CheckCircle2 size={13} />
                    EU AI Act Article 9 — Certified
                </div>
            )}

            <div>
                <h4 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.75rem', marginTop: 0 }}>
                    Risk Assessments ({result.risk_assessments.length})
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {result.risk_assessments.map((a, i) => (
                        <div key={i} style={{ padding: '0.75rem', border: '1px solid var(--border)', background: 'var(--bg-void)' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-primary)' }}>
                                    <DisasterIcon type={a.disaster_type} />
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, textTransform: 'capitalize' }}>
                                        {disasterLabel(a.disaster_type)}
                                    </span>
                                </div>
                                <span style={{
                                    fontFamily: 'var(--font-mono)',
                                    fontSize: '0.55rem',
                                    fontWeight: 700,
                                    textTransform: 'capitalize',
                                    padding: '0.15rem 0.5rem',
                                    border: `1px solid ${RISK_COLOR[a.risk_level]}`,
                                    color: RISK_COLOR[a.risk_level],
                                }}>
                                    {a.risk_level}
                                </span>
                            </div>
                            <div style={{ marginBottom: '0.5rem' }}>
                                <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.35rem' }}>
                                    <span>Probability</span>
                                    <span>{(a.probability * 100).toFixed(1)}%</span>
                                </div>
                                <div style={{ height: '4px', background: 'var(--border)' }}>
                                    <div
                                        style={{ height: '4px', background: RISK_COLOR[a.risk_level], width: `${a.probability * 100}%`, transition: 'width 0.3s' }}
                                    />
                                </div>
                            </div>
                            <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>
                                <span>Confidence: {(a.confidence * 100).toFixed(1)}%</span>
                                <span>Warning: {a.early_warning_hours}h</span>
                            </div>
                            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', fontStyle: 'italic', margin: 0 }}>{a.recommended_action}</p>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}

// ─── Ocean results ────────────────────────────────────────────────────────────

function OceanResultsDisplay({ result }: { result: OceanTurbulenceMetric }) {
    const phiPct = result.phi_resonance * 100;
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <StatCard label="Region" value={regionLabel(result.region)} highlight />
                <StatCard label="Turbulence Index" value={result.turbulence_intensity.toFixed(4)} />
                <StatCard label="φ-Resonance" value={`${phiPct.toFixed(2)}%`} />
                <StatCard label="Spiral Deviation" value={result.spiral_deviation.toFixed(4)} />
            </div>

            <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.5rem',
                padding: '0.5rem 0.75rem',
                background: result.anomaly_detected ? 'rgba(239,68,68,0.08)' : 'rgba(0,255,133,0.06)',
                border: `1px solid ${result.anomaly_detected ? 'var(--red)' : 'var(--mint)'}`,
                fontFamily: 'var(--font-mono)',
                fontSize: '0.62rem',
                fontWeight: 700,
                color: result.anomaly_detected ? 'var(--red)' : 'var(--mint)',
            }}>
                {result.anomaly_detected
                    ? <><AlertCircle size={13} />Turbulence Anomaly Detected</>
                    : <><CheckCircle2 size={13} />Flow Normal — No Anomaly</>
                }
            </div>

            {result.vortex_center && (
                <div style={{ padding: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Vortex Center</p>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', margin: 0 }}>
                        {result.vortex_center.lat.toFixed(4)}°, {result.vortex_center.lon.toFixed(4)}°
                        {result.vortex_radius_km && ` · r = ${result.vortex_radius_km.toFixed(1)} km`}
                        {result.rotation_speed_ms && ` · ${result.rotation_speed_ms.toFixed(2)} m/s`}
                    </p>
                </div>
            )}

            <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', margin: 0 }}>
                φ-metric: deviation from golden spiral (φ = 1.6180...). Turbulence = topological break.
            </p>
        </div>
    );
}

// ─── Urban Heat results ───────────────────────────────────────────────────────

function UrbanHeatResultsDisplay({ result }: { result: UrbanHeatIslandResult }) {
    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                <StatCard label="City" value={result.city_name} highlight />
                <StatCard label="Heat Reduction" value={`${result.heat_reduction_pct.toFixed(1)}%`} />
                <StatCard label="Current Index" value={result.current_heat_index.toFixed(4)} />
                <StatCard label="Optimized Index" value={result.optimized_heat_index.toFixed(4)} />
            </div>

            <div style={{ padding: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {[
                    { label: 'Voronoi Cells', value: String(result.voronoi_cells_count) },
                    { label: 'Hexagonal Symmetry', value: `${(result.hexagonal_symmetry_score * 100).toFixed(1)}%` },
                    { label: 'Planting Sites', value: String(result.recommended_planting_sites.length) },
                    { label: 'Est. Cost', value: `$${result.estimated_cost_usd.toLocaleString()}` },
                    { label: 'Lives Impacted', value: result.lives_impacted.toLocaleString(), accent: true },
                ].map(row => (
                    <div key={row.label} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                        <span style={{ color: 'var(--text-dim)' }}>{row.label}</span>
                        <span style={{ fontWeight: 700, color: row.accent ? 'var(--mint)' : 'var(--text-primary)' }}>{row.value}</span>
                    </div>
                ))}
            </div>

            {result.recommended_planting_sites.length > 0 && (
                <div>
                    <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.5rem' }}>
                        Top Planting Sites (Voronoi optimal)
                    </p>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', maxHeight: '9rem', overflowY: 'auto' }}>
                        {result.recommended_planting_sites.slice(0, 8).map((site, i) => (
                            <div key={i} style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', padding: '0.35rem 0.5rem', background: 'rgba(0,255,133,0.06)', border: '1px solid rgba(0,255,133,0.15)', color: 'var(--mint)' }}>
                                <span>#{i + 1}</span>
                                <span>{site.lat.toFixed(4)}°, {site.lon.toFixed(4)}°</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}

// ─── Predict Tab ──────────────────────────────────────────────────────────────

function PredictTabContent({ historyModule }: { historyModule: string }) {
    const historyManager = useHistory(historyModule);
    const [region, setRegion] = useState<ClimateRegion>('gulf_stream');
    const [horizonHours, setHorizonHours] = useState(72);
    const [selectedDisasters, setSelectedDisasters] = useState<DisasterType[]>(['hurricane', 'flood', 'wildfire']);
    const [resolutionKm, setResolutionKm] = useState(5.0);
    const [confidenceThreshold, setConfidenceThreshold] = useState(0.97);
    const predictPipeline = usePipeline<ClimatePredictionResponse>();

    const isRunning = isPipelineRunning(predictPipeline.state.phase);

    useEffect(() => {
        if (predictPipeline.state.phase === 'done' && predictPipeline.state.result) {
            const r = predictPipeline.state.result.compute;
            void historyManager.save({
                operation: 'predict',
                label: `${regionLabel(region)} · ${horizonHours}h · ${r.risk_assessments.length} risks`,
                result: { region, horizon_hours: horizonHours, risk_count: r.risk_assessments.length },
                certainty: predictPipeline.state.result.verify?.certainty,
                compute_ms: r.bounding_oracle_latency_ms,
                verified: predictPipeline.state.result.verify?.verified ?? false,
                cert_id: predictPipeline.state.result.verify?.certificate_id,
            });
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [predictPipeline.state.phase]);

    const toggleDisaster = (d: DisasterType) =>
        setSelectedDisasters(prev =>
            prev.includes(d) ? prev.filter(x => x !== d) : [...prev, d]
        );

    const handlePredict = async () => {
        await predictPipeline.run(
            async () => {
                const { data } = await apiClient.post('/climate/predict', {
                    region,
                    horizon_hours: horizonHours,
                    disaster_types: selectedDisasters,
                    resolution_km: resolutionKm,
                    confidence_threshold: confidenceThreshold,
                });
                return data as ClimatePredictionResponse;
            },
            { taskType: 'climate_prediction', module: 'climate', operation: 'predict', params: { region } },
        );
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            <ClimateComplianceBadge />
            <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
                {/* Form */}
                <div style={panelStyle}>
                    <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Climate Prediction Configuration</h3>

                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Geographic Region</label>
                        <select value={region} onChange={e => setRegion(e.target.value as ClimateRegion)} style={inputStyle}>
                            {REGIONS.map(r => <option key={r} value={r}>{regionLabel(r)}</option>)}
                        </select>
                    </div>

                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Prediction Horizon: {horizonHours} hours</label>
                        <input
                            type="range" min="1" max="168" value={horizonHours}
                            onChange={e => setHorizonHours(Number(e.target.value))}
                            style={{ width: '100%', accentColor: 'var(--mint)' }}
                        />
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                            <span>1h</span><span>168h (7 days)</span>
                        </div>
                    </div>

                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Disaster Types</label>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0.5rem' }}>
                            {DISASTER_TYPES.map(d => (
                                <button
                                    key={d} type="button" onClick={() => toggleDisaster(d)}
                                    style={{
                                        padding: '0.4rem 0.5rem',
                                        border: `1px solid ${selectedDisasters.includes(d) ? 'var(--mint)' : 'var(--border)'}`,
                                        background: selectedDisasters.includes(d) ? 'rgba(0,255,133,0.08)' : 'var(--bg-elevated)',
                                        color: selectedDisasters.includes(d) ? 'var(--mint)' : 'var(--text-dim)',
                                        fontFamily: 'var(--font-mono)',
                                        fontSize: '0.6rem',
                                        cursor: 'pointer',
                                        fontWeight: selectedDisasters.includes(d) ? 700 : 400,
                                    }}
                                >
                                    {disasterLabel(d)}
                                </button>
                            ))}
                        </div>
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                        <div>
                            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Resolution (km)</label>
                            <input
                                type="number" value={resolutionKm} min="1" max="100" step="0.5"
                                onChange={e => setResolutionKm(Number(e.target.value))}
                                style={inputStyle}
                            />
                        </div>
                        <div>
                            <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Confidence Threshold</label>
                            <input
                                type="number" value={confidenceThreshold} min="0.50" max="0.999" step="0.01"
                                onChange={e => setConfidenceThreshold(Number(e.target.value))}
                                style={inputStyle}
                            />
                        </div>
                    </div>

                    <button onClick={handlePredict} disabled={isRunning || selectedDisasters.length === 0} style={{ ...btnPrimary, opacity: (isRunning || selectedDisasters.length === 0) ? 0.5 : 1, cursor: (isRunning || selectedDisasters.length === 0) ? 'not-allowed' : 'pointer' }}>
                        {isRunning ? <><Loader2 size={14} />Running...</> : <><Cloud size={14} />Run Prediction</>}
                    </button>
                    {predictPipeline.state.error && (
                        <p style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)', margin: 0 }}>
                            <AlertCircle size={14} />{predictPipeline.state.error}
                        </p>
                    )}
                </div>

                {/* Pipeline + Results */}
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                    <PipelineProgress steps={predictPipeline.state.steps} />
                    {predictPipeline.state.result?.compute && (
                        <PredictionResultsDisplay result={predictPipeline.state.result.compute} />
                    )}
                    {predictPipeline.state.result?.verify && (
                        <VerificationBadge verify={predictPipeline.state.result.verify} />
                    )}
                </div>
            </div>
        </div>
    );
}

// ─── Ocean Turbulence Tab ─────────────────────────────────────────────────────

function OceanTabContent({ historyModule }: { historyModule: string }) {
    const historyManager = useHistory(historyModule);
    const [region, setRegion] = useState<ClimateRegion>('gulf_stream');
    const [sensorCount, setSensorCount] = useState(100000);
    const [analysisDepthKm, setAnalysisDepthKm] = useState(100.0);
    const oceanPipeline = usePipeline<OceanTurbulenceMetric>();

    const isRunning = isPipelineRunning(oceanPipeline.state.phase);

    useEffect(() => {
        if (oceanPipeline.state.phase === 'done' && oceanPipeline.state.result) {
            const r = oceanPipeline.state.result.compute;
            void historyManager.save({
                operation: 'ocean_turbulence',
                label: `${regionLabel(r.region)} · φ=${r.phi_resonance.toFixed(3)}`,
                result: { region, turbulence_intensity: r.turbulence_intensity, anomaly: r.anomaly_detected },
                certainty: oceanPipeline.state.result.verify?.certainty,
                verified: oceanPipeline.state.result.verify?.verified ?? false,
            });
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [oceanPipeline.state.phase]);

    const handleOcean = async () => {
        await oceanPipeline.run(
            async () => {
                const { data } = await apiClient.post('/climate/ocean_turbulence', {
                    region,
                    sensor_count: sensorCount,
                    analysis_depth_km: analysisDepthKm,
                });
                return data as OceanTurbulenceMetric;
            },
            { taskType: 'ocean_turbulence', module: 'climate', operation: 'ocean_turbulence', params: { region } },
        );
    };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
            <div style={panelStyle}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Ocean Turbulence Analysis</h3>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', margin: 0 }}>Golden Ratio φ metric for logarithmic spiral deviation in ocean currents.</p>

                <div>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Ocean Region</label>
                    <select value={region} onChange={e => setRegion(e.target.value as ClimateRegion)} style={inputStyle}>
                        {REGIONS.map(r => <option key={r} value={r}>{regionLabel(r)}</option>)}
                    </select>
                </div>

                <div>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Sensor Count: {sensorCount.toLocaleString()}</label>
                    <input
                        type="range" min="100" max="10000000" step="1000" value={sensorCount}
                        onChange={e => setSensorCount(Number(e.target.value))}
                        style={{ width: '100%', accentColor: 'var(--mint)' }}
                    />
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                        <span>100</span><span>10M</span>
                    </div>
                </div>

                <div>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Analysis Depth (km)</label>
                    <input
                        type="number" value={analysisDepthKm} min="1" max="1000" step="10"
                        onChange={e => setAnalysisDepthKm(Number(e.target.value))}
                        style={inputStyle}
                    />
                </div>

                <button onClick={handleOcean} disabled={isRunning} style={{ ...btnPrimary, opacity: isRunning ? 0.5 : 1, cursor: isRunning ? 'not-allowed' : 'pointer' }}>
                    {isRunning ? <><Loader2 size={14} />Analyzing...</> : <><Waves size={14} />Analyze Turbulence</>}
                </button>
                {oceanPipeline.state.error && (
                    <p style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)', margin: 0 }}>
                        <AlertCircle size={14} />{oceanPipeline.state.error}
                    </p>
                )}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <PipelineProgress steps={oceanPipeline.state.steps} />
                {oceanPipeline.state.result?.compute && (
                    <OceanResultsDisplay result={oceanPipeline.state.result.compute} />
                )}
                {oceanPipeline.state.result?.verify && (
                    <VerificationBadge verify={oceanPipeline.state.result.verify} />
                )}
            </div>
        </div>
    );
}

// ─── Urban Heat Island Tab ────────────────────────────────────────────────────

function UrbanHeatTabContent({ historyModule }: { historyModule: string }) {
    const historyManager = useHistory(historyModule);
    const [cityName, setCityName] = useState('Kyiv');
    const [existingGreenZones, setExistingGreenZones] = useState(45);
    const [cityAreaKm2, setCityAreaKm2] = useState(839.0);
    const [population, setPopulation] = useState(2952301);
    const [budgetUsd, setBudgetUsd] = useState(5000000);
    const urbanPipeline = usePipeline<UrbanHeatIslandResult>();

    const isRunning = isPipelineRunning(urbanPipeline.state.phase);

    useEffect(() => {
        if (urbanPipeline.state.phase === 'done' && urbanPipeline.state.result) {
            const r = urbanPipeline.state.result.compute;
            void historyManager.save({
                operation: 'urban_heat',
                label: `${r.city_name} · −${r.heat_reduction_pct.toFixed(1)}% heat`,
                result: {
                    city: r.city_name, heat_reduction_pct: r.heat_reduction_pct,
                    lives_impacted: r.lives_impacted, cost_usd: r.estimated_cost_usd,
                },
                certainty: urbanPipeline.state.result.verify?.certainty,
                verified: urbanPipeline.state.result.verify?.verified ?? false,
            });
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [urbanPipeline.state.phase]);

    const handleUrban = async () => {
        await urbanPipeline.run(
            async () => {
                const { data } = await apiClient.post('/climate/urban_heat', {
                    city_name: cityName,
                    existing_green_zones: existingGreenZones,
                    city_area_km2: cityAreaKm2,
                    population,
                    budget_usd: budgetUsd,
                });
                return data as UrbanHeatIslandResult;
            },
            { taskType: 'urban_heat', module: 'climate', operation: 'urban_heat', params: { city: cityName } },
        );
    };

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
            <div style={panelStyle}>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>Urban Heat Island Mitigation</h3>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', margin: 0 }}>Voronoi tessellation for optimal green zone placement (Fejes Tóth theorem).</p>

                <div>
                    <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>City Name</label>
                    <input
                        type="text" value={cityName}
                        onChange={e => setCityName(e.target.value)}
                        placeholder="e.g. Kyiv, Berlin, Paris"
                        style={inputStyle}
                    />
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>City Area (km²)</label>
                        <input
                            type="number" value={cityAreaKm2} min="1" step="1"
                            onChange={e => setCityAreaKm2(Number(e.target.value))}
                            style={inputStyle}
                        />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Population</label>
                        <input
                            type="number" value={population} min="1000" step="1000"
                            onChange={e => setPopulation(Number(e.target.value))}
                            style={inputStyle}
                        />
                    </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Existing Green Zones</label>
                        <input
                            type="number" value={existingGreenZones} min="0" step="1"
                            onChange={e => setExistingGreenZones(Number(e.target.value))}
                            style={inputStyle}
                        />
                    </div>
                    <div>
                        <label style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', letterSpacing: '0.1em', color: 'var(--text-dim)', display: 'block', marginBottom: '0.35rem' }}>Budget (USD)</label>
                        <input
                            type="number" value={budgetUsd} min="1000" step="100000"
                            onChange={e => setBudgetUsd(Number(e.target.value))}
                            style={inputStyle}
                        />
                    </div>
                </div>

                <button onClick={handleUrban} disabled={isRunning || !cityName.trim()} style={{ ...btnPrimary, opacity: (isRunning || !cityName.trim()) ? 0.5 : 1, cursor: (isRunning || !cityName.trim()) ? 'not-allowed' : 'pointer' }}>
                    {isRunning ? <><Loader2 size={14} />Optimizing...</> : <><Thermometer size={14} />Optimize Heat Island</>}
                </button>
                {urbanPipeline.state.error && (
                    <p style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)', margin: 0 }}>
                        <AlertCircle size={14} />{urbanPipeline.state.error}
                    </p>
                )}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                <PipelineProgress steps={urbanPipeline.state.steps} />
                {urbanPipeline.state.result?.compute && (
                    <UrbanHeatResultsDisplay result={urbanPipeline.state.result.compute} />
                )}
                {urbanPipeline.state.result?.verify && (
                    <VerificationBadge verify={urbanPipeline.state.result.verify} />
                )}
            </div>
        </div>
    );
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function ClimatePage() {
    const tabs = [
        {
            id: 'predict',
            label: 'Climate Prediction',
            icon: <Cloud size={14} />,
            content: <PredictTabContent historyModule="climate" />,
        },
        {
            id: 'ocean',
            label: 'Ocean Turbulence',
            icon: <Waves size={14} />,
            content: <OceanTabContent historyModule="climate" />,
        },
        {
            id: 'urban',
            label: 'Urban Heat Island',
            icon: <Thermometer size={14} />,
            content: <UrbanHeatTabContent historyModule="climate" />,
        },
    ];

    return (
        <ModuleLayout
            title="Climate Prediction & Optimization"
            subtitle="Bounding Oracle O(1) · Golden Ratio φ turbulence · Voronoi heat mitigation"
            accentColor="cyan"
            icon={<Cloud size={24} />}
            badge="EU AI Act 2026"
            stats={[
                { label: 'Regions',      value: '10' },
                { label: 'Disaster Types', value: '8' },
                { label: 'Oracle',       value: 'O(1)' },
                { label: 'Spatial',      value: 'O(log N)' },
            ]}
            tabs={tabs}
            historyModule="climate"
        />
    );
}
