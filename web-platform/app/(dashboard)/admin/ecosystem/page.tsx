'use client';

import apiClient from '@/lib/api-client';
import {
    AlertCircle, CheckCircle, ChevronDown, ChevronRight, DollarSign,
    Edit3, Eye, EyeOff, Globe, Package, RefreshCw, Save, Settings2,
    Shield, ToggleLeft, ToggleRight, Zap
} from 'lucide-react';
import { useEffect, useState } from 'react';

// ── Types ────────────────────────────────────────────────────────────────────

interface SubscriptionPackage {
    tier: string;
    name: string;
    price_usd: number;
    description: string;
    features: string[];
    qubit_limit: number;
    rate_limit_per_min: number;
    modules: string[];
    support: string;
    custom?: boolean;
}

interface CreditPackage {
    id: number;
    name: string;
    credits: number;
    price_usd: number;
    description: string;
    bonus_pct: number;
}

interface FeatureFlag {
    key: string;
    value: boolean;
    description: string;
}

interface OverviewData {
    total_users: number;
    active_licenses: number;
    credit_accounts: number;
    total_credit_balance: number;
    packages: Record<string, SubscriptionPackage>;
    feature_flags: Record<string, boolean>;
    timestamp: string;
}

// ── Styles ───────────────────────────────────────────────────────────────────

const panel = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    borderRadius: '0.75rem',
    padding: '1.25rem',
} as React.CSSProperties;

const elevated = {
    background: 'var(--bg-elevated)',
    borderRadius: '0.5rem',
    padding: '0.875rem 1rem',
} as React.CSSProperties;

const labelStyle = {
    fontFamily: 'var(--font-mono)',
    fontSize: '0.6rem',
    letterSpacing: '0.12em',
    color: 'var(--text-dim)',
    textTransform: 'uppercase' as const,
    marginBottom: '0.35rem',
};

const inputStyle = {
    background: 'var(--bg-page)',
    border: '1px solid var(--border)',
    borderRadius: '0.35rem',
    color: 'var(--text)',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.78rem',
    padding: '0.45rem 0.6rem',
    width: '100%',
    outline: 'none',
} as React.CSSProperties;

const btnPrimary = {
    background: 'var(--cyan)',
    color: '#000',
    border: 'none',
    borderRadius: '0.4rem',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.72rem',
    fontWeight: 700,
    letterSpacing: '0.06em',
    padding: '0.45rem 1rem',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    gap: '0.4rem',
} as React.CSSProperties;

const btnGhost = {
    background: 'transparent',
    color: 'var(--text-dim)',
    border: '1px solid var(--border)',
    borderRadius: '0.4rem',
    fontFamily: 'var(--font-mono)',
    fontSize: '0.72rem',
    padding: '0.4rem 0.85rem',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    gap: '0.35rem',
} as React.CSSProperties;

// ── Tab Bar ──────────────────────────────────────────────────────────────────

const TABS = [
    { id: 'packages', label: 'Subscription Packages', icon: Package },
    { id: 'credits', label: 'Credit Packages', icon: Zap },
    { id: 'flags', label: 'Feature Flags', icon: Settings2 },
    { id: 'overview', label: 'Overview', icon: Globe },
];

// ── Packages Tab ─────────────────────────────────────────────────────────────

function PackagesTab() {
    const [packages, setPackages] = useState<Record<string, SubscriptionPackage>>({});
    const [editing, setEditing] = useState<string | null>(null);
    const [draft, setDraft] = useState<Partial<SubscriptionPackage>>({});
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);
    const [addMode, setAddMode] = useState(false);
    const [newTier, setNewTier] = useState('');

    const load = () => {
        setLoading(true);
        apiClient.get('/admin/ecosystem/packages')
            .then(r => setPackages(r.data.packages || {}))
            .catch(() => setStatus({ ok: false, msg: 'Failed to load packages' }))
            .finally(() => setLoading(false));
    };

    useEffect(() => { load(); }, []);

    const startEdit = (tier: string) => {
        setEditing(tier);
        setDraft({ ...packages[tier] });
        setAddMode(false);
    };

    const cancelEdit = () => { setEditing(null); setDraft({}); };

    const save = async () => {
        if (!editing) return;
        setSaving(true);
        try {
            await apiClient.put(`/admin/ecosystem/package/${editing}`, draft);
            setStatus({ ok: true, msg: `Package "${editing}" updated` });
            load();
            cancelEdit();
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setStatus({ ok: false, msg: err.response?.data?.detail || 'Save failed' });
        } finally {
            setSaving(false);
        }
    };

    const createNew = async () => {
        if (!newTier.trim()) return;
        setSaving(true);
        try {
            await apiClient.post('/admin/ecosystem/package', { ...draft, tier: newTier.trim() });
            setStatus({ ok: true, msg: `Package "${newTier}" created` });
            load();
            setAddMode(false);
            setNewTier('');
            setDraft({});
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setStatus({ ok: false, msg: err.response?.data?.detail || 'Create failed' });
        } finally {
            setSaving(false);
        }
    };

    const tierColor = (t: string) => {
        const m: Record<string, string> = { starter: 'var(--cyan)', professional: 'var(--violet)', enterprise: 'var(--amber, #f59e0b)', unlimited: 'var(--red)' };
        return m[t] || 'var(--text-dim)';
    };

    if (loading) return <div style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem', padding: '2rem' }}>Loading packages…</div>;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {status && (
                <div style={{ ...elevated, display: 'flex', alignItems: 'center', gap: '0.6rem', color: status.ok ? 'var(--green, #22c55e)' : 'var(--red)' }}>
                    {status.ok ? <CheckCircle size={14} /> : <AlertCircle size={14} />}
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}>{status.msg}</span>
                    <button onClick={() => setStatus(null)} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', fontSize: '0.9rem' }}>✕</button>
                </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '0.875rem' }}>
                {Object.entries(packages).map(([tier, pkg]) => (
                    <div key={tier} style={{ ...panel, borderTop: `3px solid ${tierColor(tier)}` }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.75rem' }}>
                            <div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.9rem', color: tierColor(tier), textTransform: 'uppercase', letterSpacing: '0.08em' }}>{tier}</div>
                                <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{pkg.name}</div>
                            </div>
                            <div style={{ textAlign: 'right' }}>
                                <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '1.1rem', color: 'var(--cyan)' }}>${pkg.price_usd}</div>
                                <div style={{ fontSize: '0.6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)' }}>/ month</div>
                            </div>
                        </div>

                        {editing === tier ? (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                                <div>
                                    <div style={labelStyle}>Price (USD/month)</div>
                                    <input style={inputStyle} type="number" value={draft.price_usd ?? ''} onChange={e => setDraft(d => ({ ...d, price_usd: parseFloat(e.target.value) }))} />
                                </div>
                                <div>
                                    <div style={labelStyle}>Description</div>
                                    <input style={inputStyle} value={draft.description ?? ''} onChange={e => setDraft(d => ({ ...d, description: e.target.value }))} />
                                </div>
                                <div>
                                    <div style={labelStyle}>Qubit Limit</div>
                                    <input style={inputStyle} type="number" value={draft.qubit_limit ?? ''} onChange={e => setDraft(d => ({ ...d, qubit_limit: parseInt(e.target.value) }))} />
                                </div>
                                <div>
                                    <div style={labelStyle}>Rate Limit (req/min)</div>
                                    <input style={inputStyle} type="number" value={draft.rate_limit_per_min ?? ''} onChange={e => setDraft(d => ({ ...d, rate_limit_per_min: parseInt(e.target.value) }))} />
                                </div>
                                <div>
                                    <div style={labelStyle}>Support Level</div>
                                    <input style={inputStyle} value={draft.support ?? ''} onChange={e => setDraft(d => ({ ...d, support: e.target.value }))} />
                                </div>
                                <div>
                                    <div style={labelStyle}>Features (one per line)</div>
                                    <textarea
                                        style={{ ...inputStyle, resize: 'vertical', minHeight: '80px' }}
                                        value={(draft.features ?? []).join('\n')}
                                        onChange={e => setDraft(d => ({ ...d, features: e.target.value.split('\n').filter(Boolean) }))}
                                    />
                                </div>
                                <div>
                                    <div style={labelStyle}>Industrial Modules</div>
                                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.3rem' }}>
                                        {['pharma', 'logistics', 'finance', 'government', 'defense', 'chemistry', 'security'].map(mod => {
                                            const enabled = (draft.modules ?? []).includes(mod);
                                            return (
                                                <label key={mod} style={{ display: 'flex', alignItems: 'center', gap: '0.3rem', cursor: 'pointer', padding: '0.25rem 0.5rem', borderRadius: '0.3rem', border: `1px solid ${enabled ? 'var(--cyan)' : 'var(--border)'}`, background: enabled ? 'rgba(6,182,212,0.08)' : 'transparent', fontSize: '0.68rem', fontFamily: 'var(--font-mono)', color: enabled ? 'var(--cyan)' : 'var(--text-dim)', transition: 'all 0.15s', userSelect: 'none' }}>
                                                    <input
                                                        type="checkbox"
                                                        checked={enabled}
                                                        style={{ accentColor: 'var(--cyan)', width: '11px', height: '11px' }}
                                                        onChange={e => {
                                                            const prev = draft.modules ?? packages[editing!]?.modules ?? [];
                                                            setDraft(d => ({ ...d, modules: e.target.checked ? [...prev.filter(m => m !== mod), mod] : prev.filter(m => m !== mod) }));
                                                        }}
                                                    />
                                                    {mod.toUpperCase()}
                                                </label>
                                            );
                                        })}
                                    </div>
                                </div>
                                <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.25rem' }}>
                                    <button style={btnPrimary} onClick={save} disabled={saving}>
                                        <Save size={12} />{saving ? 'Saving…' : 'Save'}
                                    </button>
                                    <button style={btnGhost} onClick={cancelEdit}>Cancel</button>
                                </div>
                            </div>
                        ) : (
                            <>
                                <div style={{ fontSize: '0.74rem', color: 'var(--text-dim)', marginBottom: '0.5rem', lineHeight: 1.5 }}>{pkg.description}</div>
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginBottom: '0.6rem' }}>
                                    {(pkg.features || []).slice(0, 4).map((f, i) => (
                                        <span key={i} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', borderRadius: '0.25rem', padding: '0.15rem 0.45rem', fontSize: '0.6rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>{f}</span>
                                    ))}
                                    {(pkg.features || []).length > 4 && (
                                        <span style={{ fontSize: '0.6rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', padding: '0.15rem 0.3rem' }}>+{pkg.features.length - 4} more</span>
                                    )}
                                </div>
                                <div style={{ display: 'flex', gap: '0.5rem', fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
                                    <span>{pkg.qubit_limit?.toLocaleString()} qubits</span>
                                    <span>·</span>
                                    <span>{pkg.rate_limit_per_min} req/min</span>
                                </div>
                                {(pkg.modules ?? []).length > 0 && (
                                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem', marginBottom: '0.6rem' }}>
                                        {(pkg.modules ?? []).map((m: string) => (
                                            <span key={m} style={{ background: 'rgba(6,182,212,0.08)', border: '1px solid rgba(6,182,212,0.3)', borderRadius: '0.25rem', padding: '0.1rem 0.35rem', fontSize: '0.58rem', fontFamily: 'var(--font-mono)', color: 'var(--cyan)' }}>{m.toUpperCase()}</span>
                                        ))}
                                    </div>
                                )}
                                <button style={{ ...btnGhost, width: '100%', justifyContent: 'center' }} onClick={() => startEdit(tier)}>
                                    <Edit3 size={12} /> Edit Package
                                </button>
                            </>
                        )}
                    </div>
                ))}

                {/* Add new package card */}
                {addMode ? (
                    <div style={{ ...panel, borderTop: '3px solid var(--cyan)', borderStyle: 'dashed' }}>
                        <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.85rem', color: 'var(--cyan)', marginBottom: '0.75rem' }}>NEW PACKAGE</div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                            <div>
                                <div style={labelStyle}>Tier ID (e.g. enterprise_custom)</div>
                                <input style={inputStyle} value={newTier} onChange={e => setNewTier(e.target.value)} placeholder="enterprise_custom" />
                            </div>
                            <div>
                                <div style={labelStyle}>Display Name</div>
                                <input style={inputStyle} value={draft.name ?? ''} onChange={e => setDraft(d => ({ ...d, name: e.target.value }))} placeholder="Enterprise Custom" />
                            </div>
                            <div>
                                <div style={labelStyle}>Price (USD/month)</div>
                                <input style={inputStyle} type="number" value={draft.price_usd ?? ''} onChange={e => setDraft(d => ({ ...d, price_usd: parseFloat(e.target.value) }))} />
                            </div>
                            <div>
                                <div style={labelStyle}>Description</div>
                                <input style={inputStyle} value={draft.description ?? ''} onChange={e => setDraft(d => ({ ...d, description: e.target.value }))} />
                            </div>
                            <div>
                                <div style={labelStyle}>Qubit Limit</div>
                                <input style={inputStyle} type="number" value={draft.qubit_limit ?? ''} onChange={e => setDraft(d => ({ ...d, qubit_limit: parseInt(e.target.value) }))} />
                            </div>
                            <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.25rem' }}>
                                <button style={btnPrimary} onClick={createNew} disabled={saving || !newTier.trim()}>
                                    <Save size={12} />{saving ? 'Creating…' : 'Create'}
                                </button>
                                <button style={btnGhost} onClick={() => { setAddMode(false); setDraft({}); setNewTier(''); }}>Cancel</button>
                            </div>
                        </div>
                    </div>
                ) : (
                    <button
                        onClick={() => { setAddMode(true); setEditing(null); }}
                        style={{ ...panel, border: '2px dashed var(--border)', borderRadius: '0.75rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', minHeight: '120px', background: 'transparent' }}
                    >
                        <span style={{ fontSize: '1.5rem' }}>+</span>
                        <span>Add Custom Package</span>
                    </button>
                )}
            </div>
        </div>
    );
}

// ── Credits Tab ───────────────────────────────────────────────────────────────

function CreditsTab() {
    const [credits, setCredits] = useState<CreditPackage[]>([]);
    const [editing, setEditing] = useState<number | null>(null);
    const [draft, setDraft] = useState<Partial<CreditPackage>>({});
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);
    const [addMode, setAddMode] = useState(false);

    const load = () => {
        setLoading(true);
        apiClient.get('/admin/ecosystem/credit-packages')
            .then(r => setCredits(r.data.packages || []))
            .catch(() => setStatus({ ok: false, msg: 'Failed to load credit packages' }))
            .finally(() => setLoading(false));
    };

    useEffect(() => { load(); }, []);

    const startEdit = (pkg: CreditPackage) => { setEditing(pkg.id); setDraft({ ...pkg }); setAddMode(false); };
    const cancelEdit = () => { setEditing(null); setDraft({}); };

    const save = async () => {
        if (editing === null) return;
        setSaving(true);
        try {
            await apiClient.put(`/admin/ecosystem/credit-package/${editing}`, draft);
            setStatus({ ok: true, msg: 'Credit package updated' });
            load();
            cancelEdit();
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setStatus({ ok: false, msg: err.response?.data?.detail || 'Save failed' });
        } finally {
            setSaving(false);
        }
    };

    const createNew = async () => {
        setSaving(true);
        try {
            await apiClient.post('/admin/ecosystem/credit-package', draft);
            setStatus({ ok: true, msg: 'Credit package created' });
            load();
            setAddMode(false);
            setDraft({});
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setStatus({ ok: false, msg: err.response?.data?.detail || 'Create failed' });
        } finally {
            setSaving(false);
        }
    };

    if (loading) return <div style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem', padding: '2rem' }}>Loading credit packages…</div>;

    const EditForm = ({ onSave, onCancel, saving: isSaving }: { onSave: () => void; onCancel: () => void; saving: boolean }) => (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            <div>
                <div style={labelStyle}>Name</div>
                <input style={inputStyle} value={draft.name ?? ''} onChange={e => setDraft(d => ({ ...d, name: e.target.value }))} />
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                <div>
                    <div style={labelStyle}>Credits</div>
                    <input style={inputStyle} type="number" value={draft.credits ?? ''} onChange={e => setDraft(d => ({ ...d, credits: parseInt(e.target.value) }))} />
                </div>
                <div>
                    <div style={labelStyle}>Price (USD)</div>
                    <input style={inputStyle} type="number" step="0.01" value={draft.price_usd ?? ''} onChange={e => setDraft(d => ({ ...d, price_usd: parseFloat(e.target.value) }))} />
                </div>
            </div>
            <div>
                <div style={labelStyle}>Bonus % (0 = none)</div>
                <input style={inputStyle} type="number" value={draft.bonus_pct ?? 0} onChange={e => setDraft(d => ({ ...d, bonus_pct: parseInt(e.target.value) }))} />
            </div>
            <div>
                <div style={labelStyle}>Description</div>
                <input style={inputStyle} value={draft.description ?? ''} onChange={e => setDraft(d => ({ ...d, description: e.target.value }))} />
            </div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button style={btnPrimary} onClick={onSave} disabled={isSaving}>
                    <Save size={12} />{isSaving ? 'Saving…' : 'Save'}
                </button>
                <button style={btnGhost} onClick={onCancel}>Cancel</button>
            </div>
        </div>
    );

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {status && (
                <div style={{ ...elevated, display: 'flex', alignItems: 'center', gap: '0.6rem', color: status.ok ? 'var(--green, #22c55e)' : 'var(--red)' }}>
                    {status.ok ? <CheckCircle size={14} /> : <AlertCircle size={14} />}
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}>{status.msg}</span>
                    <button onClick={() => setStatus(null)} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>✕</button>
                </div>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(260px, 1fr))', gap: '0.875rem' }}>
                {credits.map(pkg => (
                    <div key={pkg.id} style={{ ...panel, borderTop: '3px solid var(--violet, #8b5cf6)' }}>
                        {editing === pkg.id ? (
                            <EditForm onSave={save} onCancel={cancelEdit} saving={saving} />
                        ) : (
                            <>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '0.6rem' }}>
                                    <div>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.85rem', color: 'var(--text)' }}>{pkg.name}</div>
                                        <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>{pkg.description}</div>
                                    </div>
                                    <div style={{ textAlign: 'right', flexShrink: 0 }}>
                                        <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '1rem', color: 'var(--cyan)' }}>${pkg.price_usd.toFixed(2)}</div>
                                    </div>
                                </div>
                                <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.75rem' }}>
                                    <span style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', borderRadius: '0.25rem', padding: '0.2rem 0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--cyan)' }}>
                                        <Zap size={10} style={{ display: 'inline', marginRight: '0.2rem' }} />
                                        {pkg.credits.toLocaleString()} credits
                                    </span>
                                    {pkg.bonus_pct > 0 && (
                                        <span style={{ background: 'rgba(34,197,94,0.1)', border: '1px solid rgba(34,197,94,0.3)', borderRadius: '0.25rem', padding: '0.2rem 0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: '#22c55e' }}>
                                            +{pkg.bonus_pct}% bonus
                                        </span>
                                    )}
                                </div>
                                <button style={{ ...btnGhost, width: '100%', justifyContent: 'center' }} onClick={() => startEdit(pkg)}>
                                    <Edit3 size={12} /> Edit
                                </button>
                            </>
                        )}
                    </div>
                ))}

                {addMode ? (
                    <div style={{ ...panel, borderTop: '3px solid var(--cyan)', borderStyle: 'dashed' }}>
                        <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.85rem', color: 'var(--cyan)', marginBottom: '0.75rem' }}>NEW CREDIT PACKAGE</div>
                        <EditForm onSave={createNew} onCancel={() => { setAddMode(false); setDraft({}); }} saving={saving} />
                    </div>
                ) : (
                    <button
                        onClick={() => { setAddMode(true); cancelEdit(); }}
                        style={{ ...panel, border: '2px dashed var(--border)', borderRadius: '0.75rem', cursor: 'pointer', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '0.5rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', minHeight: '100px', background: 'transparent' }}
                    >
                        <span style={{ fontSize: '1.5rem' }}>+</span>
                        <span>Add Credit Package</span>
                    </button>
                )}
            </div>
        </div>
    );
}

// ── Feature Flags Tab ─────────────────────────────────────────────────────────

const FLAG_DESCRIPTIONS: Record<string, string> = {
    registration_open: 'Allow new user registrations',
    pharma_module: 'Pharma drug screening module',
    defense_module: 'Defense & military module',
    finance_module: 'Finance & risk module',
    logistics_module: 'Logistics & routing module',
    government_module: 'Government & compliance module',
    lab_assistant: 'AI Lab Assistant (Claude-powered)',
    mcp_server: 'MCP Server for Claude Desktop/Code',
    developer_api: 'Developer API Key platform',
    maintenance_mode: 'Maintenance mode — blocks all non-admin requests',
    debug_mode: 'Debug logging & extended error details',
    security_audit: 'Security audit pipeline (holomisha Ψ)',
    compound_library: 'Personal compound library feature',
    quantum_credits: 'Quantum Credits pay-as-you-go billing',
};

function FlagsTab() {
    const [flags, setFlags] = useState<FeatureFlag[]>([]);
    const [loading, setLoading] = useState(true);
    const [toggling, setToggling] = useState<string | null>(null);
    const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);

    const load = () => {
        setLoading(true);
        apiClient.get('/admin/ecosystem/feature-flags')
            .then(r => {
                const raw = r.data.flags || {};
                setFlags(Object.entries(raw).map(([key, value]) => ({
                    key,
                    value: value as boolean,
                    description: FLAG_DESCRIPTIONS[key] || key,
                })));
            })
            .catch(() => setStatus({ ok: false, msg: 'Failed to load feature flags' }))
            .finally(() => setLoading(false));
    };

    useEffect(() => { load(); }, []);

    const toggle = async (key: string, current: boolean) => {
        setToggling(key);
        try {
            await apiClient.put(`/admin/ecosystem/feature-flag/${key}`, { value: !current });
            setFlags(prev => prev.map(f => f.key === key ? { ...f, value: !current } : f));
            setStatus({ ok: true, msg: `Flag "${key}" ${!current ? 'enabled' : 'disabled'}` });
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setStatus({ ok: false, msg: err.response?.data?.detail || 'Toggle failed' });
        } finally {
            setToggling(null);
        }
    };

    if (loading) return <div style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem', padding: '2rem' }}>Loading feature flags…</div>;

    const critical = flags.filter(f => ['maintenance_mode', 'registration_open', 'debug_mode'].includes(f.key));
    const modules = flags.filter(f => f.key.endsWith('_module'));
    const rest = flags.filter(f => !critical.find(c => c.key === f.key) && !modules.find(m => m.key === f.key));

    const FlagGroup = ({ title, items }: { title: string; items: FeatureFlag[] }) => (
        <div style={panel}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', letterSpacing: '0.14em', color: 'var(--text-dim)', textTransform: 'uppercase', marginBottom: '0.75rem' }}>{title}</div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                {items.map((flag, i) => (
                    <div
                        key={flag.key}
                        style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            padding: '0.65rem 0',
                            borderBottom: i < items.length - 1 ? '1px solid var(--border)' : 'none',
                        }}
                    >
                        <div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', color: 'var(--text)', marginBottom: '0.15rem' }}>{flag.key}</div>
                            <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>{flag.description}</div>
                        </div>
                        <button
                            onClick={() => toggle(flag.key, flag.value)}
                            disabled={toggling === flag.key}
                            style={{ background: 'none', border: 'none', cursor: 'pointer', color: flag.value ? 'var(--cyan)' : 'var(--border)', opacity: toggling === flag.key ? 0.5 : 1, transition: 'color 0.15s' }}
                            title={flag.value ? 'Click to disable' : 'Click to enable'}
                        >
                            {flag.value
                                ? <ToggleRight size={28} />
                                : <ToggleLeft size={28} />
                            }
                        </button>
                    </div>
                ))}
            </div>
        </div>
    );

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {status && (
                <div style={{ ...elevated, display: 'flex', alignItems: 'center', gap: '0.6rem', color: status.ok ? 'var(--green, #22c55e)' : 'var(--red)' }}>
                    {status.ok ? <CheckCircle size={14} /> : <AlertCircle size={14} />}
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem' }}>{status.msg}</span>
                    <button onClick={() => setStatus(null)} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>✕</button>
                </div>
            )}
            {critical.length > 0 && <FlagGroup title="Critical System Flags" items={critical} />}
            {modules.length > 0 && <FlagGroup title="Industry Modules" items={modules} />}
            {rest.length > 0 && <FlagGroup title="Platform Features" items={rest} />}
        </div>
    );
}

// ── Overview Tab ──────────────────────────────────────────────────────────────

function OverviewTab() {
    const [data, setData] = useState<OverviewData | null>(null);
    const [loading, setLoading] = useState(true);
    const [expanded, setExpanded] = useState<string | null>(null);

    const load = () => {
        setLoading(true);
        apiClient.get('/admin/ecosystem/overview')
            .then(r => setData(r.data))
            .catch(() => setData(null))
            .finally(() => setLoading(false));
    };

    useEffect(() => { load(); }, []);

    if (loading) return <div style={{ color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem', padding: '2rem' }}>Loading overview…</div>;
    if (!data) return <div style={{ color: 'var(--red)', fontFamily: 'var(--font-mono)', fontSize: '0.8rem', padding: '2rem' }}>Failed to load overview</div>;

    const Stat = ({ label, value, unit }: { label: string; value: string | number; unit?: string }) => (
        <div style={elevated}>
            <div style={labelStyle}>{label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.3rem', fontWeight: 700, color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)' }}>
                {typeof value === 'number' ? value.toLocaleString() : value}
                {unit && <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginLeft: '0.3rem' }}>{unit}</span>}
            </div>
        </div>
    );

    const activeFlags = Object.values(data.feature_flags || {}).filter(Boolean).length;
    const totalFlags = Object.keys(data.feature_flags || {}).length;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: '0.75rem' }}>
                <Stat label="Total Users" value={data.total_users} />
                <Stat label="Active Licenses" value={data.active_licenses} />
                <Stat label="Credit Accounts" value={data.credit_accounts} />
                <Stat label="Total Credits" value={data.total_credit_balance?.toLocaleString() ?? '—'} />
                <Stat label="Sub Packages" value={Object.keys(data.packages || {}).length} />
                <Stat label="Feature Flags" value={`${activeFlags}/${totalFlags}`} unit="active" />
            </div>

            {/* Package pricing summary */}
            <div style={panel}>
                <button
                    onClick={() => setExpanded(expanded === 'packages' ? null : 'packages')}
                    style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text)', width: '100%', padding: 0 }}
                >
                    <Package size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, flex: 1, textAlign: 'left' }}>Subscription Packages</span>
                    {expanded === 'packages' ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                </button>
                {expanded === 'packages' && (
                    <div style={{ marginTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                        {Object.entries(data.packages || {}).map(([tier, pkg]) => (
                            <div key={tier} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.4rem 0.6rem', background: 'var(--bg-elevated)', borderRadius: '0.3rem' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{tier}</span>
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--cyan)' }}>${(pkg as SubscriptionPackage).price_usd}/mo</span>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Feature flags summary */}
            <div style={panel}>
                <button
                    onClick={() => setExpanded(expanded === 'flags' ? null : 'flags')}
                    style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text)', width: '100%', padding: 0 }}
                >
                    <Shield size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, flex: 1, textAlign: 'left' }}>Feature Flags</span>
                    {expanded === 'flags' ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                </button>
                {expanded === 'flags' && (
                    <div style={{ marginTop: '0.75rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '0.35rem' }}>
                        {Object.entries(data.feature_flags || {}).map(([key, val]) => (
                            <div key={key} style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', padding: '0.3rem 0.5rem', background: 'var(--bg-elevated)', borderRadius: '0.25rem' }}>
                                <div style={{ width: '6px', height: '6px', borderRadius: '50%', background: val ? 'var(--cyan)' : 'var(--border)', flexShrink: 0 }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: val ? 'var(--text)' : 'var(--text-dim)' }}>{key}</span>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', textAlign: 'right' }}>
                Last updated: {data.timestamp ? new Date(data.timestamp).toLocaleTimeString() : '—'}
            </div>
        </div>
    );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function EcosystemPage() {
    const [tab, setTab] = useState('packages');

    return (
        <div style={{ padding: '1.5rem 2rem', maxWidth: '1400px' }}>
            {/* Header */}
            <div style={{ marginBottom: '1.5rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.4rem' }}>
                    <Settings2 size={20} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.2rem', fontWeight: 700, margin: 0, letterSpacing: '0.06em', color: 'var(--text)' }}>
                        ECOSYSTEM CONTROL
                    </h1>
                    <span style={{ background: 'rgba(6,182,212,0.12)', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, letterSpacing: '0.1em', padding: '0.15rem 0.5rem', borderRadius: '0.25rem' }}>
                        ADMIN
                    </span>
                </div>
                <p style={{ color: 'var(--text-dim)', fontSize: '0.8rem', margin: 0, fontFamily: 'var(--font-mono)' }}>
                    Manage subscription packages, credit pricing, feature flags, and platform configuration
                </p>
            </div>

            {/* Tab bar */}
            <div style={{ display: 'flex', gap: '0', marginBottom: '1.5rem', borderBottom: '1px solid var(--border)' }}>
                {TABS.map(t => {
                    const Icon = t.icon;
                    const active = tab === t.id;
                    return (
                        <button
                            key={t.id}
                            onClick={() => setTab(t.id)}
                            style={{
                                display: 'flex',
                                alignItems: 'center',
                                gap: '0.4rem',
                                padding: '0.6rem 1rem',
                                background: 'none',
                                border: 'none',
                                borderBottom: active ? '2px solid var(--cyan)' : '2px solid transparent',
                                color: active ? 'var(--cyan)' : 'var(--text-dim)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.72rem',
                                fontWeight: active ? 700 : 400,
                                cursor: 'pointer',
                                letterSpacing: '0.05em',
                                marginBottom: '-1px',
                                transition: 'color 0.12s',
                                whiteSpace: 'nowrap',
                            }}
                        >
                            <Icon size={13} />
                            {t.label}
                        </button>
                    );
                })}
                <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', paddingBottom: '0.25rem' }}>
                    <button
                        style={{ ...btnGhost, fontSize: '0.68rem' }}
                        onClick={() => { /* trigger reload in child via key */ window.location.reload(); }}
                    >
                        <RefreshCw size={11} /> Refresh
                    </button>
                </div>
            </div>

            {/* Tab content */}
            {tab === 'packages' && <PackagesTab />}
            {tab === 'credits' && <CreditsTab />}
            {tab === 'flags' && <FlagsTab />}
            {tab === 'overview' && <OverviewTab />}
        </div>
    );
}
