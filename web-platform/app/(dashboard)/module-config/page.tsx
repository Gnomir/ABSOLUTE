'use client';

import { useCallback, useEffect, useState } from 'react';
import {
    AlertCircle,
    CheckCircle,
    ChevronDown,
    ChevronRight,
    Loader2,
    Lock,
    Plus,
    RefreshCw,
    Save,
    Settings,
    SlidersHorizontal,
    Star,
    Trash2,
    X,
    Zap,
} from 'lucide-react';
import { useAuth } from '@/lib/context/auth-context';

// ─── Constants ────────────────────────────────────────────────────────────────

const MODULES = ['pharma', 'logistics', 'finance', 'defense', 'government', 'chemistry', 'uit'] as const;
type ModuleKey = typeof MODULES[number];

const MODULE_LABELS: Record<string, string> = {
    pharma: 'PHARMA', logistics: 'LOGISTICS', finance: 'FINANCE',
    defense: 'DEFENSE', government: 'GOVT', chemistry: 'CHEM', uit: 'UIT',
};

const TIER_COLOR: Record<string, string> = {
    free:         'var(--text-dim)',
    starter:      'var(--cyan)',
    professional: 'var(--violet)',
    enterprise:   '#f59e0b',
    unlimited:    'var(--red)',
};

const CAT_COLOR: Record<string, string> = {
    threshold:         'var(--cyan)',
    scoring_weight:    'var(--violet)',
    algorithm_param:   '#f59e0b',
    physical_constant: 'var(--text-dim)',
};

const CAT_LABEL: Record<string, string> = {
    threshold:         'THRESHOLD',
    scoring_weight:    'SCORING WEIGHT',
    algorithm_param:   'ALGORITHM PARAM',
    physical_constant: 'PHYSICAL CONSTANT',
};

// ─── Types ────────────────────────────────────────────────────────────────────

interface ParamSchema {
    param_key: string;
    param_name: string;
    description: string | null;
    scientific_ref: string | null;
    data_type: 'float' | 'int' | 'bool' | 'str';
    default_value: unknown;
    min_value: number | null;
    max_value: number | null;
    allowed_values: string[] | null;
    unit: string | null;
    category: string;
    is_fixed: boolean;
    min_tier: string;
    endpoint: string | null;
}

interface SchemaData {
    module: string;
    tier: string;
    param_count: number;
    params: ParamSchema[];
}

interface Profile {
    id: number;
    module: string;
    profile_name: string;
    description: string | null;
    is_default: boolean;
    is_shared: boolean;
    endpoint_scope: string | null;
    license_tier: string | null;
    created_at: string | null;
    updated_at: string | null;
}

interface ProfileValue {
    param_key: string;
    value: unknown;
    validation_ok: boolean;
    set_at: string | null;
    set_by: string | null;
}

interface ProfileDetail extends Profile {
    values: ProfileValue[];
    value_count: number;
}

interface PlatformDefault {
    param_key: string;
    value: unknown;
    schema_default: unknown;
    changed_by: string | null;
    changed_at: string | null;
}

// ─── Auth + fetch helpers ─────────────────────────────────────────────────────

function authHeader(): Record<string, string> {
    if (typeof window === 'undefined') return {};
    const h: Record<string, string> = {};
    const token = localStorage.getItem('access_token');
    const key   = localStorage.getItem('license_key');
    if (token) h['Authorization'] = `Bearer ${token}`;
    if (key)   h['X-License-Key'] = key;
    return h;
}

async function apiFetch<T>(path: string, opts: RequestInit = {}): Promise<T> {
    const res = await fetch(`/api/v1${path}`, {
        ...opts,
        headers: {
            'Content-Type': 'application/json',
            ...authHeader(),
            ...(opts.headers ?? {}),
        },
    });
    if (!res.ok) {
        const body = await res.json().catch(() => ({ detail: res.statusText }));
        const detail = body.detail;
        if (detail && typeof detail === 'object' && (detail as Record<string, unknown>).validation_errors) {
            throw new Error(
                ((detail as Record<string, unknown>).validation_errors as string[]).join('; ')
            );
        }
        throw new Error(typeof detail === 'string' ? detail : res.statusText);
    }
    return res.json() as Promise<T>;
}

// ─── Shared styles ────────────────────────────────────────────────────────────

const S = {
    panel: {
        background: 'var(--bg-panel)',
        border: '1px solid var(--border)',
        padding: '1rem 1.25rem',
    } as React.CSSProperties,
    void: {
        background: 'var(--bg-void)',
        padding: '0.6rem 0.875rem',
    } as React.CSSProperties,
    input: {
        background: 'var(--bg-page)',
        border: '1px solid var(--border)',
        color: 'var(--text)',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.78rem',
        padding: '0.4rem 0.6rem',
        outline: 'none',
        width: '100%',
    } as React.CSSProperties,
    btn: {
        background: 'var(--cyan)',
        color: '#000',
        border: 'none',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.72rem',
        fontWeight: 700,
        letterSpacing: '0.06em',
        padding: '0.45rem 1rem',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        gap: '0.4rem',
    } as React.CSSProperties,
    btnGhost: {
        background: 'transparent',
        color: 'var(--text-dim)',
        border: '1px solid var(--border)',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.7rem',
        padding: '0.35rem 0.75rem',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        gap: '0.35rem',
    } as React.CSSProperties,
    btnDanger: {
        background: 'transparent',
        color: 'var(--red)',
        border: '1px solid var(--red)',
        fontFamily: 'var(--font-mono)',
        fontSize: '0.7rem',
        padding: '0.35rem 0.75rem',
        cursor: 'pointer',
        display: 'flex',
        alignItems: 'center',
        gap: '0.35rem',
    } as React.CSSProperties,
    mono: { fontFamily: 'var(--font-mono)', fontSize: '0.75rem' } as React.CSSProperties,
    label: {
        fontFamily: 'var(--font-mono)',
        fontSize: '0.58rem',
        letterSpacing: '0.12em',
        color: 'var(--text-dim)',
        textTransform: 'uppercase' as const,
        marginBottom: '0.3rem',
        display: 'block',
    },
};

// ─── Micro-components ─────────────────────────────────────────────────────────

function StatusMsg({ ok, msg, onClose }: { ok: boolean; msg: string; onClose: () => void }) {
    return (
        <div style={{
            ...S.void,
            display: 'flex', alignItems: 'center', gap: '0.6rem',
            color: ok ? 'var(--mint)' : 'var(--red)',
            marginBottom: '0.75rem',
            border: `1px solid ${ok ? 'var(--mint)' : 'var(--red)'}`,
        }}>
            {ok ? <CheckCircle size={13} /> : <AlertCircle size={13} />}
            <span style={S.mono}>{msg}</span>
            <button onClick={onClose} style={{ marginLeft: 'auto', background: 'none', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
                <X size={12} />
            </button>
        </div>
    );
}

function TierBadge({ tier, isFixed }: { tier: string; isFixed?: boolean }) {
    if (isFixed) {
        return (
            <span style={{ ...S.mono, fontSize: '0.56rem', color: 'var(--text-dim)', background: 'var(--bg-page)', padding: '0.1rem 0.4rem', letterSpacing: '0.08em' }}>
                FIXED
            </span>
        );
    }
    const c = TIER_COLOR[tier] ?? 'var(--text-dim)';
    return (
        <span style={{ ...S.mono, fontSize: '0.56rem', color: c, border: `1px solid ${c}`, padding: '0.1rem 0.35rem', letterSpacing: '0.06em', textTransform: 'uppercase' }}>
            {tier}+
        </span>
    );
}

// ─── Schema Tab ───────────────────────────────────────────────────────────────

function SchemaTab({ module }: { module: string }) {
    const [data, setData]     = useState<SchemaData | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError]   = useState<string | null>(null);
    const [search, setSearch] = useState('');
    const [expanded, setExpanded] = useState<Set<string>>(new Set(['threshold']));

    const load = useCallback(() => {
        setLoading(true);
        setError(null);
        apiFetch<SchemaData>(`/module-config/schema/${module}`)
            .then(setData)
            .catch(e => setError((e as Error).message))
            .finally(() => setLoading(false));
    }, [module]);

    useEffect(() => { load(); }, [load]);

    if (loading) return <div style={{ padding: '2rem', color: 'var(--text-dim)', ...S.mono }}>Loading schema…</div>;
    if (error)   return <div style={{ padding: '2rem', color: 'var(--red)', ...S.mono }}>Error: {error}</div>;
    if (!data)   return null;

    const lower = search.toLowerCase();
    const filtered = lower
        ? data.params.filter(p => p.param_key.toLowerCase().includes(lower) || p.param_name.toLowerCase().includes(lower))
        : data.params;

    const byCategory: Record<string, ParamSchema[]> = {};
    for (const p of filtered) {
        (byCategory[p.category] ??= []).push(p);
    }

    const toggle = (cat: string) => {
        setExpanded(s => {
            const n = new Set(s);
            n.has(cat) ? n.delete(cat) : n.add(cat);
            return n;
        });
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {/* Toolbar */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
                <input
                    placeholder="Search by key or name…"
                    value={search}
                    onChange={e => setSearch(e.target.value)}
                    style={{ ...S.input, maxWidth: '340px' }}
                />
                <span style={{ ...S.mono, fontSize: '0.62rem', color: 'var(--text-dim)', marginLeft: 'auto' }}>
                    {data.param_count} params · tier:{' '}
                    <span style={{ color: TIER_COLOR[data.tier] ?? 'var(--cyan)', textTransform: 'uppercase' }}>{data.tier}</span>
                </span>
            </div>

            {/* Categories */}
            {Object.keys(CAT_LABEL)
                .filter(cat => byCategory[cat]?.length > 0)
                .map(cat => (
                    <div key={cat} style={S.panel}>
                        {/* Category header */}
                        <button
                            onClick={() => toggle(cat)}
                            style={{ background: 'none', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '0.5rem', width: '100%', padding: 0 }}
                        >
                            <span style={{ width: '7px', height: '7px', borderRadius: '50%', background: CAT_COLOR[cat] ?? 'var(--border)', flexShrink: 0 }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.68rem', letterSpacing: '0.1em', color: CAT_COLOR[cat] ?? 'var(--text-dim)', flex: 1, textAlign: 'left' }}>
                                {CAT_LABEL[cat]} ({byCategory[cat].length})
                            </span>
                            {expanded.has(cat)
                                ? <ChevronDown  size={11} style={{ color: 'var(--text-dim)' }} />
                                : <ChevronRight size={11} style={{ color: 'var(--text-dim)' }} />
                            }
                        </button>

                        {/* Param rows */}
                        {expanded.has(cat) && (
                            <div style={{ marginTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                                {byCategory[cat].map(p => (
                                    <div key={p.param_key} style={{ ...S.void, borderLeft: `2px solid ${CAT_COLOR[p.category] ?? 'var(--border)'}` }}>
                                        {/* Row header */}
                                        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', marginBottom: '0.2rem' }}>
                                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 600, flex: 1 }}>
                                                {p.param_name}
                                                {p.unit && <span style={{ color: 'var(--text-dim)', fontWeight: 400, marginLeft: '0.4rem' }}>[{p.unit}]</span>}
                                            </span>
                                            <TierBadge tier={p.min_tier} isFixed={p.is_fixed} />
                                        </div>
                                        {/* param_key */}
                                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--cyan)', opacity: 0.7, marginBottom: '0.25rem', letterSpacing: '0.03em' }}>
                                            {p.param_key}
                                        </div>
                                        {/* Description */}
                                        {p.description && (
                                            <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', marginBottom: '0.3rem', lineHeight: 1.55 }}>
                                                {p.description.length > 220 ? p.description.slice(0, 220) + '…' : p.description}
                                            </div>
                                        )}
                                        {/* Meta row */}
                                        <div style={{ display: 'flex', gap: '1.25rem', flexWrap: 'wrap' }}>
                                            <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                type: <span style={{ color: 'var(--text)' }}>{p.data_type}</span>
                                            </span>
                                            <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                default: <span style={{ color: 'var(--cyan)' }}>{String(p.default_value)}</span>
                                            </span>
                                            {p.min_value !== null && (
                                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                    min: <span style={{ color: 'var(--text)' }}>{p.min_value}</span>
                                                </span>
                                            )}
                                            {p.max_value !== null && (
                                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                    max: <span style={{ color: 'var(--text)' }}>{p.max_value}</span>
                                                </span>
                                            )}
                                            {p.allowed_values && (
                                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                    allowed: <span style={{ color: 'var(--text)' }}>{p.allowed_values.join(' | ')}</span>
                                                </span>
                                            )}
                                            {p.endpoint && (
                                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                                    endpoint: <span style={{ color: 'var(--violet)' }}>{p.endpoint}</span>
                                                </span>
                                            )}
                                        </div>
                                        {/* Sci ref */}
                                        {p.scientific_ref && (
                                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', marginTop: '0.25rem', fontStyle: 'italic', opacity: 0.65 }}>
                                                {p.scientific_ref.length > 120 ? p.scientific_ref.slice(0, 120) + '…' : p.scientific_ref}
                                            </div>
                                        )}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                ))}

            {filtered.length === 0 && (
                <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-dim)', ...S.mono, border: '1px dashed var(--border)' }}>
                    No parameters match &ldquo;{search}&rdquo;.
                </div>
            )}
        </div>
    );
}

// ─── Profile Value Editor ─────────────────────────────────────────────────────

function ProfileValuesEditor({
    module,
    profileId,
    schema,
    currentValues,
    onSaved,
}: {
    module: string;
    profileId: number;
    schema: ParamSchema[];
    currentValues: ProfileValue[];
    onSaved: () => void;
}) {
    const init = () => {
        const d: Record<string, string> = {};
        for (const v of currentValues) d[v.param_key] = String(v.value);
        return d;
    };

    const [draft, setDraft]   = useState<Record<string, string>>(init);
    const [saving, setSaving] = useState(false);
    const [status, setStatus] = useState<{ ok: boolean; msg: string } | null>(null);

    const editable = schema.filter(p => !p.is_fixed);

    const setField = (key: string, val: string) => setDraft(d => ({ ...d, [key]: val }));

    const save = async () => {
        setSaving(true);
        setStatus(null);
        const values: Record<string, unknown> = {};
        for (const p of editable) {
            const raw = draft[p.param_key];
            if (raw === undefined || raw === '') continue;
            if (p.data_type === 'float') {
                const n = parseFloat(raw);
                if (!isNaN(n)) values[p.param_key] = n;
            } else if (p.data_type === 'int') {
                const n = parseInt(raw, 10);
                if (!isNaN(n)) values[p.param_key] = n;
            } else if (p.data_type === 'bool') {
                values[p.param_key] = raw === 'true';
            } else {
                values[p.param_key] = raw;
            }
        }
        if (Object.keys(values).length === 0) {
            setStatus({ ok: false, msg: 'No values entered. Edit at least one field.' });
            setSaving(false);
            return;
        }
        try {
            const r = await apiFetch<{ saved: number }>(`/module-config/profiles/${module}/${profileId}/values`, {
                method: 'PUT',
                body: JSON.stringify({ values }),
            });
            setStatus({ ok: true, msg: `Saved ${r.saved} parameter(s)` });
            onSaved();
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        } finally {
            setSaving(false);
        }
    };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {status && <StatusMsg {...status} onClose={() => setStatus(null)} />}

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {editable.map(p => {
                    const saved = currentValues.find(v => v.param_key === p.param_key);
                    const val   = draft[p.param_key] ?? '';
                    const modified = val !== '' && val !== String(p.default_value);
                    return (
                        <div key={p.param_key} style={{ ...S.void, borderLeft: `2px solid ${modified ? 'var(--cyan)' : 'var(--border)'}` }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                                <span style={{ ...S.mono, fontSize: '0.72rem', fontWeight: 600, flex: 1 }}>
                                    {p.param_name}
                                    {p.unit && <span style={{ color: 'var(--text-dim)', fontWeight: 400, marginLeft: '0.35rem' }}>[{p.unit}]</span>}
                                </span>
                                <TierBadge tier={p.min_tier} />
                                {modified && (
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--cyan)', letterSpacing: '0.08em' }}>
                                        MODIFIED
                                    </span>
                                )}
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                                {/* Input */}
                                {p.data_type === 'bool' ? (
                                    <select
                                        value={val || String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '110px', flex: 'none' }}
                                    >
                                        <option value="true">true</option>
                                        <option value="false">false</option>
                                    </select>
                                ) : p.allowed_values ? (
                                    <select
                                        value={val || String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '200px', flex: 'none' }}
                                    >
                                        {p.allowed_values.map(av => <option key={av} value={av}>{av}</option>)}
                                    </select>
                                ) : (
                                    <input
                                        type="text"
                                        value={val}
                                        placeholder={String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '200px', flex: 'none' }}
                                    />
                                )}
                                {/* Hints */}
                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    schema: <span style={{ color: 'var(--cyan)' }}>{String(p.default_value)}</span>
                                </span>
                                {saved && (
                                    <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                        saved: <span style={{ color: 'var(--violet)' }}>{String(saved.value)}</span>
                                    </span>
                                )}
                                {p.min_value !== null && p.max_value !== null && (
                                    <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                        [{p.min_value}…{p.max_value}]
                                    </span>
                                )}
                            </div>
                        </div>
                    );
                })}
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                <button onClick={save} disabled={saving} style={S.btn}>
                    {saving
                        ? <Loader2 size={12} style={{ animation: 'spin 1s linear infinite' }} />
                        : <Save size={12} />
                    }
                    SAVE VALUES
                </button>
            </div>
        </div>
    );
}

// ─── Profiles Tab ─────────────────────────────────────────────────────────────

function ProfilesTab({ module, schema }: { module: string; schema: ParamSchema[] }) {
    const { isAuthenticated } = useAuth();
    const [profiles, setProfiles]         = useState<Profile[]>([]);
    const [loading, setLoading]           = useState(false);
    const [detail, setDetail]             = useState<ProfileDetail | null>(null);
    const [detailLoading, setDetailLoading] = useState(false);
    const [status, setStatus]             = useState<{ ok: boolean; msg: string } | null>(null);
    const [creating, setCreating]         = useState(false);
    const [newName, setNewName]           = useState('');
    const [newDesc, setNewDesc]           = useState('');
    const [submitting, setSubmitting]     = useState(false);

    const load = useCallback(() => {
        if (!isAuthenticated) return;
        setLoading(true);
        apiFetch<{ module: string; profiles: Profile[] }>(`/module-config/profiles/${module}`)
            .then(d => setProfiles(d.profiles))
            .catch(e => setStatus({ ok: false, msg: (e as Error).message }))
            .finally(() => setLoading(false));
    }, [module, isAuthenticated]);

    useEffect(() => { setDetail(null); load(); }, [load]);

    const openDetail = (id: number) => {
        setDetailLoading(true);
        apiFetch<ProfileDetail>(`/module-config/profiles/${module}/${id}`)
            .then(setDetail)
            .catch(e => setStatus({ ok: false, msg: (e as Error).message }))
            .finally(() => setDetailLoading(false));
    };

    const activate = async (id: number) => {
        try {
            await apiFetch(`/module-config/profiles/${module}/${id}/activate`, { method: 'POST' });
            setStatus({ ok: true, msg: 'Profile set as default' });
            load();
            if (detail?.id === id) setDetail(d => d ? { ...d, is_default: true } : null);
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        }
    };

    const del = async (id: number, name: string) => {
        if (!window.confirm(`Delete profile "${name}"?`)) return;
        try {
            await apiFetch(`/module-config/profiles/${module}/${id}`, { method: 'DELETE' });
            setStatus({ ok: true, msg: `Profile "${name}" deleted` });
            if (detail?.id === id) setDetail(null);
            load();
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        }
    };

    const create = async () => {
        if (!newName.trim()) return;
        setSubmitting(true);
        try {
            await apiFetch(`/module-config/profiles/${module}`, {
                method: 'POST',
                body: JSON.stringify({ profile_name: newName.trim(), description: newDesc.trim() || null }),
            });
            setStatus({ ok: true, msg: `Profile "${newName}" created` });
            setCreating(false); setNewName(''); setNewDesc('');
            load();
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        } finally {
            setSubmitting(false);
        }
    };

    if (!isAuthenticated) {
        return (
            <div style={{ padding: '3rem', textAlign: 'center', border: '1px dashed var(--border)' }}>
                <Lock size={22} style={{ color: 'var(--text-dim)', marginBottom: '0.75rem' }} />
                <div style={{ ...S.mono, color: 'var(--text-dim)' }}>Sign in to manage parameter profiles</div>
            </div>
        );
    }

    if (loading) return <div style={{ padding: '2rem', color: 'var(--text-dim)', ...S.mono }}>Loading profiles…</div>;

    // ── Detail view ──────────────────────────────────────────────────────────

    if (detail) {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
                {status && <StatusMsg {...status} onClose={() => setStatus(null)} />}

                {/* Header */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                    <button onClick={() => setDetail(null)} style={S.btnGhost}>
                        <ChevronRight size={11} style={{ transform: 'rotate(180deg)' }} />
                        BACK
                    </button>
                    <div style={{ flex: 1 }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.9rem', color: 'var(--cyan)' }}>
                            {detail.profile_name}
                        </span>
                        {detail.is_default && (
                            <span style={{ marginLeft: '0.6rem', ...S.mono, fontSize: '0.58rem', color: 'var(--cyan)', border: '1px solid var(--cyan)', padding: '0.1rem 0.3rem' }}>
                                DEFAULT
                            </span>
                        )}
                    </div>
                    {!detail.is_default && (
                        <button onClick={() => activate(detail.id)} style={S.btnGhost} title="Set as default profile for this module">
                            <Star size={11} />
                            SET DEFAULT
                        </button>
                    )}
                    <button onClick={() => del(detail.id, detail.profile_name)} style={S.btnDanger}>
                        <Trash2 size={11} />
                        DELETE
                    </button>
                </div>

                {detail.description && (
                    <div style={{ ...S.mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>{detail.description}</div>
                )}
                <div style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                    {detail.value_count} values saved ·{' '}
                    created {detail.created_at ? new Date(detail.created_at).toLocaleDateString() : '—'}
                    {detail.updated_at && ` · updated ${new Date(detail.updated_at).toLocaleDateString()}`}
                </div>

                {detailLoading && <div style={{ padding: '1rem', color: 'var(--text-dim)', ...S.mono }}>Loading values…</div>}

                {schema.length > 0 && (
                    <ProfileValuesEditor
                        module={module}
                        profileId={detail.id}
                        schema={schema}
                        currentValues={detail.values}
                        onSaved={() => openDetail(detail.id)}
                    />
                )}
            </div>
        );
    }

    // ── List view ────────────────────────────────────────────────────────────

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            {status && <StatusMsg {...status} onClose={() => setStatus(null)} />}

            {/* Toolbar */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <span style={{ ...S.mono, fontSize: '0.7rem', color: 'var(--text-dim)', flex: 1 }}>
                    {profiles.length} profile{profiles.length !== 1 ? 's' : ''} for {MODULE_LABELS[module]}
                </span>
                <button onClick={() => setCreating(c => !c)} style={S.btn}>
                    <Plus size={12} />
                    NEW PROFILE
                </button>
            </div>

            {/* Create form */}
            {creating && (
                <div style={{ ...S.panel, borderLeft: '3px solid var(--cyan)' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.68rem', color: 'var(--cyan)', letterSpacing: '0.1em', marginBottom: '0.75rem' }}>
                        CREATE NEW PROFILE
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        <div>
                            <label style={S.label}>Profile Name *</label>
                            <input
                                value={newName}
                                onChange={e => setNewName(e.target.value)}
                                placeholder="e.g. Oncology Screen"
                                style={S.input}
                                onKeyDown={e => e.key === 'Enter' && create()}
                            />
                        </div>
                        <div>
                            <label style={S.label}>Description (optional)</label>
                            <input
                                value={newDesc}
                                onChange={e => setNewDesc(e.target.value)}
                                placeholder="Brief description"
                                style={S.input}
                            />
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end', marginTop: '0.25rem' }}>
                            <button onClick={() => { setCreating(false); setNewName(''); setNewDesc(''); }} style={S.btnGhost}>
                                <X size={11} /> CANCEL
                            </button>
                            <button onClick={create} disabled={submitting || !newName.trim()} style={S.btn}>
                                {submitting
                                    ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} />
                                    : <CheckCircle size={11} />
                                }
                                CREATE
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Empty state */}
            {profiles.length === 0 && !creating && (
                <div style={{ padding: '2.5rem', textAlign: 'center', color: 'var(--text-dim)', ...S.mono, border: '1px dashed var(--border)' }}>
                    No profiles yet for {MODULE_LABELS[module]}. Create one to customise parameters.
                </div>
            )}

            {/* Profile cards */}
            {profiles.map(p => (
                <div
                    key={p.id}
                    style={{
                        ...S.panel,
                        borderLeft: `3px solid ${p.is_default ? 'var(--cyan)' : 'var(--border)'}`,
                        cursor: 'pointer',
                    }}
                    onClick={() => openDetail(p.id)}
                >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                        <div style={{ flex: 1, minWidth: 0 }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                                <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.82rem', color: p.is_default ? 'var(--cyan)' : 'var(--text)' }}>
                                    {p.profile_name}
                                </span>
                                {p.is_default && (
                                    <span style={{ ...S.mono, fontSize: '0.56rem', color: 'var(--cyan)', border: '1px solid var(--cyan)', padding: '0.1rem 0.3rem' }}>
                                        DEFAULT
                                    </span>
                                )}
                            </div>
                            {p.description && (
                                <div style={{ ...S.mono, fontSize: '0.68rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>{p.description}</div>
                            )}
                            <div style={{ ...S.mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                                {p.updated_at
                                    ? `Updated ${new Date(p.updated_at).toLocaleDateString()}`
                                    : `Created ${p.created_at ? new Date(p.created_at).toLocaleDateString() : '—'}`
                                }
                            </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexShrink: 0 }}>
                            {!p.is_default && (
                                <button
                                    onClick={e => { e.stopPropagation(); activate(p.id); }}
                                    style={S.btnGhost}
                                    title="Set as default"
                                >
                                    <Star size={11} />
                                </button>
                            )}
                            <button
                                onClick={e => { e.stopPropagation(); del(p.id, p.profile_name); }}
                                style={{ ...S.btnGhost, color: 'var(--red)', borderColor: 'transparent' }}
                                title="Delete profile"
                            >
                                <Trash2 size={11} />
                            </button>
                            <ChevronRight size={12} style={{ color: 'var(--text-dim)' }} />
                        </div>
                    </div>
                </div>
            ))}
        </div>
    );
}

// ─── Platform Defaults Tab ────────────────────────────────────────────────────

function PlatformDefaultsTab({ module, schema }: { module: string; schema: ParamSchema[] }) {
    const [overrides, setOverrides] = useState<PlatformDefault[]>([]);
    const [loading, setLoading]     = useState(false);
    const [draft, setDraft]         = useState<Record<string, string>>({});
    const [saving, setSaving]       = useState(false);
    const [resetting, setResetting] = useState(false);
    const [status, setStatus]       = useState<{ ok: boolean; msg: string } | null>(null);

    const load = useCallback(() => {
        setLoading(true);
        apiFetch<{ module: string; platform_overrides: PlatformDefault[]; override_count: number }>(
            `/module-config/platform-defaults/${module}`
        )
            .then(d => {
                setOverrides(d.platform_overrides);
                const d2: Record<string, string> = {};
                for (const ov of d.platform_overrides) d2[ov.param_key] = String(ov.value);
                setDraft(d2);
            })
            .catch(e => setStatus({ ok: false, msg: (e as Error).message }))
            .finally(() => setLoading(false));
    }, [module]);

    useEffect(() => { load(); }, [load]);

    const setField = (key: string, val: string) => setDraft(d => ({ ...d, [key]: val }));

    const editable = schema.filter(p => !p.is_fixed);

    const save = async () => {
        setSaving(true);
        setStatus(null);
        const values: Record<string, unknown> = {};
        for (const p of editable) {
            const raw = draft[p.param_key];
            if (raw === undefined || raw === '') continue;
            if (p.data_type === 'float') {
                const n = parseFloat(raw);
                if (!isNaN(n)) values[p.param_key] = n;
            } else if (p.data_type === 'int') {
                const n = parseInt(raw, 10);
                if (!isNaN(n)) values[p.param_key] = n;
            } else if (p.data_type === 'bool') {
                values[p.param_key] = raw === 'true';
            } else {
                values[p.param_key] = raw;
            }
        }
        if (Object.keys(values).length === 0) {
            setStatus({ ok: false, msg: 'No values to save.' });
            setSaving(false);
            return;
        }
        try {
            const r = await apiFetch<{ updated: number }>(`/module-config/platform-defaults/${module}`, {
                method: 'PUT',
                body: JSON.stringify({ values }),
            });
            setStatus({ ok: true, msg: `Saved ${r.updated} platform default(s)` });
            load();
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        } finally {
            setSaving(false);
        }
    };

    const reset = async () => {
        if (!window.confirm(`Reset ALL platform defaults for ${module.toUpperCase()}? This reverts to schema defaults for all users.`)) return;
        setResetting(true);
        try {
            const r = await apiFetch<{ removed_overrides: number }>(`/module-config/platform-defaults/${module}/reset`, { method: 'POST' });
            setStatus({ ok: true, msg: `Reset complete — ${r.removed_overrides} override(s) removed` });
            setDraft({});
            load();
        } catch (e: unknown) {
            setStatus({ ok: false, msg: (e as Error).message });
        } finally {
            setResetting(false);
        }
    };

    if (loading) return <div style={{ padding: '2rem', color: 'var(--text-dim)', ...S.mono }}>Loading platform defaults…</div>;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            {status && <StatusMsg {...status} onClose={() => setStatus(null)} />}

            {/* Info panel */}
            <div style={{ ...S.panel, borderLeft: '3px solid #f59e0b' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
                    <Settings size={13} style={{ color: '#f59e0b' }} />
                    <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '0.7rem', color: '#f59e0b', letterSpacing: '0.08em' }}>
                        PLATFORM DEFAULTS — ADMIN ONLY
                    </span>
                </div>
                <div style={{ ...S.mono, fontSize: '0.7rem', color: 'var(--text-dim)', lineHeight: 1.5 }}>
                    Override schema defaults for all users. Priority: <span style={{ color: 'var(--cyan)' }}>User Profile</span> &gt; <span style={{ color: '#f59e0b' }}>Platform Default</span> &gt; <span style={{ color: 'var(--text-dim)' }}>Schema Default</span>
                </div>
                <div style={{ ...S.mono, fontSize: '0.62rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                    {overrides.length} active override{overrides.length !== 1 ? 's' : ''} for {MODULE_LABELS[module]}
                </div>
            </div>

            {/* Param rows */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                {editable.map(p => {
                    const ov  = overrides.find(d => d.param_key === p.param_key);
                    const val = draft[p.param_key] ?? '';
                    return (
                        <div key={p.param_key} style={{ ...S.void, borderLeft: `2px solid ${ov ? '#f59e0b' : 'var(--border)'}` }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                                <span style={{ ...S.mono, fontSize: '0.72rem', fontWeight: 600, flex: 1 }}>
                                    {p.param_name}
                                    {p.unit && <span style={{ color: 'var(--text-dim)', fontWeight: 400, marginLeft: '0.35rem' }}>[{p.unit}]</span>}
                                </span>
                                {ov && (
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: '#f59e0b', border: '1px solid #f59e0b', padding: '0.1rem 0.3rem', letterSpacing: '0.06em' }}>
                                        OVERRIDDEN
                                    </span>
                                )}
                                <TierBadge tier={p.min_tier} />
                            </div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                                {p.data_type === 'bool' ? (
                                    <select
                                        value={val || String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '110px', flex: 'none' }}
                                    >
                                        <option value="true">true</option>
                                        <option value="false">false</option>
                                    </select>
                                ) : p.allowed_values ? (
                                    <select
                                        value={val || String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '200px', flex: 'none' }}
                                    >
                                        {p.allowed_values.map(av => <option key={av} value={av}>{av}</option>)}
                                    </select>
                                ) : (
                                    <input
                                        type="text"
                                        value={val}
                                        placeholder={String(p.default_value)}
                                        onChange={e => setField(p.param_key, e.target.value)}
                                        style={{ ...S.input, maxWidth: '200px', flex: 'none' }}
                                    />
                                )}
                                <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    schema: <span style={{ color: 'var(--cyan)' }}>{String(p.default_value)}</span>
                                </span>
                                {ov && (
                                    <span style={{ ...S.mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                        platform: <span style={{ color: '#f59e0b' }}>{String(ov.value)}</span>
                                    </span>
                                )}
                            </div>
                            {ov?.changed_by && (
                                <div style={{ ...S.mono, fontSize: '0.57rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>
                                    Set by {ov.changed_by}{ov.changed_at ? ` · ${new Date(ov.changed_at).toLocaleString()}` : ''}
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>

            {/* Action buttons */}
            <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end', paddingTop: '0.25rem' }}>
                <button onClick={reset} disabled={resetting} style={S.btnDanger}>
                    {resetting
                        ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} />
                        : <RefreshCw size={11} />
                    }
                    RESET TO SCHEMA
                </button>
                <button onClick={save} disabled={saving} style={S.btn}>
                    {saving
                        ? <Loader2 size={11} style={{ animation: 'spin 1s linear infinite' }} />
                        : <Save size={11} />
                    }
                    SAVE DEFAULTS
                </button>
            </div>
        </div>
    );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

type TabId = 'schema' | 'profiles' | 'platform';

export default function ModuleConfigPage() {
    const { user, isAuthenticated } = useAuth();
    const isAdmin = user?.role === 'admin';

    const [module, setModule] = useState<ModuleKey>('pharma');
    const [tab, setTab]       = useState<TabId>('schema');
    const [schema, setSchema] = useState<ParamSchema[]>([]);

    // Pre-load schema for the value-editor in ProfilesTab & PlatformDefaultsTab
    useEffect(() => {
        apiFetch<SchemaData>(`/module-config/schema/${module}`)
            .then(d => setSchema(d.params))
            .catch(() => setSchema([]));
    }, [module]);

    // Guard: non-admin cannot view platform tab
    useEffect(() => {
        if (tab === 'platform' && !isAdmin) setTab('schema');
    }, [isAdmin, tab]);

    const TABS: { id: TabId; label: string; adminOnly?: boolean }[] = [
        { id: 'schema',   label: 'Schema Browser' },
        { id: 'profiles', label: 'My Profiles' },
        ...(isAdmin ? [{ id: 'platform' as TabId, label: 'Platform Defaults', adminOnly: true }] : []),
    ];

    return (
        <div style={{ minHeight: '100vh', background: 'var(--bg-page)', padding: '1.5rem 2rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>

            {/* ── Page Header ── */}
            <div style={{ borderBottom: '1px solid var(--border)', paddingBottom: '1rem' }}>
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '1rem', flexWrap: 'wrap' }}>
                    <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.3rem' }}>
                            <SlidersHorizontal size={16} style={{ color: 'var(--cyan)' }} />
                            <h1 style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, fontSize: '1.05rem', color: 'var(--cyan)', letterSpacing: '0.06em', margin: 0, textShadow: 'var(--cyan-text-glow)' }}>
                                PARAMETER CONFIGURATION SYSTEM
                            </h1>
                        </div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', letterSpacing: '0.07em' }}>
                            3-TIER PRIORITY · USER PROFILE → PLATFORM DEFAULT → SCHEMA DEFAULT · ~160 PARAMS · 7 MODULES
                        </div>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem', flexShrink: 0, flexWrap: 'wrap' }}>
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.35rem 0.75rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                            <Lock size={9} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>SCHEMA-VALIDATED</span>
                        </div>
                        <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.35rem 0.75rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                            <Zap size={9} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>TIER-ENFORCED</span>
                        </div>
                        {isAuthenticated && (
                            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.35rem 0.75rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
                                <CheckCircle size={9} style={{ color: 'var(--mint)' }} />
                                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.08em' }}>
                                    {isAdmin ? 'ADMIN' : 'SIGNED IN'}
                                </span>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* ── Module Selector ── */}
            <div style={{ display: 'flex', gap: '0.25rem', flexWrap: 'wrap' }}>
                {MODULES.map(m => (
                    <button
                        key={m}
                        onClick={() => setModule(m)}
                        style={{
                            background: m === module ? 'var(--cyan)' : 'var(--bg-panel)',
                            color: m === module ? '#000' : 'var(--text-dim)',
                            border: `1px solid ${m === module ? 'var(--cyan)' : 'var(--border)'}`,
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.68rem',
                            fontWeight: m === module ? 700 : 400,
                            letterSpacing: '0.08em',
                            padding: '0.35rem 0.875rem',
                            cursor: 'pointer',
                            transition: 'all 0.15s',
                        }}
                    >
                        {MODULE_LABELS[m]}
                    </button>
                ))}
            </div>

            {/* ── Sub-tabs ── */}
            <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
                {TABS.map(t => (
                    <button
                        key={t.id}
                        onClick={() => setTab(t.id)}
                        style={{
                            background: 'none',
                            border: 'none',
                            borderBottom: `2px solid ${t.id === tab ? 'var(--cyan)' : 'transparent'}`,
                            color: t.id === tab ? 'var(--cyan)' : 'var(--text-dim)',
                            fontFamily: 'var(--font-mono)',
                            fontSize: '0.72rem',
                            fontWeight: t.id === tab ? 700 : 400,
                            letterSpacing: '0.07em',
                            padding: '0.5rem 1.25rem 0.65rem',
                            cursor: 'pointer',
                            transition: 'color 0.15s',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.5rem',
                        }}
                    >
                        {t.label}
                        {t.adminOnly && (
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: '#f59e0b', letterSpacing: '0.1em' }}>
                                ADMIN
                            </span>
                        )}
                    </button>
                ))}
            </div>

            {/* ── Tab Content ── */}
            <div style={{ flex: 1 }}>
                {tab === 'schema'   && <SchemaTab            key={`schema-${module}`}   module={module} />}
                {tab === 'profiles' && <ProfilesTab          key={`profiles-${module}`} module={module} schema={schema} />}
                {tab === 'platform' && isAdmin && <PlatformDefaultsTab key={`platform-${module}`} module={module} schema={schema} />}
            </div>
        </div>
    );
}
