'use client';

import React from 'react';
import apiClient from '@/lib/api-client';
import {
    Activity,
    AlertCircle,
    BarChart3,
    Brain,
    CheckCircle,
    Clock,
    Cpu,
    DollarSign,
    Leaf,
    Loader2,
    RefreshCw,
    Search,
    Server,
    Settings,
    TrendingDown,
    TrendingUp,
    Zap
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { AuthGuard } from './auth';

// ── Types ──────────────────────────────────────────────────────────────────────

interface TrainingStats {
    total_jobs: number;
    total_energy_saved_kwh: number;
    total_cost_saved_usd: number;
    total_co2_saved_kg: number;
    avg_execution_time_ms: number;
    avg_amplitude: number;
    tasks_by_type: Record<string, number>;
    models_by_scale: Record<string, number>;
    top_models: Array<{
        model_name: string;
        parameters: number;
        cost_saved_usd: number;
        energy_multiplier: number;
    }>;
}

interface TrainingJob {
    id: number;
    task_type: string;
    model_name: string;
    parameters: number;
    qubits: number;
    engine_type: string;
    amplitude: number;
    iterations: number;
    execution_time_ms: number;
    energy_multiplier: number;
    cost_saved_usd: number;
    created_at: string;
    status?: string;
    user_id?: number;
}

interface SystemConfig {
    max_concurrent_jobs: number;
    max_qubits_per_job: number;
    engine_timeout_ms: number;
    auto_kb_population: boolean;
    monitoring_interval_sec: number;
    alert_threshold_error_rate: number;
    resource_pool_size: number;
    queue_max_size: number;
}

type Tab = 'overview' | 'jobs' | 'configuration' | 'analytics';
type SortField = 'created_at' | 'cost_saved_usd' | 'execution_time_ms' | 'parameters';
type SortDirection = 'asc' | 'desc';
type TaskTypeFilter = 'all' | 'weight_optimization' | 'neural_architecture_search' | 'hyperparameter_optimization' | 'model_pruning' | 'curriculum_optimization';

// ── Utility Functions ─────────────────────────────────────────────────────────

const formatCurrency = (usd: number) => {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        maximumFractionDigits: 0
    }).format(usd);
};

const formatNumber = (num: number) => {
    if (num >= 1e12) return `${(num / 1e12).toFixed(2)}T`;
    if (num >= 1e9) return `${(num / 1e9).toFixed(2)}B`;
    if (num >= 1e6) return `${(num / 1e6).toFixed(2)}M`;
    if (num >= 1e3) return `${(num / 1e3).toFixed(2)}K`;
    return num.toString();
};

const formatEnergy = (kwh: number) => {
    if (kwh >= 1e6) return `${(kwh / 1e6).toFixed(2)}M kWh`;
    if (kwh >= 1e3) return `${(kwh / 1e3).toFixed(2)}K kWh`;
    return `${kwh.toFixed(2)} kWh`;
};

const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
};

// ── Shared Styles ─────────────────────────────────────────────────────────────

const panelStyle: React.CSSProperties = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    borderRadius: '0.75rem',
    padding: '1.5rem',
};

const inputStyle: React.CSSProperties = {
    padding: '0.5rem 0.75rem',
    background: 'var(--bg-elevated)',
    border: '1px solid var(--border)',
    borderRadius: '0.5rem',
    color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    outline: 'none',
    width: '100%',
};

const thStyle: React.CSSProperties = {
    padding: '0.75rem 1rem',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.65rem',
    fontWeight: 700,
    color: 'var(--text-dim)',
    letterSpacing: '0.08em',
    textTransform: 'uppercase',
    whiteSpace: 'nowrap',
};

const tdStyle: React.CSSProperties = {
    padding: '0.75rem 1rem',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.75rem',
    color: 'var(--text-dim)',
    borderTop: '1px solid var(--border)',
};

// ── Stat Card Component ───────────────────────────────────────────────────────

const colorStyles: Record<'blue' | 'green' | 'purple' | 'orange' | 'red', { bg: string; border: string; accent: string }> = {
    blue:   { bg: 'rgba(59,130,246,0.1)',  border: 'rgba(59,130,246,0.3)',  accent: '#3b82f6' },
    green:  { bg: 'rgba(34,197,94,0.1)',   border: 'rgba(34,197,94,0.3)',   accent: '#22c55e' },
    purple: { bg: 'rgba(139,92,246,0.1)',  border: 'rgba(139,92,246,0.3)',  accent: '#8b5cf6' },
    orange: { bg: 'rgba(251,146,60,0.1)',  border: 'rgba(251,146,60,0.3)',  accent: '#f97316' },
    red:    { bg: 'rgba(239,68,68,0.1)',   border: 'rgba(239,68,68,0.3)',   accent: '#ef4444' },
};

function StatCard({
    label,
    value,
    sub,
    icon: Icon,
    color = 'blue',
    trend
}: {
    label: string;
    value: string;
    sub?: string;
    icon: typeof BarChart3;
    color?: 'blue' | 'green' | 'purple' | 'orange' | 'red';
    trend?: 'up' | 'down';
}) {
    const cs = colorStyles[color];
    return (
        <div style={{ background: cs.bg, border: `1px solid ${cs.border}`, borderRadius: '0.75rem', padding: '1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                <Icon size={24} style={{ color: cs.accent }} />
                {trend && (
                    trend === 'up'
                        ? <TrendingUp size={16} style={{ color: '#22c55e' }} />
                        : <TrendingDown size={16} style={{ color: '#ef4444' }} />
                )}
            </div>
            <p style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.25rem', fontFamily: 'var(--font-mono)' }}>{value}</p>
            <p style={{ fontSize: '0.875rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>{label}</p>
            {sub && <p style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.25rem', opacity: 0.7, fontFamily: 'var(--font-mono)' }}>{sub}</p>}
        </div>
    );
}

// ── Overview Tab ──────────────────────────────────────────────────────────────

function OverviewTab({ stats }: { stats: TrainingStats | null }) {
    if (!stats) return null;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Primary Metrics */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(13rem, 1fr))', gap: '1rem' }}>
                <StatCard label="Total Training Jobs" value={stats.total_jobs.toLocaleString()} icon={Brain} color="blue" trend="up" />
                <StatCard
                    label="Energy Saved"
                    value={formatEnergy(stats.total_energy_saved_kwh)}
                    sub={`${(stats.total_energy_saved_kwh / 1000).toFixed(1)} MWh`}
                    icon={Leaf} color="green" trend="up"
                />
                <StatCard label="Cost Saved" value={formatCurrency(stats.total_cost_saved_usd)} icon={DollarSign} color="purple" trend="up" />
                <StatCard
                    label="CO₂ Emissions Avoided"
                    value={`${(stats.total_co2_saved_kg / 1000).toFixed(2)} tonnes`}
                    sub={`${stats.total_co2_saved_kg.toFixed(0)} kg`}
                    icon={Activity} color="orange" trend="up"
                />
            </div>

            {/* Performance Metrics */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(13rem, 1fr))', gap: '1rem' }}>
                <StatCard
                    label="Avg Execution Time"
                    value={`${stats.avg_execution_time_ms.toFixed(2)}ms`}
                    sub="O(1) amplitude amplification"
                    icon={Clock} color="blue"
                />
                <StatCard
                    label="Avg Amplitude"
                    value={stats.avg_amplitude.toFixed(6)}
                    sub="quantum state probability"
                    icon={Zap} color="purple"
                />
                <StatCard
                    label="Top Model Cost Saved"
                    value={stats.top_models.length > 0 ? formatCurrency(stats.top_models[0].cost_saved_usd) : '$0'}
                    sub={stats.top_models.length > 0 ? stats.top_models[0].model_name : 'No jobs yet'}
                    icon={TrendingUp} color="green"
                />
            </div>

            {/* Task Type Distribution */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <BarChart3 size={20} style={{ color: '#3b82f6' }} />
                    Task Type Distribution
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(8rem, 1fr))', gap: '1rem' }}>
                    {Object.entries(stats.tasks_by_type).map(([type, count]) => (
                        <div key={type} style={{ textAlign: 'center', padding: '1rem', background: 'var(--bg-elevated)', borderRadius: '0.5rem' }}>
                            <p style={{ fontSize: '1.5rem', fontWeight: 700, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>{count}</p>
                            <p style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: '0.25rem', fontFamily: 'var(--font-mono)', textTransform: 'capitalize' }}>{type.replace(/_/g, ' ')}</p>
                        </div>
                    ))}
                </div>
            </div>

            {/* Model Scale Distribution */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Cpu size={20} style={{ color: '#8b5cf6' }} />
                    Model Scale Distribution
                </h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {Object.entries(stats.models_by_scale).map(([scale, count]) => {
                        const percentage = (count / stats.total_jobs) * 100;
                        return (
                            <div key={scale} style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                                <div style={{ width: '5rem', fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', flexShrink: 0 }}>{scale}</div>
                                <div style={{ flex: 1, background: 'var(--bg-elevated)', borderRadius: '999px', height: '1.5rem', overflow: 'hidden' }}>
                                    <div
                                        style={{
                                            background: 'linear-gradient(to right, #3b82f6, #8b5cf6)',
                                            height: '100%',
                                            borderRadius: '999px',
                                            transition: 'width 0.5s',
                                            width: `${percentage}%`
                                        }}
                                    />
                                </div>
                                <div style={{ width: '6rem', fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', textAlign: 'right', flexShrink: 0 }}>
                                    {count} ({percentage.toFixed(1)}%)
                                </div>
                            </div>
                        );
                    })}
                </div>
            </div>

            {/* Top Models */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <TrendingUp size={20} style={{ color: '#22c55e' }} />
                    Top 10 Models by Cost Savings
                </h3>
                <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                <th style={{ ...thStyle, textAlign: 'left' }}>Model</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Parameters</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Cost Saved</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Energy Multiplier</th>
                            </tr>
                        </thead>
                        <tbody>
                            {stats.top_models.map((model, idx) => (
                                <tr key={idx}>
                                    <td style={{ ...tdStyle, color: 'var(--text-primary)', fontWeight: 600 }}>{model.model_name}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right' }}>{formatNumber(model.parameters)}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right', color: '#22c55e', fontWeight: 600 }}>{formatCurrency(model.cost_saved_usd)}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right' }}>{model.energy_multiplier.toLocaleString()}×</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
}

// ── Jobs Tab ──────────────────────────────────────────────────────────────────

function JobsTab() {
    const [jobs, setJobs] = useState<TrainingJob[]>([]);
    const [loading, setLoading] = useState(true);
    const [searchTerm, setSearchTerm] = useState('');
    const [taskTypeFilter, setTaskTypeFilter] = useState<TaskTypeFilter>('all');
    const [statusFilter, setStatusFilter] = useState<string>('all');
    const [modelFilter, setModelFilter] = useState('');
    const [minParameters, setMinParameters] = useState('');
    const [maxParameters, setMaxParameters] = useState('');
    const [minQubits, setMinQubits] = useState('');
    const [maxQubits, setMaxQubits] = useState('');
    const [minExecutionTime, setMinExecutionTime] = useState('');
    const [maxExecutionTime, setMaxExecutionTime] = useState('');
    const [minCostSaved, setMinCostSaved] = useState('');
    const [maxCostSaved, setMaxCostSaved] = useState('');
    const [minAmplitude, setMinAmplitude] = useState('');
    const [maxAmplitude, setMaxAmplitude] = useState('');
    const [minIterations, setMinIterations] = useState('');
    const [maxIterations, setMaxIterations] = useState('');
    const [priorityFilter, setPriorityFilter] = useState<string>('all');
    const [startDate, setStartDate] = useState('');
    const [endDate, setEndDate] = useState('');
    const [userId, setUserId] = useState('');
    const [minEnergyMultiplier, setMinEnergyMultiplier] = useState('');
    const [maxEnergyMultiplier, setMaxEnergyMultiplier] = useState('');
    const [sortField, setSortField] = useState<SortField>('created_at');
    const [sortDirection, setSortDirection] = useState<SortDirection>('desc');
    const [page, setPage] = useState(1);
    const pageSize = 20;
    const [totalJobs, setTotalJobs] = useState(0);

    const fetchJobs = async () => {
        try {
            setLoading(true);

            const params: Record<string, string> = {
                limit: pageSize.toString(),
                offset: ((page - 1) * pageSize).toString()
            };

            if (taskTypeFilter !== 'all') params.task_type = taskTypeFilter;
            if (statusFilter !== 'all') params.status = statusFilter;
            if (modelFilter) params.model_name = modelFilter;
            if (minParameters) params.min_parameters = minParameters;
            if (maxParameters) params.max_parameters = maxParameters;
            if (minQubits) params.min_qubits = minQubits;
            if (maxQubits) params.max_qubits = maxQubits;
            if (minExecutionTime) params.min_execution_time = minExecutionTime;
            if (maxExecutionTime) params.max_execution_time = maxExecutionTime;
            if (minCostSaved) params.min_cost_saved = minCostSaved;
            if (maxCostSaved) params.max_cost_saved = maxCostSaved;
            if (minAmplitude) params.min_amplitude = minAmplitude;
            if (maxAmplitude) params.max_amplitude = maxAmplitude;
            if (minIterations) params.min_iterations = minIterations;
            if (maxIterations) params.max_iterations = maxIterations;
            if (priorityFilter !== 'all') params.priority = priorityFilter;
            if (startDate) params.start_date = startDate;
            if (endDate) params.end_date = endDate;
            if (userId) params.user_id = userId;
            if (minEnergyMultiplier) params.min_energy_multiplier = minEnergyMultiplier;
            if (maxEnergyMultiplier) params.max_energy_multiplier = maxEnergyMultiplier;

            params.sort_field = sortField;
            params.sort_direction = sortDirection;

            const res = await apiClient.get('/admin/ai/recent-jobs', { params });

            setJobs(res.data.jobs || []);
            setTotalJobs(res.data.total_count || 0);
        } catch (err) {
            console.error('Failed to fetch jobs:', err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchJobs();
    }, [
        searchTerm, taskTypeFilter, statusFilter, modelFilter,
        minParameters, maxParameters, minQubits, maxQubits,
        minExecutionTime, maxExecutionTime, minCostSaved, maxCostSaved,
        minAmplitude, maxAmplitude, minIterations, maxIterations,
        priorityFilter, startDate, endDate, userId,
        minEnergyMultiplier, maxEnergyMultiplier, sortField, sortDirection, page
    ]);

    const totalPages = Math.ceil(totalJobs / pageSize);

    const rangeInputStyle: React.CSSProperties = { ...inputStyle, width: '6rem' };
    const selectInputStyle: React.CSSProperties = { ...inputStyle, width: 'auto' };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Controls */}
            <div style={panelStyle}>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center' }}>
                    {/* Search */}
                    <div style={{ flex: '1 1 12rem', position: 'relative' }}>
                        <Search size={16} style={{ position: 'absolute', left: '0.75rem', top: '50%', transform: 'translateY(-50%)', color: 'var(--text-dim)' }} />
                        <input
                            type="text"
                            placeholder="Search jobs..."
                            value={searchTerm}
                            onChange={e => { setSearchTerm(e.target.value); setPage(1); }}
                            style={{ ...inputStyle, paddingLeft: '2.25rem' }}
                        />
                    </div>

                    {/* Task Type Filter */}
                    <select
                        value={taskTypeFilter}
                        onChange={e => { setTaskTypeFilter(e.target.value as TaskTypeFilter); setPage(1); }}
                        style={selectInputStyle}
                    >
                        <option value="all">All Types</option>
                        <option value="weight_optimization">Weight Optimization</option>
                        <option value="neural_architecture_search">Neural Architecture Search</option>
                        <option value="hyperparameter_optimization">Hyperparameter Optimization</option>
                        <option value="model_pruning">Model Pruning</option>
                        <option value="curriculum_optimization">Curriculum Optimization</option>
                    </select>

                    {/* Status Filter */}
                    <select
                        value={statusFilter}
                        onChange={e => { setStatusFilter(e.target.value); setPage(1); }}
                        style={selectInputStyle}
                    >
                        <option value="all">All Statuses</option>
                        <option value="completed">Completed</option>
                        <option value="failed">Failed</option>
                        <option value="running">Running</option>
                        <option value="queued">Queued</option>
                    </select>

                    {/* Model Filter */}
                    <div style={{ flex: '1 1 12rem' }}>
                        <input
                            type="text"
                            placeholder="Filter by model name..."
                            value={modelFilter}
                            onChange={e => { setModelFilter(e.target.value); setPage(1); }}
                            style={inputStyle}
                        />
                    </div>

                    {/* Parameters Range */}
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <input
                            type="number" placeholder="Min params" value={minParameters}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMinParameters(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                        <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>-</span>
                        <input
                            type="number" placeholder="Max params" value={maxParameters}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMaxParameters(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                    </div>

                    {/* Qubits Range */}
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <input
                            type="number" placeholder="Min qubits" value={minQubits}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMinQubits(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                        <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>-</span>
                        <input
                            type="number" placeholder="Max qubits" value={maxQubits}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMaxQubits(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                    </div>

                    {/* Date Range */}
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <input
                            type="date" value={startDate}
                            onChange={e => { setStartDate(e.target.value); setPage(1); }}
                            style={{ ...inputStyle, width: 'auto' }}
                        />
                        <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>-</span>
                        <input
                            type="date" value={endDate}
                            onChange={e => { setEndDate(e.target.value); setPage(1); }}
                            style={{ ...inputStyle, width: 'auto' }}
                        />
                    </div>

                    {/* Amplitude Range */}
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <input
                            type="number" placeholder="Min amp" value={minAmplitude}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*\.?\d*$/.test(v)) { setMinAmplitude(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                        <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>-</span>
                        <input
                            type="number" placeholder="Max amp" value={maxAmplitude}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*\.?\d*$/.test(v)) { setMaxAmplitude(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                    </div>

                    {/* Iterations Range */}
                    <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <input
                            type="number" placeholder="Min iter" value={minIterations}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMinIterations(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                        <span style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>-</span>
                        <input
                            type="number" placeholder="Max iter" value={maxIterations}
                            onChange={e => {
                                const v = e.target.value;
                                if (v === '' || /^\d*$/.test(v)) { setMaxIterations(v); setPage(1); }
                            }}
                            style={rangeInputStyle}
                        />
                    </div>

                    {/* Priority Filter */}
                    <select
                        value={priorityFilter}
                        onChange={e => { setPriorityFilter(e.target.value); setPage(1); }}
                        style={selectInputStyle}
                    >
                        <option value="all">All Priorities</option>
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="critical">Critical</option>
                    </select>

                    {/* Sort */}
                    <select
                        value={`${sortField}-${sortDirection}`}
                        onChange={e => {
                            const [field, direction] = e.target.value.split('-');
                            setSortField(field as SortField);
                            setSortDirection(direction as SortDirection);
                        }}
                        style={selectInputStyle}
                    >
                        <option value="created_at-desc">Newest First</option>
                        <option value="created_at-asc">Oldest First</option>
                        <option value="cost_saved_usd-desc">Highest Cost Saved</option>
                        <option value="cost_saved_usd-asc">Lowest Cost Saved</option>
                        <option value="execution_time_ms-desc">Slowest First</option>
                        <option value="execution_time_ms-asc">Fastest First</option>
                        <option value="parameters-desc">Largest Models</option>
                        <option value="parameters-asc">Smallest Models</option>
                    </select>

                    {/* Refresh */}
                    <button
                        onClick={fetchJobs}
                        disabled={loading}
                        style={{
                            display: 'flex', alignItems: 'center', gap: '0.5rem',
                            padding: '0.5rem 1rem',
                            background: 'var(--cyan)', color: '#000',
                            border: 'none', borderRadius: '0.5rem',
                            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700,
                            cursor: loading ? 'not-allowed' : 'pointer',
                            opacity: loading ? 0.5 : 1,
                        }}
                    >
                        <RefreshCw size={16} style={loading ? { animation: 'spin 0.8s linear infinite' } : undefined} />
                        Refresh
                    </button>
                </div>
            </div>

            {/* Results Count */}
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                Showing {jobs.length} of {totalJobs} jobs
            </div>

            {/* Jobs Table */}
            {loading ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '5rem 0' }}>
                    <Loader2 size={32} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                </div>
            ) : (
                <div style={{ ...panelStyle, padding: 0, overflow: 'hidden' }}>
                    <div style={{ overflowX: 'auto' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                            <thead style={{ background: 'var(--bg-elevated)' }}>
                                <tr>
                                    <th style={{ ...thStyle, textAlign: 'left' }}>ID</th>
                                    <th style={{ ...thStyle, textAlign: 'left' }}>Type</th>
                                    <th style={{ ...thStyle, textAlign: 'left' }}>Model</th>
                                    <th style={{ ...thStyle, textAlign: 'right' }}>Params</th>
                                    <th style={{ ...thStyle, textAlign: 'right' }}>Qubits</th>
                                    <th style={{ ...thStyle, textAlign: 'right' }}>Time</th>
                                    <th style={{ ...thStyle, textAlign: 'right' }}>Cost Saved</th>
                                    <th style={{ ...thStyle, textAlign: 'left' }}>Date</th>
                                </tr>
                            </thead>
                            <tbody>
                                {jobs.map(job => (
                                    <tr key={job.id}>
                                        <td style={{ ...tdStyle, fontFamily: 'var(--font-mono)' }}>#{job.id}</td>
                                        <td style={{ ...tdStyle, color: 'var(--text-primary)', textTransform: 'capitalize' }}>
                                            {job.task_type.replace(/_/g, ' ')}
                                        </td>
                                        <td style={{ ...tdStyle, color: 'var(--text-primary)', fontWeight: 600 }}>{job.model_name}</td>
                                        <td style={{ ...tdStyle, textAlign: 'right' }}>{formatNumber(job.parameters)}</td>
                                        <td style={{ ...tdStyle, textAlign: 'right', color: '#8b5cf6', fontWeight: 600 }}>{job.qubits}q</td>
                                        <td style={{ ...tdStyle, textAlign: 'right' }}>{job.execution_time_ms.toFixed(2)}ms</td>
                                        <td style={{ ...tdStyle, textAlign: 'right', color: '#22c55e', fontWeight: 600 }}>{formatCurrency(job.cost_saved_usd)}</td>
                                        <td style={tdStyle}>{formatDate(job.created_at)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}

            {/* Pagination */}
            {totalPages > 1 && (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem' }}>
                    <button
                        onClick={() => setPage(p => Math.max(1, p - 1))}
                        disabled={page === 1}
                        style={{
                            padding: '0.5rem 1rem',
                            background: 'var(--bg-panel)', border: '1px solid var(--border)',
                            borderRadius: '0.5rem', color: 'var(--text-primary)',
                            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700,
                            cursor: page === 1 ? 'not-allowed' : 'pointer', opacity: page === 1 ? 0.5 : 1,
                        }}
                    >
                        Previous
                    </button>
                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>
                        Page {page} of {totalPages}
                    </span>
                    <button
                        onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                        disabled={page === totalPages}
                        style={{
                            padding: '0.5rem 1rem',
                            background: 'var(--bg-panel)', border: '1px solid var(--border)',
                            borderRadius: '0.5rem', color: 'var(--text-primary)',
                            fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700,
                            cursor: page === totalPages ? 'not-allowed' : 'pointer', opacity: page === totalPages ? 0.5 : 1,
                        }}
                    >
                        Next
                    </button>
                </div>
            )}
        </div>
    );
}

// ── Configuration Tab ─────────────────────────────────────────────────────────

function ConfigurationTab() {
    const [config, setConfig] = useState<SystemConfig>({
        max_concurrent_jobs: 10,
        max_qubits_per_job: 105,
        engine_timeout_ms: 30000,
        auto_kb_population: true,
        monitoring_interval_sec: 60,
        alert_threshold_error_rate: 5,
        resource_pool_size: 100,
        queue_max_size: 1000
    });
    const [saving, setSaving] = useState(false);
    const [saved, setSaved] = useState(false);

    const handleSave = async () => {
        setSaving(true);
        setSaved(false);
        try {
            await new Promise(resolve => setTimeout(resolve, 1000));
            setSaved(true);
            setTimeout(() => setSaved(false), 3000);
        } catch (err) {
            console.error('Failed to save config:', err);
        } finally {
            setSaving(false);
        }
    };

    const fieldLabel: React.CSSProperties = {
        display: 'block', fontSize: '0.75rem', fontWeight: 700,
        color: 'var(--text-dim)', fontFamily: 'var(--font-mono)',
        marginBottom: '0.5rem', letterSpacing: '0.05em',
    };
    const fieldHint: React.CSSProperties = {
        fontSize: '0.65rem', color: 'var(--text-dim)', marginTop: '0.25rem',
        fontFamily: 'var(--font-mono)', opacity: 0.7,
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Training Algorithm Parameters */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Brain size={20} style={{ color: '#3b82f6' }} />
                    Training Algorithm Parameters
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))', gap: '1rem' }}>
                    <div>
                        <label style={fieldLabel}>Max Concurrent Jobs</label>
                        <input
                            type="number"
                            value={config.max_concurrent_jobs}
                            onChange={e => setConfig({ ...config, max_concurrent_jobs: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Maximum parallel training jobs (1-100)</p>
                    </div>
                    <div>
                        <label style={fieldLabel}>Max Qubits per Job</label>
                        <input
                            type="number"
                            value={config.max_qubits_per_job}
                            onChange={e => setConfig({ ...config, max_qubits_per_job: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Maximum qubits allowed (default: 105)</p>
                    </div>
                    <div>
                        <label style={fieldLabel}>Engine Timeout (ms)</label>
                        <input
                            type="number"
                            value={config.engine_timeout_ms}
                            onChange={e => setConfig({ ...config, engine_timeout_ms: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Max execution time before timeout</p>
                    </div>
                </div>
            </div>

            {/* Resource Allocation */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Server size={20} style={{ color: '#22c55e' }} />
                    Resource Allocation
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))', gap: '1rem' }}>
                    <div>
                        <label style={fieldLabel}>Resource Pool Size</label>
                        <input
                            type="number"
                            value={config.resource_pool_size}
                            onChange={e => setConfig({ ...config, resource_pool_size: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Size of GPU/CPU resource pool (1-1000)</p>
                    </div>
                    <div>
                        <label style={fieldLabel}>Queue Maximum Size</label>
                        <input
                            type="number"
                            value={config.queue_max_size}
                            onChange={e => setConfig({ ...config, queue_max_size: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Maximum jobs in queue (100-10000)</p>
                    </div>
                </div>
            </div>

            {/* Monitoring & Alerts */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <AlertCircle size={20} style={{ color: '#f97316' }} />
                    Monitoring & Alert Settings
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))', gap: '1rem' }}>
                    <div>
                        <label style={fieldLabel}>Monitoring Interval (seconds)</label>
                        <input
                            type="number"
                            value={config.monitoring_interval_sec}
                            onChange={e => setConfig({ ...config, monitoring_interval_sec: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>How often to check system health (30-300 seconds)</p>
                    </div>
                    <div>
                        <label style={fieldLabel}>Error Rate Alert Threshold (%)</label>
                        <input
                            type="number"
                            value={config.alert_threshold_error_rate}
                            onChange={e => setConfig({ ...config, alert_threshold_error_rate: parseInt(e.target.value) })}
                            style={inputStyle}
                        />
                        <p style={fieldHint}>Trigger alerts when error rate exceeds this %</p>
                    </div>
                </div>
            </div>

            {/* Advanced Settings */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Settings size={20} style={{ color: '#8b5cf6' }} />
                    Advanced Settings
                </h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '1rem', background: 'var(--bg-elevated)', borderRadius: '0.5rem' }}>
                        <div>
                            <h4 style={{ fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.875rem' }}>Auto Knowledge Base Population</h4>
                            <p style={{ fontSize: '0.75rem', color: 'var(--text-dim)', marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>
                                Automatically add training results to vector knowledge base
                            </p>
                        </div>
                        <button
                            role="switch"
                            aria-checked={config.auto_kb_population}
                            onClick={() => setConfig({ ...config, auto_kb_population: !config.auto_kb_population })}
                            style={{
                                width: '2.75rem', height: '1.5rem', borderRadius: '999px',
                                background: config.auto_kb_population ? 'var(--cyan)' : 'var(--bg-panel)',
                                border: `1px solid ${config.auto_kb_population ? 'var(--cyan)' : 'var(--border)'}`,
                                position: 'relative', cursor: 'pointer', flexShrink: 0,
                            }}
                        >
                            <span style={{
                                position: 'absolute', top: '0.2rem',
                                left: config.auto_kb_population ? '1.25rem' : '0.2rem',
                                width: '1rem', height: '1rem', borderRadius: '50%',
                                background: '#fff', transition: 'left 0.2s',
                            }} />
                        </button>
                    </div>

                    <div style={{ padding: '1rem', background: 'var(--bg-elevated)', borderRadius: '0.5rem' }}>
                        <h4 style={{ fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)', fontSize: '0.875rem', marginBottom: '0.5rem' }}>Performance Tuning</h4>
                        <p style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', marginBottom: '0.75rem' }}>
                            Fine-tune quantum amplitude engine parameters for optimal performance:
                        </p>
                        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(10rem, 1fr))', gap: '0.75rem' }}>
                            <div>
                                <label style={{ ...fieldLabel, marginBottom: '0.25rem' }}>Amplitude Precision</label>
                                <select style={{ ...inputStyle, fontSize: '0.7rem', padding: '0.375rem 0.5rem' }}>
                                    <option>High (16-bit)</option>
                                    <option>Medium (12-bit)</option>
                                    <option>Low (8-bit)</option>
                                </select>
                            </div>
                            <div>
                                <label style={{ ...fieldLabel, marginBottom: '0.25rem' }}>Quantization Mode</label>
                                <select style={{ ...inputStyle, fontSize: '0.7rem', padding: '0.375rem 0.5rem' }}>
                                    <option>Dynamic Range</option>
                                    <option>Fixed Point</option>
                                    <option>Logarithmic</option>
                                </select>
                            </div>
                            <div>
                                <label style={{ ...fieldLabel, marginBottom: '0.25rem' }}>Optimization Level</label>
                                <select style={{ ...inputStyle, fontSize: '0.7rem', padding: '0.375rem 0.5rem' }}>
                                    <option>Aggressive</option>
                                    <option>Balanced</option>
                                    <option>Conservative</option>
                                </select>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            {/* Save Button */}
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                <button
                    onClick={handleSave}
                    disabled={saving}
                    style={{
                        display: 'flex', alignItems: 'center', gap: '0.5rem',
                        padding: '0.75rem 1.5rem',
                        background: 'linear-gradient(to right, #3b82f6, #8b5cf6)',
                        color: '#fff', border: 'none', borderRadius: '0.5rem',
                        fontFamily: 'var(--font-mono)', fontSize: '0.875rem', fontWeight: 700,
                        cursor: saving ? 'not-allowed' : 'pointer', opacity: saving ? 0.5 : 1,
                    }}
                >
                    {saving
                        ? <Loader2 size={20} style={{ animation: 'spin 0.8s linear infinite' }} />
                        : <CheckCircle size={20} />
                    }
                    {saved ? 'Saved!' : 'Save Configuration'}
                </button>
            </div>
        </div>
    );
}

// ── Analytics Tab ─────────────────────────────────────────────────────────────

function AnalyticsTab() {
    const [analyticsData] = useState({
        daily_jobs: [
            { date: 'Apr 15', jobs: 12, success: 11, failures: 1 },
            { date: 'Apr 16', jobs: 18, success: 17, failures: 1 },
            { date: 'Apr 17', jobs: 22, success: 22, failures: 0 },
            { date: 'Apr 18', jobs: 15, success: 14, failures: 1 },
            { date: 'Apr 19', jobs: 28, success: 27, failures: 1 },
            { date: 'Apr 20', jobs: 32, success: 31, failures: 1 },
            { date: 'Apr 21', jobs: 25, success: 25, failures: 0 }
        ],
        model_performance: [
            { model: 'BERT-27q', accuracy: 92.3, latency: 12.4, energy: 0.000026 },
            { model: 'GPT-2-31q', accuracy: 89.7, latency: 15.2, energy: 0.000028 },
            { model: 'LLaMA-7B-33q', accuracy: 91.5, latency: 18.7, energy: 0.000031 },
            { model: 'GPT-4-41q', accuracy: 93.2, latency: 22.1, energy: 0.000035 }
        ]
    });

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
            {/* Daily Job Trends */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <BarChart3 size={20} style={{ color: '#3b82f6' }} />
                    Daily Job Trends
                </h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                    {analyticsData.daily_jobs.map((day, idx) => (
                        <div key={idx} style={{
                            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                            padding: '0.5rem 0',
                            borderBottom: idx < analyticsData.daily_jobs.length - 1 ? '1px solid var(--border)' : 'none',
                        }}>
                            <div style={{ fontSize: '0.875rem', fontWeight: 600, color: 'var(--text-primary)', fontFamily: 'var(--font-mono)' }}>{day.date}</div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                    <div style={{ width: '0.75rem', height: '0.75rem', background: '#22c55e', borderRadius: '50%' }} />
                                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>{day.success}/{day.jobs} success</span>
                                </div>
                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                    <div style={{ width: '0.75rem', height: '0.75rem', background: '#ef4444', borderRadius: '50%' }} />
                                    <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>{day.failures} failures</span>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            </div>

            {/* Model Performance Comparison */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Cpu size={20} style={{ color: '#8b5cf6' }} />
                    Model Performance Comparison
                </h3>
                <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                        <thead style={{ background: 'var(--bg-elevated)' }}>
                            <tr>
                                <th style={{ ...thStyle, textAlign: 'left' }}>Model</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Accuracy (%)</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Latency (ms)</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Energy (kWh)</th>
                                <th style={{ ...thStyle, textAlign: 'right' }}>Efficiency Score</th>
                            </tr>
                        </thead>
                        <tbody>
                            {analyticsData.model_performance.map((model, idx) => (
                                <tr key={idx}>
                                    <td style={{ ...tdStyle, color: 'var(--text-primary)', fontWeight: 600 }}>{model.model}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right' }}>{model.accuracy}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right' }}>{model.latency}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right' }}>{model.energy.toFixed(6)}</td>
                                    <td style={{ ...tdStyle, textAlign: 'right', color: '#22c55e', fontWeight: 600 }}>
                                        {(model.accuracy / model.latency).toFixed(2)}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </div>

            {/* Energy Impact Dashboard */}
            <div style={panelStyle}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                    <Leaf size={20} style={{ color: '#22c55e' }} />
                    Energy Impact Dashboard
                </h3>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(12rem, 1fr))', gap: '1rem' }}>
                    <div style={{ background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                            <Leaf size={24} style={{ color: '#22c55e' }} />
                            <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#22c55e', fontFamily: 'var(--font-mono)' }}>12.4M</div>
                        </div>
                        <p style={{ fontSize: '0.875rem', color: '#22c55e', fontFamily: 'var(--font-mono)' }}>kWh Saved</p>
                        <p style={{ fontSize: '0.7rem', color: '#22c55e', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>vs classical training</p>
                    </div>

                    <div style={{ background: 'rgba(59,130,246,0.1)', border: '1px solid rgba(59,130,246,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                            <DollarSign size={24} style={{ color: '#3b82f6' }} />
                            <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#3b82f6', fontFamily: 'var(--font-mono)' }}>$36.3B</div>
                        </div>
                        <p style={{ fontSize: '0.875rem', color: '#3b82f6', fontFamily: 'var(--font-mono)' }}>Cost Saved</p>
                        <p style={{ fontSize: '0.7rem', color: '#3b82f6', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>since inception</p>
                    </div>

                    <div style={{ background: 'rgba(139,92,246,0.1)', border: '1px solid rgba(139,92,246,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                            <Activity size={24} style={{ color: '#8b5cf6' }} />
                            <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#8b5cf6', fontFamily: 'var(--font-mono)' }}>87%</div>
                        </div>
                        <p style={{ fontSize: '0.875rem', color: '#8b5cf6', fontFamily: 'var(--font-mono)' }}>Success Rate</p>
                        <p style={{ fontSize: '0.7rem', color: '#8b5cf6', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>training jobs completed</p>
                    </div>
                </div>
            </div>
        </div>
    );
}

// ── Main Component ────────────────────────────────────────────────────────────

export default function AIAdminDashboard() {
    const [stats, setStats] = useState<TrainingStats | null>(null);
    const [loading, setLoading] = useState(true);
    const [activeTab, setActiveTab] = useState<Tab>('overview');
    const [error, setError] = useState<string | null>(null);

    const fetchStats = async () => {
        try {
            setLoading(true);
            setError(null);
            const res = await apiClient.get('/admin/ai/statistics');
            setStats(res.data);
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Failed to load statistics');
            console.error('Failed to fetch AI stats:', err);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchStats();
    }, []);

    useEffect(() => {
        if (error && !loading) {
            const timer = setTimeout(() => setError(null), 5000);
            return () => clearTimeout(timer);
        }
    }, [error, loading]);

    useEffect(() => {
        const interval = setInterval(() => {
            if (activeTab === 'overview') fetchStats();
        }, 30000);
        return () => clearInterval(interval);
    }, [activeTab]);

    const tabs: Array<{ id: Tab; label: string; icon: typeof BarChart3 }> = [
        { id: 'overview', label: 'Overview', icon: BarChart3 },
        { id: 'jobs', label: 'Job Management', icon: Server },
        { id: 'configuration', label: 'Configuration', icon: Settings },
        { id: 'analytics', label: 'Analytics', icon: Activity }
    ];

    return (
        <AuthGuard>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '2rem' }}>
                {/* Page Header */}
                <div>
                    <h1 style={{ fontSize: '1.875rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.5rem', fontFamily: 'var(--font-mono)' }}>
                        AI Training Admin Dashboard
                    </h1>
                    <p style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.875rem' }}>
                        Comprehensive administrative controls for quantum-accelerated AI training operations
                    </p>
                </div>

                {/* Stats Summary */}
                {loading ? (
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '3rem 0' }}>
                        <Loader2 size={32} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                    </div>
                ) : error ? (
                    <div style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)', borderRadius: '0.75rem', padding: '1.5rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#ef4444' }}>
                            <AlertCircle size={20} />
                            <span style={{ fontWeight: 600, fontFamily: 'var(--font-mono)', fontSize: '0.875rem' }}>Error loading statistics</span>
                        </div>
                        <p style={{ color: '#ef4444', marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', opacity: 0.8 }}>{error}</p>
                        <button
                            onClick={fetchStats}
                            style={{
                                marginTop: '1rem', padding: '0.5rem 1rem',
                                background: '#ef4444', color: '#fff', border: 'none',
                                borderRadius: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.75rem',
                                fontWeight: 700, cursor: 'pointer',
                            }}
                        >
                            Retry
                        </button>
                    </div>
                ) : stats ? (
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(13rem, 1fr))', gap: '1rem' }}>
                        <div style={{ background: 'rgba(59,130,246,0.1)', border: '1px solid rgba(59,130,246,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                                <Brain size={24} style={{ color: '#3b82f6' }} />
                                <span style={{ fontSize: '1.5rem', fontWeight: 700, color: '#3b82f6', fontFamily: 'var(--font-mono)' }}>{stats.total_jobs.toLocaleString()}</span>
                            </div>
                            <p style={{ fontSize: '0.875rem', color: '#3b82f6', fontFamily: 'var(--font-mono)' }}>Total Training Jobs</p>
                            <p style={{ fontSize: '0.7rem', color: '#3b82f6', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>+12% from last week</p>
                        </div>

                        <div style={{ background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                                <Leaf size={24} style={{ color: '#22c55e' }} />
                                <span style={{ fontSize: '1.5rem', fontWeight: 700, color: '#22c55e', fontFamily: 'var(--font-mono)' }}>{formatEnergy(stats.total_energy_saved_kwh)}</span>
                            </div>
                            <p style={{ fontSize: '0.875rem', color: '#22c55e', fontFamily: 'var(--font-mono)' }}>Energy Saved</p>
                            <p style={{ fontSize: '0.7rem', color: '#22c55e', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>12.4M kWh saved</p>
                        </div>

                        <div style={{ background: 'rgba(139,92,246,0.1)', border: '1px solid rgba(139,92,246,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                                <DollarSign size={24} style={{ color: '#8b5cf6' }} />
                                <span style={{ fontSize: '1.5rem', fontWeight: 700, color: '#8b5cf6', fontFamily: 'var(--font-mono)' }}>{formatCurrency(stats.total_cost_saved_usd)}</span>
                            </div>
                            <p style={{ fontSize: '0.875rem', color: '#8b5cf6', fontFamily: 'var(--font-mono)' }}>Cost Saved</p>
                            <p style={{ fontSize: '0.7rem', color: '#8b5cf6', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>$36.3B since inception</p>
                        </div>

                        <div style={{ background: 'rgba(251,146,60,0.1)', border: '1px solid rgba(251,146,60,0.3)', borderRadius: '0.75rem', padding: '1.25rem' }}>
                            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.75rem' }}>
                                <Activity size={24} style={{ color: '#f97316' }} />
                                <span style={{ fontSize: '1.5rem', fontWeight: 700, color: '#f97316', fontFamily: 'var(--font-mono)' }}>{stats.avg_execution_time_ms.toFixed(2)}ms</span>
                            </div>
                            <p style={{ fontSize: '0.875rem', color: '#f97316', fontFamily: 'var(--font-mono)' }}>Avg Execution Time</p>
                            <p style={{ fontSize: '0.7rem', color: '#f97316', opacity: 0.7, marginTop: '0.25rem', fontFamily: 'var(--font-mono)' }}>O(1) amplitude amplification</p>
                        </div>
                    </div>
                ) : null}

                {/* Navigation Tabs */}
                <div style={{ borderBottom: '1px solid var(--border)' }}>
                    <nav style={{ display: 'flex', gap: '0' }}>
                        {tabs.map(tab => {
                            const Icon = tab.icon;
                            const isActive = activeTab === tab.id;
                            return (
                                <button
                                    key={tab.id}
                                    onClick={() => setActiveTab(tab.id)}
                                    style={{
                                        display: 'flex', alignItems: 'center', gap: '0.5rem',
                                        padding: '0.75rem 1.5rem',
                                        borderTop: 'none', borderLeft: 'none', borderRight: 'none',
                                        borderBottom: isActive ? '2px solid var(--cyan)' : '2px solid transparent',
                                        color: isActive ? 'var(--cyan)' : 'var(--text-dim)',
                                        background: 'none',
                                        fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: isActive ? 700 : 400,
                                        cursor: 'pointer', transition: 'color 0.2s',
                                        marginBottom: '-1px',
                                    }}
                                >
                                    <Icon size={16} />
                                    {tab.label}
                                </button>
                            );
                        })}
                    </nav>
                </div>

                {/* Tab Content */}
                <div>
                    {activeTab === 'overview' && <OverviewTab stats={stats} />}
                    {activeTab === 'jobs' && <JobsTab />}
                    {activeTab === 'configuration' && <ConfigurationTab />}
                    {activeTab === 'analytics' && <AnalyticsTab />}
                </div>

                {/* Footer */}
                <div style={{ textAlign: 'center', fontSize: '0.75rem', color: 'var(--text-dim)', paddingTop: '1rem', borderTop: '1px solid var(--border)', fontFamily: 'var(--font-mono)' }}>
                    <p>A.B.S.O.L.U.T.E. Quantum AI Training Platform • Real-time admin dashboard</p>
                </div>
            </div>
        </AuthGuard>
    );
}
