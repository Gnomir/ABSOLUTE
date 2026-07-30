'use client';

import { useAuth } from '@/lib/context/auth-context';
import apiClient from '@/lib/api-client';
import { useEffect, useState, useCallback } from 'react';
import {
    AlertTriangle,
    CheckCircle,
    ChevronDown,
    ChevronUp,
    ChevronLeft,
    ChevronRight,
    DollarSign,
    Download,
    Loader2,
    Plus,
    RefreshCw,
    Search,
    Star,
    Store,
    Trash2,
    XCircle,
} from 'lucide-react';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Solution {
    solution_id: string;
    name: string;
    tagline: string;
    description: string;
    category: string;
    status: string;
    pricing_model: string;
    price_usd: number;
    sdk_languages: string[];
    tags: string[];
    install_count: number;
    revenue_generated_usd: number;
    partner_id: string;
    created_at: string;
    demo_url?: string | null;
    repo_url?: string | null;
}

interface PartnerStats {
    partner_id: string;
    total_solutions: number;
    approved_solutions: number;
    total_installs: number;
    total_revenue_usd: number;
    partner_earned_usd: number;
    platform_earned_usd: number;
    paid_out_usd: number;
    pending_payout_usd: number;
    pending_payout_requests: number;
    revenue_share_pct: number;
    payout_threshold_usd: number;
    can_request_payout: boolean;
}

interface MarketplaceStats {
    approved_solutions: number;
    featured_solutions: number;
    total_installs: number;
    partner_earned_usd: number;
    payout_requests_pending: number;
}

interface SubmitForm {
    name: string;
    tagline: string;
    description: string;
    category: string;
    sdk_languages: string;
    pricing_model: string;
    price_usd: string;
    demo_url: string;
    repo_url: string;
    tags: string;
}

// ── Pure helpers (exported for unit tests) ────────────────────────────────────

export function statusColor(s: string): string {
    if (s === 'featured') return 'var(--amber)';
    if (s === 'approved') return 'var(--mint)';
    if (s === 'pending_review') return 'var(--cyan)';
    if (s === 'rejected') return 'var(--red)';
    return 'var(--text-dim)';
}

export function statusBadgeText(s: string): string {
    if (s === 'pending_review') return 'PENDING REVIEW';
    return s.toUpperCase();
}

export function pricingLabel(pm: string, price: number): string {
    if (pm === 'free') return 'FREE';
    if (pm === 'subscription') return `$${price.toFixed(2)}/mo`;
    if (pm === 'one_time') return `$${price.toFixed(2)}`;
    if (pm === 'usage_based') return `$${price.toFixed(3)}/call`;
    return `$${price.toFixed(2)}`;
}

export function fmt(n: number, digits = 2): string {
    return n.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function revenueShare(totalRevenue: number, partnerPct: number): { partner: number; platform: number } {
    const partnerCents = Math.round(totalRevenue * partnerPct);
    const totalCents = Math.round(totalRevenue * 100);
    const partner = partnerCents / 100;
    const platform = (totalCents - partnerCents) / 100;
    return { partner, platform };
}

export function canRequestPayout(pendingUsd: number, thresholdUsd: number): boolean {
    return pendingUsd >= thresholdUsd;
}

export function remainingToThreshold(pendingUsd: number, thresholdUsd: number): number {
    return Math.max(0, thresholdUsd - pendingUsd);
}

export function paginationState(offset: number, limit: number, total: number) {
    const page = limit > 0 ? Math.floor(offset / limit) + 1 : 1;
    const totalPages = limit > 0 ? Math.ceil(total / limit) : 1;
    return {
        page,
        totalPages,
        canPrev: offset > 0,
        canNext: offset + limit < total,
        showing: Math.min(limit, total - offset),
    };
}

export const AUTO_APPROVE_THRESHOLD = 80;

export function qualityColor(score: number): string {
    if (score >= 80) return 'var(--mint)';
    if (score >= 60) return 'var(--cyan)';
    if (score >= 40) return 'var(--amber)';
    return 'var(--red)';
}

export function qualityTierLabel(score: number): string {
    if (score >= 80) return 'EXCELLENT';
    if (score >= 60) return 'GOOD';
    if (score >= 40) return 'FAIR';
    return 'NEEDS WORK';
}

export function qualityAutoApproveText(score: number): string {
    if (score >= AUTO_APPROVE_THRESHOLD) {
        return `Score ${score}/100 — will be auto-approved instantly`;
    }
    const gap = AUTO_APPROVE_THRESHOLD - score;
    return `Score ${score}/100 — need ${gap} more points for auto-approval`;
}

export function qualityBreakdownTotal(breakdown: Record<string, number>): number {
    return Object.values(breakdown).reduce((a, b) => a + b, 0);
}

export function qualityProgressWidth(score: number): number {
    return Math.min(100, Math.max(0, score));
}

export function qualitySuggestionsText(suggestions: string[]): string {
    if (suggestions.length === 0) return 'Perfect listing — no improvements needed.';
    return `${suggestions.length} suggestion${suggestions.length > 1 ? 's' : ''} to improve your score.`;
}

// ── Style helpers ─────────────────────────────────────────────────────────────

const mono: React.CSSProperties = { fontFamily: 'var(--font-mono)' };
const panel: React.CSSProperties = { background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem 1.125rem' };

const CATEGORIES = ['pharma','logistics','finance','defense','energy','government','research','education','other'];
const PRICING_MODELS = ['free','one_time','subscription','usage_based'];
const SDK_LANGS = ['python','javascript','typescript','go','java','kotlin','rust','r','julia','cpp','csharp','swift','dart','scala','php','ruby','matlab','bash','lua','other'];

// ── Sub-components ────────────────────────────────────────────────────────────

function ErrorBanner({ msg }: { msg: string }) {
    return (
        <div style={{ ...panel, display: 'flex', alignItems: 'center', gap: '0.5rem', borderLeft: '3px solid var(--red)' }}>
            <AlertTriangle size={13} style={{ color: 'var(--red)', flexShrink: 0 }} />
            <span style={{ ...mono, fontSize: '0.68rem', color: 'var(--red)' }}>{msg}</span>
        </div>
    );
}

function SolutionCard({ sol, onInstall, myId }: { sol: Solution; onInstall?: (id: string) => void; myId?: string }) {
    const [expanded, setExpanded] = useState(false);
    const [installing, setInstalling] = useState(false);
    const isOwn = !!myId && sol.partner_id === myId;
    const color = statusColor(sol.status);

    const handleInstall = async () => {
        if (!onInstall) return;
        setInstalling(true);
        try { await onInstall(sol.solution_id); } finally { setInstalling(false); }
    };

    return (
        <div style={{ ...panel, borderLeft: `3px solid ${color}`, display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem', flexWrap: 'wrap' }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.25rem' }}>
                        <span style={{ ...mono, fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-primary)' }}>{sol.name}</span>
                        <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: `${color}18`, color, border: `1px solid ${color}`, letterSpacing: '0.1em' }}>
                            {statusBadgeText(sol.status)}
                        </span>
                        <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', border: '1px solid var(--border)' }}>
                            {sol.category.toUpperCase()}
                        </span>
                        {(sol as any).quality_score !== undefined && (
                            <span title={qualityAutoApproveText((sol as any).quality_score)} style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: `${qualityColor((sol as any).quality_score)}18`, color: qualityColor((sol as any).quality_score), border: `1px solid ${qualityColor((sol as any).quality_score)}`, letterSpacing: '0.08em', cursor: 'help' }}>
                                Q:{(sol as any).quality_score}
                            </span>
                        )}
                        {sol.status === 'featured' && <Star size={11} style={{ color: 'var(--amber)' }} />}
                    </div>
                    <div style={{ ...mono, fontSize: '0.68rem', color: 'var(--text-secondary)', marginBottom: '0.35rem' }}>{sol.tagline}</div>
                    <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)' }}>{pricingLabel(sol.pricing_model, sol.price_usd)}</span>
                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                            <Download size={9} style={{ verticalAlign: 'middle', marginRight: '0.2rem' }} />{sol.install_count.toLocaleString()} installs
                        </span>
                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{sol.sdk_languages.join(', ')}</span>
                    </div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexShrink: 0 }}>
                    <button onClick={() => setExpanded(v => !v)} style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.3rem 0.5rem', cursor: 'pointer' }}>
                        {expanded ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
                    </button>
                    {onInstall && !isOwn && (
                        <button onClick={handleInstall} disabled={installing} style={{ ...mono, fontSize: '0.65rem', padding: '0.35rem 0.9rem', background: 'rgba(0,212,255,0.1)', border: '1px solid var(--cyan)', color: 'var(--cyan)', cursor: 'pointer', letterSpacing: '0.08em' }}>
                            {installing ? '...' : 'INSTALL'}
                        </button>
                    )}
                </div>
            </div>
            {expanded && (
                <div style={{ borderTop: '1px solid var(--border)', paddingTop: '0.75rem', display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>{sol.description}</div>
                    {sol.tags.length > 0 && (
                        <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                            {sol.tags.map(t => (
                                <span key={t} style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: 'var(--bg-elevated)', color: 'var(--text-dim)', border: '1px solid var(--border)' }}>#{t}</span>
                            ))}
                        </div>
                    )}
                    <div style={{ display: 'flex', gap: '1rem' }}>
                        {sol.demo_url && <a href={sol.demo_url} target="_blank" rel="noreferrer" style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)' }}>DEMO ↗</a>}
                        {sol.repo_url && <a href={sol.repo_url} target="_blank" rel="noreferrer" style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)' }}>REPO ↗</a>}
                    </div>
                </div>
            )}
        </div>
    );
}

// ── Main page ─────────────────────────────────────────────────────────────────

type Tab = 'catalog' | 'listings' | 'revenue' | 'admin';
const PAGE_SIZE = 10;

export default function MarketplacePage() {
    const { user } = useAuth();
    const isAdmin = user?.role === 'admin';
    const userId = user?.user_id || user?.email || '';

    const [tab, setTab] = useState<Tab>('catalog');

    // ── Catalog ────────────────────────────────────────────────────────────────
    const [solutions, setSolutions] = useState<Solution[]>([]);
    const [mktStats, setMktStats] = useState<MarketplaceStats | null>(null);
    const [catFilter, setCatFilter] = useState('');
    const [langFilter, setLangFilter] = useState('');
    const [nameSearch, setNameSearch] = useState('');
    const [sortBy, setSortBy] = useState('install_count');
    const [offset, setOffset] = useState(0);
    const [totalCount, setTotalCount] = useState(0);
    const [catalogLoading, setCatalogLoading] = useState(false);
    const [catalogError, setCatalogError] = useState('');

    const loadCatalog = useCallback(async (off = offset) => {
        setCatalogLoading(true);
        setCatalogError('');
        try {
            const params: Record<string, string | number> = { sort_by: sortBy, limit: PAGE_SIZE, offset: off };
            if (catFilter) params.category = catFilter;
            if (langFilter) params.sdk_language = langFilter;
            if (nameSearch.trim()) params.name_search = nameSearch.trim();
            const [cat, stats] = await Promise.allSettled([
                apiClient.get('/aqoe-marketplace/solutions', { params }),
                apiClient.get('/aqoe-marketplace/stats'),
            ]);
            if (cat.status === 'fulfilled') {
                setSolutions(cat.value.data.solutions ?? []);
                setTotalCount(cat.value.data.total ?? 0);
            }
            if (stats.status === 'fulfilled') setMktStats(stats.value.data);
        } catch (e: any) {
            setCatalogError(e?.response?.data?.detail?.message || e?.message || 'Failed to load catalog');
        } finally {
            setCatalogLoading(false);
        }
    }, [catFilter, langFilter, nameSearch, sortBy, offset]);

    useEffect(() => {
        if (tab === 'catalog') loadCatalog(offset);
    }, [tab, catFilter, langFilter, sortBy]); // eslint-disable-line

    const handleSearch = () => { setOffset(0); loadCatalog(0); };

    const handleInstall = async (solId: string) => {
        await apiClient.post(`/aqoe-marketplace/solutions/${solId}/install`, { amount_usd: 0.0 });
        loadCatalog(offset);
    };

    const pgState = paginationState(offset, PAGE_SIZE, totalCount);

    // ── My Listings ────────────────────────────────────────────────────────────
    const [myListings, setMyListings] = useState<Solution[]>([]);
    const [listingsLoading, setListingsLoading] = useState(false);
    const [listingsError, setListingsError] = useState('');
    const [submitForm, setSubmitForm] = useState<SubmitForm>({
        name: '', tagline: '', description: '', category: 'pharma',
        sdk_languages: 'python', pricing_model: 'free', price_usd: '0',
        demo_url: '', repo_url: '', tags: '',
    });
    const [submitLoading, setSubmitLoading] = useState(false);
    const [submitMsg, setSubmitMsg] = useState('');
    const [showForm, setShowForm] = useState(false);
    const [qualityPreview, setQualityPreview] = useState<null | { total_score: number; quality_tier: string; breakdown: Record<string, number>; suggestions: string[]; auto_approved: boolean }>(null);
    const [qualityLoading, setQualityLoading] = useState(false);

    const loadMyListings = useCallback(async () => {
        setListingsLoading(true);
        setListingsError('');
        try {
            const res = await apiClient.get('/aqoe-marketplace/partners/solutions');
            setMyListings(res.data.solutions ?? []);
        } catch (e: any) {
            setListingsError(e?.response?.data?.detail || 'Failed to load your listings');
        } finally {
            setListingsLoading(false);
        }
    }, []);

    useEffect(() => { if (tab === 'listings') loadMyListings(); }, [tab, loadMyListings]);

    const previewQuality = useCallback(async () => {
        if (!submitForm.name || !submitForm.tagline || !submitForm.description) return;
        setQualityLoading(true);
        try {
            const body = {
                name: submitForm.name,
                tagline: submitForm.tagline,
                description: submitForm.description,
                category: submitForm.category,
                sdk_languages: submitForm.sdk_languages.split(',').map(s => s.trim()).filter(Boolean),
                pricing_model: submitForm.pricing_model,
                price_usd: parseFloat(submitForm.price_usd) || 0,
                demo_url: submitForm.demo_url || null,
                repo_url: submitForm.repo_url || null,
                tags: submitForm.tags.split(',').map(s => s.trim()).filter(Boolean),
            };
            const res = await apiClient.post('/aqoe-marketplace/solutions/score', body);
            setQualityPreview(res.data);
        } catch { /* silent */ } finally {
            setQualityLoading(false);
        }
    }, [submitForm]);

    const handleSubmit = async () => {
        setSubmitLoading(true);
        setSubmitMsg('');
        try {
            const body = {
                name: submitForm.name,
                tagline: submitForm.tagline,
                description: submitForm.description,
                category: submitForm.category,
                sdk_languages: submitForm.sdk_languages.split(',').map(s => s.trim()).filter(Boolean),
                pricing_model: submitForm.pricing_model,
                price_usd: parseFloat(submitForm.price_usd) || 0,
                demo_url: submitForm.demo_url || null,
                repo_url: submitForm.repo_url || null,
                tags: submitForm.tags.split(',').map(s => s.trim()).filter(Boolean),
            };
            const res = await apiClient.post('/aqoe-marketplace/solutions', body);
            const autoMsg = res.data.auto_approved ? ' — auto-approved, live now!' : ' — pending admin review';
            setSubmitMsg(`✓ Listing submitted (Q:${res.data.quality_score}/100)${autoMsg}`);
            setShowForm(false);
            setSubmitForm({ name:'', tagline:'', description:'', category:'pharma', sdk_languages:'python', pricing_model:'free', price_usd:'0', demo_url:'', repo_url:'', tags:'' });
            loadMyListings();
        } catch (e: any) {
            const detail = e?.response?.data?.detail;
            const msg = typeof detail === 'string' ? detail : detail?.msg || detail?.message || 'Submit failed';
            setSubmitMsg('✗ ' + msg);
        } finally {
            setSubmitLoading(false);
        }
    };

    const handleWithdraw = async (solId: string, status: string) => {
        if (status === 'featured') {
            alert('Featured solutions cannot be withdrawn. Contact admin to remove from featured first.');
            return;
        }
        if (!confirm('Withdraw this listing? This cannot be undone.')) return;
        try {
            await apiClient.delete(`/aqoe-marketplace/solutions/${solId}`);
            loadMyListings();
        } catch (e: any) {
            const detail = e?.response?.data?.detail;
            alert(typeof detail === 'object' ? detail?.message || JSON.stringify(detail) : detail || 'Withdraw failed');
        }
    };

    // ── Revenue ────────────────────────────────────────────────────────────────
    const [partnerStats, setPartnerStats] = useState<PartnerStats | null>(null);
    const [revenueLoading, setRevenueLoading] = useState(false);
    const [revenueError, setRevenueError] = useState('');
    const [payoutMethod, setPayoutMethod] = useState('stripe');
    const [payoutLoading, setPayoutLoading] = useState(false);
    const [payoutMsg, setPayoutMsg] = useState('');

    const loadRevenue = useCallback(async () => {
        setRevenueLoading(true);
        setRevenueError('');
        try {
            const res = await apiClient.get('/aqoe-marketplace/partners/dashboard');
            setPartnerStats(res.data);
        } catch (e: any) {
            setRevenueError(e?.response?.data?.detail || 'Failed to load revenue data');
        } finally {
            setRevenueLoading(false);
        }
    }, []);

    useEffect(() => { if (tab === 'revenue') loadRevenue(); }, [tab, loadRevenue]);

    const handlePayout = async () => {
        setPayoutLoading(true);
        setPayoutMsg('');
        try {
            await apiClient.post('/aqoe-marketplace/partners/payout', { payout_method: payoutMethod });
            setPayoutMsg('✓ Payout request submitted — processing takes 3–5 business days');
            loadRevenue();
        } catch (e: any) {
            const detail = e?.response?.data?.detail;
            setPayoutMsg('✗ ' + (typeof detail === 'object' ? detail?.message || JSON.stringify(detail) : detail || 'Payout failed'));
        } finally {
            setPayoutLoading(false);
        }
    };

    // ── Admin ──────────────────────────────────────────────────────────────────
    const [pending, setPending] = useState<Solution[]>([]);
    const [adminLoading, setAdminLoading] = useState(false);
    const [adminError, setAdminError] = useState('');
    const [reviewMsg, setReviewMsg] = useState('');

    const loadPending = useCallback(async () => {
        setAdminLoading(true);
        setAdminError('');
        try {
            const res = await apiClient.get('/aqoe-marketplace/admin/pending');
            setPending(res.data.solutions ?? []);
        } catch (e: any) {
            setAdminError(e?.response?.data?.detail?.error || 'Failed to load pending queue');
        } finally {
            setAdminLoading(false);
        }
    }, []);

    useEffect(() => { if (tab === 'admin') loadPending(); }, [tab, loadPending]);

    const handleReview = async (solId: string, decision: string) => {
        setReviewMsg('');
        try {
            await apiClient.post(`/aqoe-marketplace/admin/review/${solId}`, { decision });
            setReviewMsg(`✓ ${decision.toUpperCase()} applied to ${solId}`);
            loadPending();
        } catch (e: any) {
            setReviewMsg('✗ ' + (e?.response?.data?.detail || 'Review failed'));
        }
    };

    // ── UI helpers ─────────────────────────────────────────────────────────────

    const tabs: { id: Tab; label: string; tag: string }[] = [
        { id: 'catalog',  label: 'CATALOG',      tag: 'PUB' },
        { id: 'listings', label: 'MY LISTINGS',   tag: 'DEV' },
        { id: 'revenue',  label: 'REVENUE',       tag: '$$$' },
        ...(isAdmin ? [{ id: 'admin' as Tab, label: 'ADMIN REVIEW', tag: 'ADM' }] : []),
    ];

    const tabBtn = (id: Tab): React.CSSProperties => ({
        ...mono, fontSize: '0.68rem', padding: '0.35rem 0.85rem',
        border: '1px solid', cursor: 'pointer', letterSpacing: '0.08em',
        background: tab === id ? 'rgba(0,212,255,0.1)' : 'transparent',
        borderColor: tab === id ? 'var(--cyan)' : 'var(--border)',
        color: tab === id ? 'var(--cyan)' : 'var(--text-dim)',
        transition: 'all 0.15s',
    });

    const inputStyle: React.CSSProperties = {
        ...mono, fontSize: '0.7rem', padding: '0.4rem 0.6rem',
        background: 'var(--bg-elevated)', border: '1px solid var(--border)',
        color: 'var(--text-primary)', outline: 'none', width: '100%',
    };

    // ── Render ─────────────────────────────────────────────────────────────────

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>

            {/* Header */}
            <div style={{ ...panel, borderLeft: '3px solid var(--cyan)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <Store size={14} style={{ color: 'var(--cyan)' }} />
                    <span style={{ ...mono, fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>AQOE MARKETPLACE</span>
                </div>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.05em', marginTop: '0.2rem' }}>
                    PARTNER SOLUTIONS · 70% REVENUE SHARE · ADMIN REVIEW
                </div>
                {mktStats && (
                    <div style={{ display: 'flex', gap: '1.5rem', marginTop: '0.75rem', flexWrap: 'wrap' }}>
                        {([
                            ['SOLUTIONS', mktStats.approved_solutions],
                            ['FEATURED',  mktStats.featured_solutions],
                            ['INSTALLS',  mktStats.total_installs],
                            ['PARTNER REVENUE', `$${fmt(mktStats.partner_earned_usd)}`],
                        ] as [string, string | number][]).map(([label, val]) => (
                            <div key={label}>
                                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.12em' }}>{label}</div>
                                <div style={{ ...mono, fontSize: '1rem', fontWeight: 700, color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)' }}>{val}</div>
                            </div>
                        ))}
                    </div>
                )}
            </div>

            {/* Tabs */}
            <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                {tabs.map(t => (
                    <button key={t.id} onClick={() => setTab(t.id)} style={tabBtn(t.id)}>
                        {t.label} <span style={{ fontSize: '0.5rem', opacity: 0.6, marginLeft: '0.3rem' }}>{t.tag}</span>
                    </button>
                ))}
            </div>

            {/* ── CATALOG ── */}
            {tab === 'catalog' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {/* Filters row */}
                    <div style={{ ...panel, display: 'flex', gap: '0.6rem', flexWrap: 'wrap', alignItems: 'center' }}>
                        {/* Name search */}
                        <div style={{ flex: '1 1 160px', display: 'flex', gap: '0.35rem' }}>
                            <input
                                value={nameSearch} onChange={e => setNameSearch(e.target.value)}
                                onKeyDown={e => e.key === 'Enter' && handleSearch()}
                                placeholder="Search name or tagline…"
                                style={{ ...inputStyle, flex: 1 }}
                            />
                            <button onClick={handleSearch} style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0 0.6rem', cursor: 'pointer' }}>
                                <Search size={11} />
                            </button>
                        </div>
                        <select value={catFilter} onChange={e => { setCatFilter(e.target.value); setOffset(0); }} style={{ ...inputStyle, flex: '0 1 auto' }}>
                            <option value=''>All categories</option>
                            {CATEGORIES.map(c => <option key={c} value={c}>{c}</option>)}
                        </select>
                        <select value={langFilter} onChange={e => { setLangFilter(e.target.value); setOffset(0); }} style={{ ...inputStyle, flex: '0 1 auto' }}>
                            <option value=''>All SDKs</option>
                            {SDK_LANGS.map(l => <option key={l} value={l}>{l}</option>)}
                        </select>
                        <select value={sortBy} onChange={e => { setSortBy(e.target.value); setOffset(0); }} style={{ ...inputStyle, flex: '0 1 auto' }}>
                            <option value='install_count'>Most installed</option>
                            <option value='newest'>Newest</option>
                            <option value='price_asc'>Price ↑</option>
                            <option value='name'>Name A-Z</option>
                        </select>
                        <button onClick={() => loadCatalog(offset)} style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.4rem 0.5rem', cursor: 'pointer' }}>
                            <RefreshCw size={11} />
                        </button>
                    </div>

                    {catalogError && <ErrorBanner msg={catalogError} />}

                    {catalogLoading ? (
                        <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
                            <Loader2 size={20} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                        </div>
                    ) : solutions.length === 0 ? (
                        <div style={{ ...panel, ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>
                            {nameSearch || catFilter || langFilter ? 'NO MATCHING SOLUTIONS' : 'NO APPROVED SOLUTIONS YET — BE THE FIRST TO PUBLISH'}
                        </div>
                    ) : (
                        <>
                            {solutions.map(s => (
                                <SolutionCard key={s.solution_id} sol={s} onInstall={handleInstall} myId={userId} />
                            ))}
                            {/* Pagination */}
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.25rem 0' }}>
                                <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                    Showing {pgState.showing} of {totalCount} &nbsp;·&nbsp; Page {pgState.page}/{pgState.totalPages}
                                </span>
                                <div style={{ display: 'flex', gap: '0.4rem' }}>
                                    <button
                                        onClick={() => { const o = Math.max(0, offset - PAGE_SIZE); setOffset(o); loadCatalog(o); }}
                                        disabled={!pgState.canPrev}
                                        style={{ background: 'transparent', border: '1px solid var(--border)', color: pgState.canPrev ? 'var(--text-dim)' : 'var(--border)', padding: '0.3rem 0.5rem', cursor: pgState.canPrev ? 'pointer' : 'not-allowed' }}
                                    >
                                        <ChevronLeft size={11} />
                                    </button>
                                    <button
                                        onClick={() => { const o = offset + PAGE_SIZE; setOffset(o); loadCatalog(o); }}
                                        disabled={!pgState.canNext}
                                        style={{ background: 'transparent', border: '1px solid var(--border)', color: pgState.canNext ? 'var(--text-dim)' : 'var(--border)', padding: '0.3rem 0.5rem', cursor: pgState.canNext ? 'pointer' : 'not-allowed' }}
                                    >
                                        <ChevronRight size={11} />
                                    </button>
                                </div>
                            </div>
                        </>
                    )}
                </div>
            )}

            {/* ── MY LISTINGS ── */}
            {tab === 'listings' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ ...panel, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-primary)' }}>MY SOLUTION LISTINGS</span>
                        <button onClick={() => setShowForm(v => !v)} style={{ ...mono, fontSize: '0.65rem', padding: '0.35rem 0.9rem', background: showForm ? 'rgba(0,212,255,0.1)' : 'transparent', border: '1px solid var(--cyan)', color: 'var(--cyan)', cursor: 'pointer', letterSpacing: '0.08em', display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                            <Plus size={11} /> NEW LISTING
                        </button>
                    </div>

                    {submitMsg && (
                        <div style={{ ...panel, ...mono, fontSize: '0.68rem', color: submitMsg.startsWith('✓') ? 'var(--mint)' : 'var(--red)' }}>
                            {submitMsg}
                        </div>
                    )}

                    {showForm && (
                        <div style={{ ...panel, display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                            <div style={{ ...mono, fontSize: '0.7rem', fontWeight: 700, color: 'var(--cyan)', letterSpacing: '0.08em' }}>SUBMIT NEW SOLUTION</div>
                            {([
                                ['Name', 'name', 'text', 'PharmaScreen Pro'],
                                ['Tagline (10–120 chars)', 'tagline', 'text', '1M compounds in <50ms with AQOE O(1) amplitude scan'],
                                ['Demo URL (optional)', 'demo_url', 'text', 'https://...'],
                                ['Repo URL (optional)', 'repo_url', 'text', 'https://github.com/...'],
                                ['Tags (comma-separated)', 'tags', 'text', 'drug-discovery, lipinski, admet'],
                                ['Price USD', 'price_usd', 'number', '0'],
                            ] as [string, keyof SubmitForm, string, string][]).map(([label, key, type, ph]) => (
                                <div key={key} style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                                    <label style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>{label.toUpperCase()}</label>
                                    <input type={type} placeholder={ph} value={submitForm[key]} onChange={e => setSubmitForm(f => ({ ...f, [key]: e.target.value }))} style={inputStyle} />
                                </div>
                            ))}
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                                <label style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>DESCRIPTION (30–2000 chars)</label>
                                <textarea value={submitForm.description} onChange={e => setSubmitForm(f => ({ ...f, description: e.target.value }))} placeholder='Describe what your solution does, which AQOE SDK it uses, and its benchmark results...' rows={4} style={{ ...inputStyle, resize: 'vertical' }} />
                            </div>
                            <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                                {(['CATEGORY', 'PRICING MODEL'] as const).map((label, i) => {
                                    const key = i === 0 ? 'category' : 'pricing_model';
                                    const opts = i === 0 ? CATEGORIES : PRICING_MODELS;
                                    return (
                                        <div key={key} style={{ flex: 1, minWidth: '140px', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                                            <label style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>{label}</label>
                                            <select value={submitForm[key as keyof SubmitForm]} onChange={e => setSubmitForm(f => ({ ...f, [key]: e.target.value }))} style={inputStyle}>
                                                {opts.map(o => <option key={o} value={o}>{o}</option>)}
                                            </select>
                                        </div>
                                    );
                                })}
                                <div style={{ flex: 1, minWidth: '180px', display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                                    <label style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>SDK LANGUAGES (comma-sep)</label>
                                    <input value={submitForm.sdk_languages} onChange={e => setSubmitForm(f => ({ ...f, sdk_languages: e.target.value }))} placeholder='python, go' style={inputStyle} />
                                </div>
                            </div>
                            {/* Quality preview panel */}
                            {qualityPreview && (
                                <div style={{ ...panel, borderLeft: `3px solid ${qualityColor(qualityPreview.total_score)}` }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.5rem' }}>
                                        <span style={{ ...mono, fontSize: '0.7rem', fontWeight: 700, color: qualityColor(qualityPreview.total_score) }}>
                                            Q:{qualityPreview.total_score}/100
                                        </span>
                                        <span style={{ ...mono, fontSize: '0.6rem', color: qualityColor(qualityPreview.total_score) }}>
                                            {qualityTierLabel(qualityPreview.total_score)}
                                        </span>
                                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                            {qualityPreview.auto_approved ? '→ AUTO-APPROVE' : `→ ADMIN REVIEW (need ${AUTO_APPROVE_THRESHOLD - qualityPreview.total_score} more)`}
                                        </span>
                                        <div style={{ flex: 1, height: '4px', background: 'var(--bg-elevated)', borderRadius: '2px', overflow: 'hidden' }}>
                                            <div style={{ height: '100%', width: `${qualityProgressWidth(qualityPreview.total_score)}%`, background: qualityColor(qualityPreview.total_score), transition: 'width 0.3s' }} />
                                        </div>
                                    </div>
                                    {qualityPreview.suggestions.length > 0 && (
                                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                                            {qualityPreview.suggestions.map((s, i) => (
                                                <div key={i} style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-secondary)' }}>• {s}</div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}
                            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                                <button onClick={handleSubmit} disabled={submitLoading} style={{ ...mono, fontSize: '0.68rem', padding: '0.4rem 1.1rem', background: 'rgba(0,212,255,0.12)', border: '1px solid var(--cyan)', color: 'var(--cyan)', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                    {submitLoading ? '...' : 'SUBMIT'}
                                </button>
                                <button onClick={previewQuality} disabled={qualityLoading} style={{ ...mono, fontSize: '0.65rem', padding: '0.4rem 0.9rem', background: 'transparent', border: '1px solid var(--amber)', color: 'var(--amber)', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                    {qualityLoading ? '...' : 'PREVIEW SCORE'}
                                </button>
                                <button onClick={() => { setShowForm(false); setQualityPreview(null); }} style={{ ...mono, fontSize: '0.65rem', padding: '0.4rem 0.8rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', cursor: 'pointer' }}>CANCEL</button>
                            </div>
                        </div>
                    )}

                    {listingsError && <ErrorBanner msg={listingsError} />}

                    {listingsLoading ? (
                        <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
                            <Loader2 size={20} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                        </div>
                    ) : myListings.length === 0 ? (
                        <div style={{ ...panel, ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>
                            NO LISTINGS YET — CLICK "NEW LISTING" TO SUBMIT YOUR FIRST SOLUTION
                        </div>
                    ) : (
                        myListings.map(sol => {
                            const color = statusColor(sol.status);
                            return (
                                <div key={sol.solution_id} style={{ ...panel, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', borderLeft: `3px solid ${color}` }}>
                                    <div>
                                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem' }}>
                                            <span style={{ ...mono, fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-primary)' }}>{sol.name}</span>
                                            <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.35rem', color, border: `1px solid ${color}`, background: `${color}18`, letterSpacing: '0.1em' }}>
                                                {statusBadgeText(sol.status)}
                                            </span>
                                        </div>
                                        <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '0.15rem' }}>{sol.tagline}</div>
                                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                            {sol.category.toUpperCase()} &nbsp;·&nbsp; {sol.sdk_languages.join(', ')} &nbsp;·&nbsp;
                                            <Download size={9} style={{ verticalAlign: 'middle' }} /> {sol.install_count.toLocaleString()} installs &nbsp;·&nbsp;
                                            Revenue: <span style={{ color: 'var(--mint)' }}>${fmt(sol.revenue_generated_usd ?? 0)}</span>
                                        </div>
                                    </div>
                                    <button
                                        onClick={() => handleWithdraw(sol.solution_id, sol.status)}
                                        title={sol.status === 'featured' ? 'Featured — contact admin to withdraw' : 'Withdraw listing'}
                                        style={{ background: 'transparent', border: `1px solid ${sol.status === 'featured' ? 'var(--border)' : 'var(--red)'}`, color: sol.status === 'featured' ? 'var(--border)' : 'var(--red)', padding: '0.3rem 0.5rem', cursor: sol.status === 'featured' ? 'not-allowed' : 'pointer', opacity: sol.status === 'featured' ? 0.5 : 1 }}
                                    >
                                        <Trash2 size={11} />
                                    </button>
                                </div>
                            );
                        })
                    )}
                </div>
            )}

            {/* ── REVENUE ── */}
            {tab === 'revenue' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {revenueError && <ErrorBanner msg={revenueError} />}
                    {revenueLoading ? (
                        <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
                            <Loader2 size={20} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                        </div>
                    ) : partnerStats ? (
                        <>
                            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem' }}>
                                {([
                                    ['TOTAL INSTALLS', partnerStats.total_installs.toLocaleString(), 'var(--cyan)'],
                                    ['PARTNER EARNED', `$${fmt(partnerStats.partner_earned_usd)}`, 'var(--mint)'],
                                    ['PAID OUT', `$${fmt(partnerStats.paid_out_usd)}`, 'var(--text-secondary)'],
                                    ['PENDING PAYOUT', `$${fmt(partnerStats.pending_payout_usd)}`, canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) ? 'var(--amber)' : 'var(--text-dim)'],
                                ] as [string, string, string][]).map(([label, val, color]) => (
                                    <div key={label} style={panel}>
                                        <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.3rem' }}>{label}</div>
                                        <div style={{ ...mono, fontSize: '1.1rem', fontWeight: 700, color }}>{val}</div>
                                    </div>
                                ))}
                            </div>
                            <div style={panel}>
                                <div style={{ ...mono, fontSize: '0.68rem', color: 'var(--text-primary)', marginBottom: '0.5rem' }}>REVENUE SPLIT</div>
                                <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
                                    {([
                                        ['PARTNER', `${partnerStats.revenue_share_pct}%`, 'var(--mint)'],
                                        ['PLATFORM', `${100 - partnerStats.revenue_share_pct}%`, 'var(--cyan)'],
                                        ['PAYOUT MIN', `$${fmt(partnerStats.payout_threshold_usd)}`, 'var(--text-secondary)'],
                                    ] as [string, string, string][]).map(([label, val, color]) => (
                                        <div key={label}>
                                            <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)' }}>{label}</div>
                                            <div style={{ ...mono, fontSize: '1.4rem', fontWeight: 700, color }}>{val}</div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                            <div style={panel}>
                                <div style={{ ...mono, fontSize: '0.68rem', color: 'var(--text-primary)', marginBottom: '0.65rem' }}>REQUEST PAYOUT</div>
                                {!canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) && (
                                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--amber)', marginBottom: '0.5rem' }}>
                                        ⚠ Below $50 threshold — earn ${fmt(remainingToThreshold(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd))} more to unlock
                                    </div>
                                )}
                                <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
                                    <select value={payoutMethod} onChange={e => setPayoutMethod(e.target.value)} style={{ ...inputStyle, width: 'auto' }}>
                                        <option value='stripe'>Stripe</option>
                                        <option value='bank'>Bank transfer</option>
                                        <option value='crypto'>Crypto</option>
                                    </select>
                                    <button
                                        onClick={handlePayout}
                                        disabled={payoutLoading || !canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd)}
                                        style={{ ...mono, fontSize: '0.68rem', padding: '0.4rem 1.1rem', background: canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) ? 'rgba(16,185,129,0.12)' : 'transparent', border: `1px solid ${canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) ? 'var(--mint)' : 'var(--border)'}`, color: canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) ? 'var(--mint)' : 'var(--text-dim)', cursor: canRequestPayout(partnerStats.pending_payout_usd, partnerStats.payout_threshold_usd) ? 'pointer' : 'not-allowed', letterSpacing: '0.08em', display: 'flex', alignItems: 'center', gap: '0.35rem' }}
                                    >
                                        <DollarSign size={11} />
                                        {payoutLoading ? '...' : `REQUEST $${fmt(partnerStats.pending_payout_usd)} PAYOUT`}
                                    </button>
                                </div>
                                {payoutMsg && (
                                    <div style={{ ...mono, fontSize: '0.65rem', color: payoutMsg.startsWith('✓') ? 'var(--mint)' : 'var(--red)', marginTop: '0.5rem' }}>
                                        {payoutMsg}
                                    </div>
                                )}
                            </div>
                        </>
                    ) : (
                        <div style={{ ...panel, ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>
                            NO REVENUE DATA — SUBMIT A LISTING AND RECORD INSTALL EVENTS FIRST
                        </div>
                    )}
                </div>
            )}

            {/* ── ADMIN REVIEW ── */}
            {tab === 'admin' && isAdmin && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    <div style={{ ...panel, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <div>
                            <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--red)', letterSpacing: '0.1em' }}>▲ ADMIN — PENDING REVIEW</div>
                            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                                {pending.length} solution{pending.length !== 1 ? 's' : ''} awaiting decision
                            </div>
                        </div>
                        <button onClick={loadPending} style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.3rem 0.5rem', cursor: 'pointer' }}>
                            <RefreshCw size={11} />
                        </button>
                    </div>

                    {adminError && <ErrorBanner msg={adminError} />}

                    {reviewMsg && (
                        <div style={{ ...panel, ...mono, fontSize: '0.68rem', color: reviewMsg.startsWith('✓') ? 'var(--mint)' : 'var(--red)' }}>
                            {reviewMsg}
                        </div>
                    )}

                    {adminLoading ? (
                        <div style={{ display: 'flex', justifyContent: 'center', padding: '2rem' }}>
                            <Loader2 size={20} style={{ animation: 'spin 0.8s linear infinite', color: 'var(--cyan)' }} />
                        </div>
                    ) : pending.length === 0 ? (
                        <div style={{ ...panel, ...mono, fontSize: '0.7rem', color: 'var(--mint)', textAlign: 'center', padding: '2rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem' }}>
                            <CheckCircle size={14} /> QUEUE EMPTY — ALL SOLUTIONS REVIEWED
                        </div>
                    ) : (
                        pending.map(sol => (
                            <div key={sol.solution_id} style={{ ...panel, display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                                <div>
                                    <div style={{ ...mono, fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.2rem' }}>{sol.name}</div>
                                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-secondary)', marginBottom: '0.3rem' }}>{sol.tagline}</div>
                                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                                        {sol.category.toUpperCase()} &nbsp;·&nbsp; {sol.sdk_languages.join(', ')} &nbsp;·&nbsp;
                                        {pricingLabel(sol.pricing_model, sol.price_usd)} &nbsp;·&nbsp; Partner: {sol.partner_id}
                                    </div>
                                    <div style={{ ...mono, fontSize: '0.63rem', color: 'var(--text-dim)', marginTop: '0.3rem', lineHeight: 1.4 }}>{sol.description}</div>
                                </div>
                                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', borderTop: '1px solid var(--border)', paddingTop: '0.6rem' }}>
                                    {([
                                        ['approve', 'APPROVE', CheckCircle, 'var(--mint)', 'rgba(16,185,129,0.1)'],
                                        ['feature', 'FEATURE', Star,         'var(--amber)', 'rgba(245,158,11,0.1)'],
                                        ['reject',  'REJECT',  XCircle,      'var(--red)',   'rgba(239,68,68,0.1)'],
                                    ] as [string, string, any, string, string][]).map(([decision, label, Icon, color, bg]) => (
                                        <button key={decision} onClick={() => handleReview(sol.solution_id, decision)} style={{ ...mono, fontSize: '0.65rem', padding: '0.3rem 0.8rem', background: bg, border: `1px solid ${color}`, color, cursor: 'pointer', letterSpacing: '0.08em', display: 'flex', alignItems: 'center', gap: '0.3rem' }}>
                                            <Icon size={10} /> {label}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        ))
                    )}
                </div>
            )}
        </div>
    );
}
