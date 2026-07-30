'use client';

import { useAuth } from '@/lib/context/auth-context';
import apiClient from '@/lib/api-client';
import { useEffect, useState, useCallback } from 'react';

// ── Types ─────────────────────────────────────────────────────────────────────

interface ApiKey {
    key_id: string;
    key_prefix: string;
    name: string;
    tier: string;
    environment: string;
    created_at: string;
    last_used_at: string | null;
    calls_today: number;
    calls_total: number;
    daily_call_limit: number;
    rate_limit_per_min: number;
    is_active: boolean;
    expires_at: string | null;
    webhook_url: string | null;
}

interface WebhookStats {
    pending: number;
    delivered: number;
    failed: number;
    total: number;
}

interface WebhookEvent {
    id: number;
    event_type: string;
    key_id: string;
    webhook_url: string;
    status: 'pending' | 'delivered' | 'failed';
    retry_count: number;
    last_error: string | null;
    created_at: string;
    delivered_at: string | null;
}

interface TierInfo {
    tier: string;
    rate_limit_rpm: number;
    daily_call_limit: number | string;
    price_usd_mo: number | string;
}

interface SandboxResult {
    P: number;
    regime: string;
    theta: number;
    epsilon: number;
    nines: string;
}

// ── O(1) client-side compute (no API call needed) ────────────────────────────

function aqpuComputeP(N: number): SandboxResult {
    if (N > 1023) {
        return { P: 1.0, regime: 'III  (N>1023 → P=1.0 analytically)', theta: 0.0, epsilon: 0.0, nines: '∞' };
    }
    const theta = Math.pow(2, -(N / 2));
    const k_raw = Math.PI / (4.0 * theta) - 0.5;
    const k_opt = Math.round(k_raw);
    const epsilon = k_opt - k_raw;
    const P = Math.pow(Math.cos(2.0 * epsilon * theta), 2);
    const regime = N <= 53
        ? 'I    (N≤53,  bit-trick exact)'
        : 'II   (54≤N≤1023, log-scale)';
    const nines = P >= 1.0 ? '∞' : (-Math.log10(1.0 - P)).toFixed(2) + ' nines';
    return { P, regime, theta, epsilon, nines };
}

// ── Sub-components ────────────────────────────────────────────────────────────

const mono: React.CSSProperties = { fontFamily: 'var(--font-mono)' };

function UsageBar({ used, limit }: { used: number; limit: number }) {
    if (limit === 0) return <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--cyan)' }}>unlimited</span>;
    const pct = Math.min(100, (used / limit) * 100);
    const color = pct > 90 ? 'var(--red)' : pct > 70 ? 'var(--amber)' : 'var(--cyan)';
    return (
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ flex: 1, height: '3px', background: 'var(--border)', borderRadius: '2px' }}>
                <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: '2px', transition: 'width 0.3s' }} />
            </div>
            <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                {used.toLocaleString()} / {limit.toLocaleString()}
            </span>
        </div>
    );
}

function KeyRow({ k, onRevoke }: { k: ApiKey; onRevoke: (id: string) => void }) {
    const [confirming, setConfirming] = useState(false);
    const [deleting, setDeleting] = useState(false);

    const handleRevoke = async () => {
        if (!confirming) { setConfirming(true); return; }
        setDeleting(true);
        try {
            await apiClient.delete(`/developer/keys/${k.key_id}`);
            onRevoke(k.key_id);
        } catch {
            setDeleting(false);
            setConfirming(false);
        }
    };

    const envColor = k.environment === 'live' ? 'var(--cyan)' : 'var(--amber)';
    const envBg    = k.environment === 'live' ? 'rgba(0,212,255,0.08)' : 'rgba(245,158,11,0.08)';

    return (
        <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem 1.25rem' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                    {/* Key prefix + badges */}
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem', flexWrap: 'wrap' }}>
                        <span style={{ ...mono, fontSize: '0.75rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                            {k.key_prefix}••••••••••••••••••••••••
                        </span>
                        <span style={{ fontSize: '0.6rem', ...mono, padding: '0.1rem 0.4rem', background: envBg, color: envColor, border: `1px solid ${envColor}`, letterSpacing: '0.1em' }}>
                            {k.environment.toUpperCase()}
                        </span>
                        <span style={{ fontSize: '0.6rem', ...mono, padding: '0.1rem 0.4rem', background: 'rgba(0,212,255,0.05)', color: 'var(--text-dim)', border: '1px solid var(--border)', letterSpacing: '0.1em' }}>
                            {k.tier.toUpperCase()}
                        </span>
                        {!k.is_active && (
                            <span style={{ fontSize: '0.6rem', ...mono, color: 'var(--red)', letterSpacing: '0.1em' }}>REVOKED</span>
                        )}
                    </div>

                    {/* Name + stats */}
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
                        {k.name || '(unnamed)'} &nbsp;·&nbsp; {k.rate_limit_per_min}/min &nbsp;·&nbsp;
                        {k.calls_total.toLocaleString()} total calls &nbsp;·&nbsp;
                        {k.last_used_at ? `Last: ${new Date(k.last_used_at).toLocaleDateString()}` : 'Never used'}
                    </div>

                    {/* Today's usage bar */}
                    <UsageBar used={k.calls_today} limit={k.daily_call_limit} />
                </div>

                <button
                    onClick={handleRevoke}
                    disabled={deleting || !k.is_active}
                    style={{
                        background: confirming ? 'rgba(239,68,68,0.15)' : 'transparent',
                        border: `1px solid ${confirming ? 'var(--red)' : 'var(--border)'}`,
                        color: confirming ? 'var(--red)' : 'var(--text-dim)',
                        ...mono, fontSize: '0.65rem',
                        padding: '0.35rem 0.9rem', cursor: 'pointer',
                        letterSpacing: '0.08em', transition: 'all 0.15s',
                        flexShrink: 0, opacity: k.is_active ? 1 : 0.4,
                    }}
                >
                    {deleting ? '...' : confirming ? 'CONFIRM' : 'REVOKE'}
                </button>
            </div>
        </div>
    );
}

// ── Analytics types ───────────────────────────────────────────────────────────

interface DayPoint {
    date: string;
    calls: number;
}

interface TopEndpoint {
    endpoint: string;
    calls: number;
    pct: number;
}

interface AnalyticsData {
    period: 'day' | 'week' | 'month';
    calls_by_day: DayPoint[];
    top_endpoints: TopEndpoint[];
    total_calls: number;
    success_calls: number;
    error_calls: number;
    error_rate: number;
    avg_calls_per_day: number;
}

// ── Analytics pure helpers (exported for unit tests) ──────────────────────────

export function formatErrorRate(rate: number): string {
    return `${rate.toFixed(1)}%`;
}

export function barHeightPct(calls: number, maxCalls: number): number {
    if (maxCalls === 0) return 0;
    return Math.min(100, Math.round((calls / maxCalls) * 100));
}

export function formatPeriodLabel(dateStr: string, period: string): string {
    const d = new Date(dateStr + 'T12:00:00Z');
    if (period === 'month') return String(d.getUTCDate());
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    return days[d.getUTCDay()];
}

export function avgCallsLabel(total: number, nDays: number): string {
    if (nDays === 0) return '0/day';
    return `${Math.round(total / nDays).toLocaleString()}/day`;
}

// ── Usage analytics types ─────────────────────────────────────────────────────

interface UsageSummary {
    total_calls_today: number;
    total_calls_total: number;
    active_keys_count: number;
    total_keys_count: number;
    peak_calls_today_key: string | null;
}

interface UsageKeyRow {
    key_id: string;
    key_prefix: string;
    name: string;
    tier: string;
    environment: string;
    is_active: boolean;
    calls_today: number;
    calls_total: number;
    daily_call_limit: number;
    usage_pct: number | null;
}

interface MarketplaceItem {
    id: string;
    name: string;
    category: string;
    description: string;
    install_cmd: string;
    status: 'stable' | 'beta';
    tests_count: number;
    tags: string[];
}

// ── Pure helpers (exported for unit tests) ────────────────────────────────────

export function formatUsagePct(pct: number | null): string {
    if (pct === null) return 'unlimited';
    return `${pct.toFixed(1)}%`;
}

export function usagePctColor(pct: number | null): string {
    if (pct === null) return 'var(--cyan)';
    if (pct > 90) return 'var(--red)';
    if (pct > 70) return 'var(--amber)';
    return 'var(--cyan)';
}

export function filterMarketplaceItems(
    items: MarketplaceItem[],
    category: string,
    search: string,
): MarketplaceItem[] {
    let result = items;
    if (category && category !== 'all') {
        result = result.filter(i => i.category === category);
    }
    if (search.trim()) {
        const q = search.toLowerCase();
        result = result.filter(
            i => i.name.toLowerCase().includes(q)
              || i.description.toLowerCase().includes(q)
              || i.tags.some(t => t.includes(q)),
        );
    }
    return result;
}

export function categoryBadgeColor(category: string): string {
    if (category === 'SDK') return 'var(--cyan)';
    if (category === 'Lab Integration') return 'var(--amber)';
    return 'var(--text-dim)';
}

// ── Notification helpers ──────────────────────────────────────────────────────

export function triggerTypeLabel(type: string): string {
    const labels: Record<string, string> = {
        usage_pct:   'Usage %',
        error_rate:  'Error Rate',
        daily_limit: 'Daily Limit',
        calls_spike: 'Calls Spike',
    };
    return labels[type] ?? type;
}

export function thresholdDisplay(type: string, value: number): string {
    if (type === 'calls_spike') return `+${value} calls`;
    return `${value}%`;
}

export function notificationSeverity(type: string): 'info' | 'warning' | 'critical' {
    if (type === 'calls_spike') return 'info';
    if (type === 'error_rate')  return 'critical';
    return 'warning';
}

export function validateDestination(channel: string, dest: string): boolean {
    if (!dest) return false;
    if (channel === 'email') return dest.includes('@') && dest.split('@')[1]?.includes('.');
    if (channel === 'webhook') return dest.startsWith('http://') || dest.startsWith('https://');
    return false;
}

// ── Changelog helpers ────────────────────────────────────────────────────────

export function changelogCategoryColor(category: string): string {
    if (category === 'breaking')    return '#ef4444';
    if (category === 'feat')        return 'var(--cyan)';
    if (category === 'fix')         return '#22c55e';
    if (category === 'deprecation') return 'var(--amber)';
    return 'var(--text-dim)';
}

export function changelogCategoryLabel(category: string): string {
    const labels: Record<string, string> = {
        feat:        'Feature',
        fix:         'Bug Fix',
        breaking:    'Breaking',
        deprecation: 'Deprecated',
    };
    return labels[category] ?? category;
}

export function filterChangelog<T extends { category: string }>(entries: T[], category: string): T[] {
    if (!category || category === 'all') return entries;
    return entries.filter(e => e.category === category);
}

export function formatChangelogDate(dateStr: string): string {
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const parts = dateStr.split('-').map(Number);
    if (parts.length < 3 || parts.some(isNaN)) return dateStr;
    const [y, m, d] = parts;
    return `${String(d).padStart(2, '0')} ${months[m - 1]} ${y}`;
}

// ── Partner helpers ───────────────────────────────────────────────────────────

export function partnerTierLabel(tier: string): string {
    const labels: Record<string, string> = {
        integration: 'Integration Partner',
        solution:    'Solution Partner',
        premier:     'Premier Partner',
        oem:         'OEM Partner',
    };
    return labels[tier] ?? tier;
}

export function partnerTierRevShare(tier: string): number {
    const shares: Record<string, number> = { integration: 20, solution: 25, premier: 28, oem: 30 };
    return shares[tier] ?? 0;
}

export function applicationStatusColor(status: string): string {
    if (status === 'approved') return 'var(--cyan)';
    if (status === 'rejected') return '#ef4444';
    return 'var(--amber)';
}

export function validatePartnerApplication(company: string, website: string, useCase: string): boolean {
    if (!company || company.length < 2) return false;
    if (!website || !(website.startsWith('http://') || website.startsWith('https://'))) return false;
    if (!useCase || useCase.length < 10) return false;
    return true;
}

// ── Stripe Connect helpers (exported for unit tests) ─────────────────────────

export function stripeConnectStatusLabel(connected: boolean): string {
    return connected ? 'CONNECTED' : 'NOT CONNECTED';
}

export function stripeConnectStatusColor(connected: boolean): string {
    return connected ? 'var(--cyan)' : 'var(--red)';
}

export function transferStatusLabel(status: string): string {
    const labels: Record<string, string> = {
        paid:             'PAID',
        pending_transfer: 'PENDING TRANSFER',
        rejected:         'REJECTED',
        processing:       'PROCESSING',
        pending:          'PENDING',
    };
    return labels[status] ?? 'UNKNOWN';
}

export function transferStatusColor(status: string): string {
    if (status === 'paid')             return 'var(--cyan)';
    if (status === 'rejected')         return 'var(--red)';
    if (status === 'pending_transfer') return 'var(--amber)';
    if (status === 'processing')       return 'var(--amber)';
    return 'var(--text-dim)';
}

export function formatTransferAmount(amount: number): string {
    if (amount < 0) return '$0.00';
    return `$${amount.toFixed(2)}`;
}

// ── Rate Limits helpers (exported for unit tests) ────────────────────────────

export function formatRpm(rpm: number): string {
    if (rpm >= 1000) return `${(rpm / 1000).toFixed(rpm % 1000 === 0 ? 0 : 1)}K/min`;
    return `${rpm}/min`;
}

export function formatDailyLimit(daily: number): string {
    if (daily === 0) return 'unlimited';
    if (daily >= 1_000_000) return `${(daily / 1_000_000).toFixed(daily % 1_000_000 === 0 ? 0 : 1)}M/day`;
    if (daily >= 1_000) return `${(daily / 1_000).toFixed(daily % 1_000 === 0 ? 0 : 1)}K/day`;
    return `${daily}/day`;
}

export function rpmUsageColor(effective: number, tier: number): string {
    if (tier === 0) return 'var(--cyan)';
    const pct = (effective / tier) * 100;
    if (pct >= 100) return '#ef4444';
    if (pct >= 70)  return 'var(--amber)';
    return 'var(--cyan)';
}

export function overrideBadgeLabel(hasOverride: boolean): string {
    return hasOverride ? 'CUSTOM' : 'TIER DEFAULT';
}

// ── Logs helpers (exported for unit tests) ───────────────────────────────────

export function statusCodeColor(code: number): string {
    if (code >= 500) return '#ef4444';
    if (code >= 400) return 'var(--amber)';
    if (code >= 200 && code < 300) return '#22c55e';
    return 'var(--text-dim)';
}

export function latencyLabel(ms: number): string {
    if (ms < 1)    return `${(ms * 1000).toFixed(0)}µs`;
    if (ms < 1000) return `${ms.toFixed(1)}ms`;
    return `${(ms / 1000).toFixed(2)}s`;
}

export function logStatusBadge(code: number): string {
    if (code >= 500) return 'ERROR';
    if (code === 429) return 'RATE LIMITED';
    if (code >= 400) return 'CLIENT ERR';
    if (code >= 200 && code < 300) return 'OK';
    return String(code);
}

export function formatLogTimestamp(iso: string): string {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())} UTC`;
}

// ── Status helpers (exported for unit tests) ─────────────────────────────────

export function serviceStatusColor(status: string): string {
    if (status === 'operational')  return '#22c55e';
    if (status === 'degraded')     return 'var(--amber)';
    if (status === 'outage')       return '#ef4444';
    if (status === 'maintenance')  return 'var(--cyan)';
    return 'var(--text-dim)';
}

export function serviceStatusLabel(status: string): string {
    const labels: Record<string, string> = {
        operational: 'Operational',
        degraded:    'Degraded',
        outage:      'Outage',
        maintenance: 'Maintenance',
    };
    return labels[status] ?? status;
}

export function uptimeBadgeColor(uptime: number): string {
    if (uptime >= 99.9) return '#22c55e';
    if (uptime >= 99.0) return 'var(--amber)';
    return '#ef4444';
}

export function incidentSeverityColor(severity: string): string {
    if (severity === 'critical')    return '#ef4444';
    if (severity === 'major')       return 'var(--amber)';
    if (severity === 'minor')       return 'var(--cyan)';
    if (severity === 'maintenance') return 'var(--text-dim)';
    return 'var(--text-dim)';
}

// ── Team helpers (exported for unit tests) ────────────────────────────────────

export function roleBadgeColor(role: string): string {
    if (role === 'admin')     return '#ef4444';
    if (role === 'developer') return 'var(--cyan)';
    if (role === 'viewer')    return 'var(--text-dim)';
    return 'var(--text-dim)';
}

export function roleLabel(role: string): string {
    const labels: Record<string, string> = {
        admin:     'Admin',
        developer: 'Developer',
        viewer:    'Viewer',
    };
    return labels[role] ?? role;
}

export function memberStatusColor(status: string): string {
    if (status === 'active')  return '#22c55e';
    if (status === 'pending') return 'var(--amber)';
    if (status === 'removed') return '#ef4444';
    return 'var(--text-dim)';
}

export function validateInviteEmail(email: string): boolean {
    if (!email || email.length < 5) return false;
    const at = email.indexOf('@');
    if (at <= 0) return false;
    const domain = email.slice(at + 1);
    return domain.includes('.');
}

// ── Playground helpers (exported for unit tests) ─────────────────────────────

export function playgroundMethodColor(method: string): string {
    if (method === 'GET')    return 'var(--cyan)';
    if (method === 'POST')   return 'var(--amber)';
    if (method === 'DELETE') return '#ef4444';
    if (method === 'PUT')    return '#a78bfa';
    return 'var(--text-dim)';
}

export function endpointCategoryLabel(category: string): string {
    const labels: Record<string, string> = {
        compute:   'Computation',
        logistics: 'Logistics',
        finance:   'Finance',
        pharma:    'Drug Discovery',
        defense:   'Defense',
        benchmark: 'Benchmark',
        platform:  'Platform',
    };
    return labels[category] ?? category;
}

export function formatPlaygroundStatus(code: number): string {
    const map: Record<number, string> = {
        200: '200 OK',
        201: '201 Created',
        204: '204 No Content',
        400: '400 Bad Request',
        401: '401 Unauthorized',
        403: '403 Forbidden',
        404: '404 Not Found',
        422: '422 Unprocessable Entity',
        429: '429 Too Many Requests',
        500: '500 Internal Server Error',
    };
    return map[code] ?? `${code} Unknown`;
}

export function estimatePlaygroundLatency(qubits: number): string {
    if (qubits <= 0)       return '< 0.01 ms';
    if (qubits <= 64)      return '< 0.1 ms';
    if (qubits <= 1023)    return '< 1 ms';
    if (qubits <= 1_000_000) return '~2 ms';
    return '~10 ms';
}

// ── Settings helpers (exported for unit tests) ───────────────────────────────

export function engineLabel(engine: string): string {
    if (engine === 'auto')             return 'Auto (Recommended)';
    if (engine === 'rust_native')      return 'Rust Native O(1)';
    if (engine === 'wasm_log_scalar')  return 'WASM Log-Scalar';
    return engine;
}

export function defaultEngineColor(engine: string): string {
    if (engine === 'auto')             return 'var(--cyan)';
    if (engine === 'rust_native')      return 'var(--amber)';
    if (engine === 'wasm_log_scalar')  return 'var(--text-dim)';
    return 'var(--text-dim)';
}

export function timezoneOffset(tz: string): string {
    const offsets: Record<string, string> = {
        'UTC':                 'UTC+0',
        'Europe/Kyiv':         'UTC+3',
        'Europe/Berlin':       'UTC+2',
        'Europe/London':       'UTC+1',
        'America/New_York':    'UTC−5',
        'America/Chicago':     'UTC−6',
        'America/Los_Angeles': 'UTC−8',
        'Asia/Tokyo':          'UTC+9',
        'Asia/Singapore':      'UTC+8',
        'Australia/Sydney':    'UTC+11',
    };
    return offsets[tz] ?? tz;
}

export function validateSettingsEmail(email: string): boolean {
    if (email === '') return true;          // empty = use account email
    if (email.length < 5) return false;
    const at = email.indexOf('@');
    if (at <= 0) return false;
    const domain = email.slice(at + 1);
    return domain.includes('.');
}

// ── Console helpers (exported for unit tests) ────────────────────────────────

export function healthStatusColor(status: string): string {
    if (status === 'good')     return '#22c55e';
    if (status === 'warning')  return 'var(--amber)';
    if (status === 'degraded') return '#ef4444';
    return 'var(--text-dim)';
}

export function healthStatusLabel(status: string): string {
    if (status === 'good')     return 'All Systems Healthy';
    if (status === 'warning')  return 'Attention Required';
    if (status === 'degraded') return 'Service Degraded';
    return 'Unknown';
}

export function formatConsoleMetric(value: number): string {
    if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
    if (value >= 1_000)     return `${(value / 1_000).toFixed(1)}K`;
    return String(value);
}

export function consoleCardAccent(section: string): string {
    const map: Record<string, string> = {
        keys:         'var(--cyan)',
        usage:        'var(--amber)',
        team:         '#a78bfa',
        webhooks:     'var(--cyan)',
        notifications: 'var(--amber)',
        partner:      '#22c55e',
        incidents:    '#ef4444',
    };
    return map[section] ?? 'var(--text-dim)';
}

// ── Billing helpers ──────────────────────────────────────────────────────────

export function tierBadgeColor(tier: string): string {
    if (tier === 'starter')      return 'var(--cyan)';
    if (tier === 'professional') return 'var(--amber)';
    if (tier === 'enterprise')   return '#a78bfa';
    return 'var(--text-dim)';
}

export function tierLabel(tier: string): string {
    if (tier === 'starter')      return 'Starter';
    if (tier === 'professional') return 'Professional';
    if (tier === 'enterprise')   return 'Enterprise';
    return tier;
}

export function formatInvoiceAmount(cents: number): string {
    const dollars = Math.abs(cents) / 100;
    return `$${dollars.toFixed(2)}`;
}

export function billingStatusColor(status: string): string {
    if (status === 'paid')     return '#22c55e';
    if (status === 'pending')  return 'var(--amber)';
    if (status === 'overdue')  return '#ef4444';
    return 'var(--text-dim)';
}

export function estimateMonthlyOverage(calls: number, included: number, ratePerK: number): number {
    const overage = Math.max(0, calls - included);
    return Math.round(overage / 1000 * ratePerK * 100) / 100;
}

// ── Docs helpers ──────────────────────────────────────────────────────────────

export function methodBadgeColor(method: string): string {
    if (method === 'GET')    return 'var(--cyan)';
    if (method === 'POST')   return 'var(--amber)';
    if (method === 'PUT')    return '#a78bfa';
    if (method === 'DELETE') return '#ef4444';
    return 'var(--text-dim)';
}

export function docsCategoryLabel(category: string): string {
    if (category === 'compute')   return 'Compute';
    if (category === 'optimize')  return 'Optimize';
    if (category === 'pharma')    return 'Pharma & Drug Discovery';
    if (category === 'logistics') return 'Logistics';
    if (category === 'finance')   return 'Finance';
    if (category === 'defense')   return 'Defense & Sovereign';
    if (category === 'certify')   return 'Certification';
    if (category === 'benchmark') return 'Benchmarks';
    if (category === 'platform')  return 'Platform';
    return category;
}

export function formatParamRequired(required: boolean): string {
    return required ? 'required' : 'optional';
}

export function searchDocsEndpoints(
    endpoints: Array<{ path: string; summary: string; description: string; category: string }>,
    query: string,
): typeof endpoints {
    if (!query) return endpoints;
    const q = query.toLowerCase();
    return endpoints.filter(ep =>
        ep.path.toLowerCase().includes(q) ||
        ep.summary.toLowerCase().includes(q) ||
        ep.description.toLowerCase().includes(q) ||
        ep.category.toLowerCase().includes(q),
    );
}

// ── Sandbox pure helpers ──────────────────────────────────────────────────────

export function isSandboxKeyFormat(key: string): boolean {
    return key.startsWith('aqoe_test_');
}

export function sandboxBadgeLabel(isSandbox: boolean): string {
    return isSandbox ? 'SANDBOX' : 'LIVE';
}

export function formatSandboxEngine(engine: string): string {
    if (engine === 'rust_native')     return 'Rust Native (O(1))';
    if (engine === 'wasm_log_scalar') return 'WASM Log-Scalar (O(1))';
    if (engine === 'python')          return 'Python Fallback';
    if (engine === 'sandbox_mock')    return 'Sandbox Mock';
    return engine;
}

export function sandboxCatalogLabel(slug: string): string {
    if (slug === 'compute_amplitude')  return 'Compute Amplitude';
    if (slug === 'pharma_screen')      return 'Drug Screening';
    if (slug === 'logistics_optimize') return 'Route Optimization';
    if (slug === 'finance_risk')       return 'Portfolio Risk';
    if (slug === 'benchmark_quick')    return 'Quick Benchmark';
    return slug;
}

// ── Keys tab pure helpers (exported for unit tests) ──────────────────────────

export function keyEnvColor(env: string): 'cyan' | 'amber' {
    return env === 'live' ? 'cyan' : 'amber';
}

export function keyTierLabel(tier: string): string {
    const map: Record<string, string> = {
        free: 'Free',
        developer: 'Developer',
        startup: 'Startup',
        scale: 'Scale',
        enterprise: 'Enterprise',
    };
    return map[tier] ?? tier;
}

export function formatKeyLastUsed(iso: string | null): string {
    if (!iso) return 'Never used';
    return `Last: ${new Date(iso).toLocaleDateString()}`;
}

export function keyStatusBadge(isActive: boolean): 'ACTIVE' | 'REVOKED' {
    return isActive ? 'ACTIVE' : 'REVOKED';
}

export function keyDailyUsagePct(callsToday: number, dailyLimit: number): number {
    if (dailyLimit === 0) return 0;
    return Math.min(100, (callsToday / dailyLimit) * 100);
}

// ── Webhooks tab pure helpers (exported for unit tests) ───────────────────────

export function webhookStatusLabel(url: string | null): 'configured' | 'not configured' {
    return url ? 'configured' : 'not configured';
}

export function validateWebhookUrl(url: string): boolean {
    return url.startsWith('https://') && url.length > 10;
}

export function webhookEventTypes(): string[] {
    return ['key.created', 'key.revoked', 'sandbox.compute', 'key.usage'];
}

export function webhookDeliveryStatusColor(status: string): string {
    if (status === 'delivered') return 'cyan';
    if (status === 'failed')    return 'red';
    return 'amber';
}

// ── QuickStart tab pure helpers (exported for unit tests) ─────────────────────

export function quickstartLangLabel(lang: string): string {
    if (lang === 'python') return 'Python';
    if (lang === 'js')     return 'JavaScript';
    if (lang === 'curl')   return 'curl';
    return lang;
}

export function quickstartInstallCmd(lang: string): string {
    if (lang === 'python') return 'pip install aqoe';
    if (lang === 'js')     return 'npm install aqoe-sdk';
    return '';
}

export function isLiveKey(key: string): boolean {
    return key.startsWith('aqoe_live_');
}

export function quickstartStepCount(): number {
    return 3;
}

// ── Tabs ──────────────────────────────────────────────────────────────────────

type Tab = 'keys' | 'sandbox' | 'webhooks' | 'quickstart' | 'usage' | 'analytics' | 'notifications' | 'partner' | 'changelog' | 'marketplace' | 'rate-limits' | 'logs' | 'status' | 'team' | 'playground' | 'settings' | 'console' | 'billing' | 'docs';

function TabBar({ active, onChange }: { active: Tab; onChange: (t: Tab) => void }) {
    const tabs: { id: Tab; label: string }[] = [
        { id: 'console',     label: 'CONSOLE' },
        { id: 'keys',        label: 'API KEYS' },
        { id: 'sandbox',     label: 'SANDBOX' },
        { id: 'webhooks',    label: 'WEBHOOKS' },
        { id: 'quickstart',  label: 'QUICK START' },
        { id: 'usage',          label: 'USAGE' },
        { id: 'analytics',      label: 'ANALYTICS' },
        { id: 'notifications',  label: 'ALERTS' },
        { id: 'partner',        label: 'PARTNER' },
        { id: 'changelog',      label: 'CHANGELOG' },
        { id: 'marketplace',    label: 'MARKETPLACE' },
        { id: 'rate-limits',    label: 'LIMITS' },
        { id: 'logs',           label: 'LOGS' },
        { id: 'status',         label: 'STATUS' },
        { id: 'team',           label: 'TEAM' },
        { id: 'playground',     label: 'PLAYGROUND' },
        { id: 'settings',       label: 'SETTINGS' },
        { id: 'billing',        label: 'BILLING' },
        { id: 'docs',           label: 'DOCS' },
    ];
    return (
        <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)', marginBottom: '1.5rem' }}>
            {tabs.map(t => (
                <button
                    key={t.id}
                    onClick={() => onChange(t.id)}
                    style={{
                        background: 'none', border: 'none',
                        borderBottom: active === t.id ? '2px solid var(--cyan)' : '2px solid transparent',
                        color: active === t.id ? 'var(--cyan)' : 'var(--text-dim)',
                        ...mono, fontSize: '0.65rem', letterSpacing: '0.15em',
                        padding: '0.6rem 1.2rem', cursor: 'pointer',
                        transition: 'all 0.15s', marginBottom: '-1px',
                    }}
                >
                    {t.label}
                </button>
            ))}
        </div>
    );
}

// ── Tab: Keys ─────────────────────────────────────────────────────────────────

function KeysTab() {
    const { isAuthenticated } = useAuth();
    const [keys, setKeys]           = useState<ApiKey[]>([]);
    const [loading, setLoading]     = useState(true);
    const [creating, setCreating]   = useState(false);
    const [newKey, setNewKey]       = useState<string | null>(null);
    const [newName, setNewName]     = useState('');
    const [newEnv, setNewEnv]       = useState<'live' | 'test'>('test');
    const [newTier, setNewTier]     = useState('free');

    const load = useCallback(() => {
        setLoading(true);
        apiClient.get('/developer/keys')
            .then(r => setKeys(Array.isArray(r.data) ? r.data : []))
            .catch(() => setKeys([]))
            .finally(() => setLoading(false));
    }, []);

    useEffect(() => { if (isAuthenticated) load(); }, [isAuthenticated, load]);

    const handleCreate = async () => {
        setCreating(true);
        setNewKey(null);
        try {
            const res = await apiClient.post('/developer/keys', {
                name: newName || 'My API Key',
                environment: newEnv,
                tier: newTier,
            });
            setNewKey(res.data?.full_key ?? null);
            load();
            setNewName('');
        } catch { /* ignore */ } finally { setCreating(false); }
    };

    return (
        <>
            {/* New key shown once */}
            {newKey && (
                <div style={{ background: 'rgba(0,212,255,0.06)', border: '1px solid var(--cyan)', padding: '1rem 1.25rem', marginBottom: '1.5rem' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                        ✓ KEY CREATED — COPY NOW, SHOWN ONCE
                    </div>
                    <div style={{ ...mono, fontSize: '0.78rem', color: 'var(--text-primary)', wordBreak: 'break-all', padding: '0.5rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', letterSpacing: '0.03em' }}>
                        {newKey}
                    </div>
                    <button
                        onClick={() => navigator.clipboard.writeText(newKey)}
                        style={{ marginTop: '0.5rem', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', ...mono, fontSize: '0.65rem', padding: '0.25rem 0.75rem', cursor: 'pointer', letterSpacing: '0.08em' }}
                    >
                        COPY TO CLIPBOARD
                    </button>
                </div>
            )}

            {/* Create form */}
            <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem 1.25rem', marginBottom: '1.5rem' }}>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.75rem' }}>
                    CREATE NEW KEY
                </div>
                <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                    <div style={{ flex: 1, minWidth: '140px' }}>
                        <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>NAME</div>
                        <input
                            type="text" placeholder="My API Key" value={newName}
                            onChange={e => setNewName(e.target.value)}
                            style={{ width: '100%', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.4rem 0.6rem', outline: 'none' }}
                        />
                    </div>
                    <div>
                        <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>ENV</div>
                        <select value={newEnv} onChange={e => setNewEnv(e.target.value as 'live' | 'test')}
                            style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.4rem 0.6rem', outline: 'none', cursor: 'pointer' }}>
                            <option value="test">test (sandbox)</option>
                            <option value="live">live (production)</option>
                        </select>
                    </div>
                    <div>
                        <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>TIER</div>
                        <select value={newTier} onChange={e => setNewTier(e.target.value)}
                            style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.4rem 0.6rem', outline: 'none', cursor: 'pointer' }}>
                            <option value="free">free ($0)</option>
                            <option value="developer">developer ($49/mo)</option>
                            <option value="startup">startup ($299/mo)</option>
                            <option value="scale">scale ($999/mo)</option>
                        </select>
                    </div>
                    <button onClick={handleCreate} disabled={creating}
                        style={{ background: 'rgba(0,212,255,0.1)', border: '1px solid var(--cyan)', color: 'var(--cyan)', ...mono, fontSize: '0.7rem', fontWeight: 700, padding: '0.4rem 1.2rem', cursor: creating ? 'not-allowed' : 'pointer', letterSpacing: '0.1em', opacity: creating ? 0.5 : 1, transition: 'all 0.15s' }}>
                        {creating ? 'CREATING...' : '+ CREATE KEY'}
                    </button>
                </div>
            </div>

            {/* Key list */}
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                YOUR KEYS ({keys.length} / 10)
            </div>
            {loading ? (
                <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '2rem', textAlign: 'center' }}>Loading...</div>
            ) : keys.length === 0 ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2.5rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No API keys yet. Create one above to get started.
                </div>
            ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {keys.map(k => <KeyRow key={k.key_id} k={k} onRevoke={id => setKeys(prev => prev.filter(x => x.key_id !== id))} />)}
                </div>
            )}
        </>
    );
}

// ── Tab: Sandbox ──────────────────────────────────────────────────────────────

function SandboxTab() {
    const [n, setN]             = useState(1000);
    const [result, setResult]   = useState<SandboxResult | null>(null);
    const [running, setRunning] = useState(false);

    const compute = () => {
        setRunning(true);
        setTimeout(() => {
            setResult(aqpuComputeP(n));
            setRunning(false);
        }, 60);
    };

    const val = (v: number, d = 10) => v.toFixed(d);

    return (
        <>
            <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.7, marginBottom: '1.5rem' }}>
                Інтерактивний O(1) обчислювач — формула <span style={{ color: 'var(--cyan)' }}>P = cos²(2εθ)</span>.
                Обчислення виконується прямо у браузері без API-виклику.
            </div>

            {/* Input */}
            <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1.25rem', marginBottom: '1rem' }}>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.75rem' }}>
                    ПАРАМЕТРИ
                </div>
                <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
                    <div style={{ flex: 1, minWidth: '200px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.3rem' }}>
                            <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>N (qubits / розмірність)</span>
                            <span style={{ ...mono, fontSize: '0.7rem', color: 'var(--cyan)', fontWeight: 700 }}>{n}</span>
                        </div>
                        <input type="range" min={1} max={2048} value={n} onChange={e => { setN(+e.target.value); setResult(null); }}
                            style={{ width: '100%', accentColor: 'var(--cyan)', cursor: 'pointer' }} />
                        <div style={{ display: 'flex', justifyContent: 'space-between', ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                            <span>1</span><span>256</span><span>512</span><span>1023</span><span>2048+</span>
                        </div>
                    </div>
                    <div>
                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>ТОЧНЕ ЗНАЧЕННЯ</div>
                        <input type="number" min={1} max={5000000000} value={n}
                            onChange={e => { const v = Math.max(1, +e.target.value); setN(v); setResult(null); }}
                            style={{ width: '120px', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.4rem 0.6rem', outline: 'none' }} />
                    </div>
                    <button onClick={compute} disabled={running}
                        style={{ background: 'rgba(0,212,255,0.1)', border: '1px solid var(--cyan)', color: 'var(--cyan)', ...mono, fontSize: '0.7rem', fontWeight: 700, padding: '0.45rem 1.4rem', cursor: running ? 'not-allowed' : 'pointer', letterSpacing: '0.1em', opacity: running ? 0.6 : 1, transition: 'all 0.15s' }}>
                        {running ? 'COMPUTING...' : '▶ COMPUTE'}
                    </button>
                </div>
            </div>

            {/* Result */}
            {result && (
                <div style={{ background: 'rgba(0,212,255,0.04)', border: '1px solid var(--cyan)', padding: '1.25rem' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.15em', marginBottom: '1rem' }}>
                        РЕЗУЛЬТАТ — N = {n}
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem', marginBottom: '1rem' }}>
                        {[
                            { label: 'P (ймовірність)', value: val(result.P, 12), highlight: true },
                            { label: 'Надійність', value: result.nines, highlight: false },
                            { label: 'θ (кут Гровера)', value: val(result.theta, 10), highlight: false },
                            { label: 'ε (залишок)', value: val(result.epsilon, 10), highlight: false },
                        ].map(({ label, value, highlight }) => (
                            <div key={label} style={{ background: 'var(--bg-elevated)', border: `1px solid ${highlight ? 'var(--cyan)' : 'var(--border)'}`, padding: '0.75rem 1rem' }}>
                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.3rem' }}>{label}</div>
                                <div style={{ ...mono, fontSize: highlight ? '1.1rem' : '0.8rem', color: highlight ? 'var(--cyan)' : 'var(--text-primary)', fontWeight: highlight ? 700 : 400 }}>{value}</div>
                            </div>
                        ))}
                    </div>
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', padding: '0.5rem 0.75rem', background: 'var(--bg-elevated)', borderLeft: '2px solid var(--border)' }}>
                        {result.regime}
                    </div>
                </div>
            )}

            {/* Formula explanation */}
            <div style={{ marginTop: '1.5rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem 1.25rem' }}>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.6rem' }}>АЛГОРИТМ (4 операції, O(1))</div>
                {[
                    '1.  θ = arcsin(2^(−N/2))   ← кут Гровера',
                    '2.  k* = round(π/(4θ) − 0.5)  ← оптимальні ітерації',
                    '3.  ε  = k* − (π/(4θ) − 0.5)  ← залишок [−0.5, 0.5]',
                    '4.  P  = cos²(2εθ)             ← результат',
                ].map(line => (
                    <div key={line} style={{ ...mono, fontSize: '0.68rem', color: 'var(--text-secondary)', lineHeight: 1.8 }}>{line}</div>
                ))}
            </div>

            {/* API Sandbox section */}
            <div style={{ marginTop: '2rem', borderTop: '1px solid var(--border)', paddingTop: '1.5rem' }}>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--amber)', letterSpacing: '0.2em', marginBottom: '0.75rem' }}>
                    API SANDBOX — aqoe_test_* KEYS
                </div>
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.7, marginBottom: '1rem' }}>
                    Use a <code style={{ color: 'var(--amber)' }}>aqoe_test_*</code> key to call any endpoint without consuming credits.
                    Responses are deterministic mocks — safe for CI/CD, integration tests, and onboarding flows.
                </div>

                {/* Catalog table */}
                <div style={{ border: '1px solid var(--border)' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '160px 1fr 120px', background: 'var(--bg-elevated)', padding: '0.4rem 0.75rem', borderBottom: '1px solid var(--border)' }}>
                        {['SLUG', 'ENDPOINT', 'CATEGORY'].map(h => (
                            <span key={h} style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em' }}>{h}</span>
                        ))}
                    </div>
                    {[
                        { slug: 'compute_amplitude',  endpoint: 'POST /api/v1/compute',           category: 'compute' },
                        { slug: 'pharma_screen',       endpoint: 'POST /api/v1/pharma/screen',     category: 'pharma' },
                        { slug: 'logistics_optimize',  endpoint: 'POST /api/v1/logistics/optimize',category: 'logistics' },
                        { slug: 'finance_risk',        endpoint: 'POST /api/v1/finance/risk',      category: 'finance' },
                        { slug: 'benchmark_quick',     endpoint: 'GET /api/v1/benchmark/quick',    category: 'benchmark' },
                    ].map(row => (
                        <div key={row.slug} style={{ display: 'grid', gridTemplateColumns: '160px 1fr 120px', padding: '0.45rem 0.75rem', borderBottom: '1px solid var(--border)', alignItems: 'center' }}>
                            <code style={{ ...mono, fontSize: '0.62rem', color: 'var(--cyan)' }}>{row.slug}</code>
                            <span style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-secondary)' }}>{row.endpoint}</span>
                            <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', padding: '0.1rem 0.4rem', border: '1px solid var(--border)', display: 'inline-block', width: 'fit-content' }}>{row.category}</span>
                        </div>
                    ))}
                </div>

                {/* Example curl */}
                <div style={{ marginTop: '1rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
                    <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.4rem' }}>EXAMPLE — run compute_amplitude in sandbox</div>
                    <pre style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-secondary)', margin: 0, whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>{
`curl -X POST https://api.aqoe.realityforge.io/api/v1/developer/sandbox/run \\
  -H "X-API-Key: aqoe_test_<your_test_key>" \\
  -H "Content-Type: application/json" \\
  -d '{"slug":"compute_amplitude","params":{"qubits":1000,"targets":[0.5,0.75]}}'`
                    }</pre>
                </div>
            </div>
        </>
    );
}

// ── Tab: Webhooks ─────────────────────────────────────────────────────────────

function StatusBadge({ status }: { status: 'pending' | 'delivered' | 'failed' }) {
    const cfg = {
        pending:   { color: 'var(--amber)', bg: 'rgba(245,158,11,0.1)' },
        delivered: { color: 'var(--cyan)',  bg: 'rgba(0,212,255,0.08)' },
        failed:    { color: 'var(--red)',   bg: 'rgba(239,68,68,0.1)'  },
    }[status];
    return (
        <span style={{ ...mono, fontSize: '0.6rem', letterSpacing: '0.08em', padding: '0.1rem 0.4rem', background: cfg.bg, color: cfg.color, border: `1px solid ${cfg.color}` }}>
            {status.toUpperCase()}
        </span>
    );
}

function WebhookConfigRow({ k, onSaved }: { k: ApiKey; onSaved: (key_id: string, url: string | null) => void }) {
    const [expanded, setExpanded] = useState(false);
    const [url, setUrl]           = useState(k.webhook_url ?? '');
    const [secret, setSecret]     = useState('');
    const [saving, setSaving]     = useState(false);
    const [saved, setSaved]       = useState(false);

    const handleSave = async () => {
        setSaving(true);
        try {
            await apiClient.put(`/developer/keys/${k.key_id}/webhook`, {
                webhook_url:    url.trim() || null,
                webhook_secret: secret.trim() || null,
            });
            setSaved(true);
            onSaved(k.key_id, url.trim() || null);
            setTimeout(() => setSaved(false), 2000);
            setExpanded(false);
        } catch { /* ignore */ } finally { setSaving(false); }
    };

    const envColor = k.environment === 'live' ? 'var(--cyan)' : 'var(--amber)';

    return (
        <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
            {/* Summary row */}
            <div
                onClick={() => setExpanded(e => !e)}
                style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.8rem 1.25rem', cursor: 'pointer', flexWrap: 'wrap' }}
            >
                <span style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                    {k.key_prefix}••••
                </span>
                <span style={{ ...mono, fontSize: '0.6rem', color: envColor, letterSpacing: '0.1em' }}>
                    {k.environment.toUpperCase()}
                </span>
                <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {k.webhook_url ? k.webhook_url : <span style={{ color: 'var(--border)' }}>not configured</span>}
                </span>
                {saved && <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)' }}>✓ SAVED</span>}
                <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)' }}>{expanded ? '▲' : '▼'}</span>
            </div>

            {/* Edit form */}
            {expanded && (
                <div style={{ borderTop: '1px solid var(--border)', padding: '1rem 1.25rem', background: 'var(--bg-panel)' }}>
                    <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                        <div style={{ flex: 2, minWidth: '240px' }}>
                            <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>WEBHOOK URL (HTTPS)</div>
                            <input
                                type="url" placeholder="https://your-server.com/webhook"
                                value={url} onChange={e => setUrl(e.target.value)}
                                style={{ width: '100%', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.6rem', outline: 'none' }}
                            />
                        </div>
                        <div style={{ flex: 1, minWidth: '160px' }}>
                            <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', marginBottom: '0.3rem', letterSpacing: '0.1em' }}>SIGNING SECRET (opt.)</div>
                            <input
                                type="password" placeholder="my-hmac-secret"
                                value={secret} onChange={e => setSecret(e.target.value)}
                                style={{ width: '100%', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.6rem', outline: 'none' }}
                            />
                        </div>
                        <div style={{ display: 'flex', gap: '0.5rem' }}>
                            <button onClick={handleSave} disabled={saving}
                                style={{ background: 'rgba(0,212,255,0.1)', border: '1px solid var(--cyan)', color: 'var(--cyan)', ...mono, fontSize: '0.7rem', padding: '0.4rem 1rem', cursor: 'pointer', letterSpacing: '0.08em', opacity: saving ? 0.5 : 1 }}>
                                {saving ? '...' : 'SAVE'}
                            </button>
                            <button onClick={() => { setUrl(k.webhook_url ?? ''); setSecret(''); setExpanded(false); }}
                                style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.75rem', cursor: 'pointer' }}>
                                CANCEL
                            </button>
                        </div>
                    </div>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '0.6rem', lineHeight: 1.7 }}>
                        Events: <span style={{ color: 'var(--text-secondary)' }}>key.created · key.revoked · sandbox.compute · key.usage</span>
                        {' · '}Header: <code style={{ color: 'var(--cyan)' }}>X-AQOE-Signature: sha256=&lt;HMAC-SHA256&gt;</code>
                    </div>
                </div>
            )}
        </div>
    );
}

function WebhooksTab() {
    const { isAuthenticated } = useAuth();
    const [keys, setKeys]         = useState<ApiKey[]>([]);
    const [stats, setStats]       = useState<WebhookStats | null>(null);
    const [events, setEvents]     = useState<WebhookEvent[]>([]);
    const [loadingKeys, setLoadingKeys]     = useState(true);
    const [loadingEvents, setLoadingEvents] = useState(true);

    const loadAll = useCallback(() => {
        setLoadingKeys(true);
        setLoadingEvents(true);
        apiClient.get('/developer/keys')
            .then(r => setKeys(Array.isArray(r.data) ? r.data : []))
            .catch(() => setKeys([]))
            .finally(() => setLoadingKeys(false));
        apiClient.get('/developer/webhooks/stats')
            .then(r => setStats(r.data))
            .catch(() => {});
        apiClient.get('/developer/webhooks/events?limit=30')
            .then(r => setEvents(Array.isArray(r.data?.events) ? r.data.events : []))
            .catch(() => setEvents([]))
            .finally(() => setLoadingEvents(false));
    }, []);

    useEffect(() => { if (isAuthenticated) loadAll(); }, [isAuthenticated, loadAll]);

    const handleWebhookSaved = (key_id: string, newUrl: string | null) => {
        setKeys(prev => prev.map(k => k.key_id === key_id ? { ...k, webhook_url: newUrl } : k));
    };

    const activeKeys = keys.filter(k => k.is_active);

    return (
        <>
            {/* Stats cards */}
            {stats && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.75rem', marginBottom: '1.5rem' }}>
                    {([
                        { label: 'DELIVERED', value: stats.delivered, color: 'var(--cyan)' },
                        { label: 'PENDING',   value: stats.pending,   color: 'var(--amber)' },
                        { label: 'FAILED',    value: stats.failed,    color: 'var(--red)' },
                        { label: 'TOTAL',     value: stats.total,     color: 'var(--text-secondary)' },
                    ] as const).map(({ label, value, color }) => (
                        <div key={label} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.85rem 1rem' }}>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.25rem' }}>{label}</div>
                            <div style={{ ...mono, fontSize: '1.4rem', fontWeight: 700, color }}>{value.toLocaleString()}</div>
                        </div>
                    ))}
                </div>
            )}

            {/* Per-key webhook config */}
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                WEBHOOK ENDPOINTS — PER KEY (click to configure)
            </div>
            {loadingKeys ? (
                <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '1.5rem', textAlign: 'center' }}>Loading...</div>
            ) : activeKeys.length === 0 ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No active API keys. Create one in the API KEYS tab first.
                </div>
            ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginBottom: '1.75rem' }}>
                    {activeKeys.map(k => (
                        <WebhookConfigRow key={k.key_id} k={k} onSaved={handleWebhookSaved} />
                    ))}
                </div>
            )}

            {/* Delivery event log */}
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                DELIVERY HISTORY (last 30)
            </div>
            {loadingEvents ? (
                <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '1.5rem', textAlign: 'center' }}>Loading...</div>
            ) : events.length === 0 ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No delivery events yet. Events are enqueued when keys trigger API calls.
                </div>
            ) : (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', overflow: 'hidden' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.68rem' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                {['EVENT', 'KEY', 'URL', 'STATUS', 'RETRIES', 'TIME'].map(h => (
                                    <th key={h} style={{ padding: '0.45rem 0.75rem', textAlign: 'left', color: 'var(--text-dim)', letterSpacing: '0.08em', fontSize: '0.58rem', fontWeight: 400 }}>{h}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {events.map(ev => (
                                <tr key={ev.id} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                                    <td style={{ padding: '0.4rem 0.75rem', color: 'var(--cyan)' }}>{ev.event_type}</td>
                                    <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-dim)' }}>{ev.key_id.slice(0, 8)}…</td>
                                    <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-secondary)', maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                        {ev.webhook_url.replace(/^https?:\/\//, '')}
                                    </td>
                                    <td style={{ padding: '0.4rem 0.75rem' }}><StatusBadge status={ev.status} /></td>
                                    <td style={{ padding: '0.4rem 0.75rem', color: ev.retry_count > 0 ? 'var(--amber)' : 'var(--text-dim)' }}>{ev.retry_count}</td>
                                    <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                                        {new Date(ev.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {/* Signature verification docs */}
            <div style={{ marginTop: '1.5rem', background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem 1.25rem' }}>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.6rem' }}>SIGNATURE VERIFICATION</div>
                <pre style={{ margin: 0, ...mono, fontSize: '0.68rem', color: 'var(--text-secondary)', lineHeight: 1.7, background: 'var(--bg-panel)', padding: '0.75rem', overflowX: 'auto' }}>
{`import hmac, hashlib

def verify(payload: bytes, header: str, secret: str) -> bool:
    sig = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(f"sha256={sig}", header)`}
                </pre>
            </div>
        </>
    );
}

// ── Tab: Quick Start ──────────────────────────────────────────────────────────

type Lang = 'python' | 'js' | 'curl';

function QuickStartTab() {
    const [lang, setLang] = useState<Lang>('python');

    const snippets: Record<Lang, string> = {
        python: `pip install aqoe

import aqoe

client = aqoe.AQOEClient(api_key="aqoe_live_YOUR_KEY")

# O(1) amplitude computation
result = client.compute(qubits=1000)
print(f"P = {result.probability:.12f}")   # 0.999999999...
print(f"Engine: {result.engine}")          # rust_native

# Batch: 1M drug candidates in 42ms
from aqoe.pharma import screen
hits = screen(library="compounds.csv", target="COX2", top=50)

# EU AI Act certificate
cert = client.certify(domain="pharma", qubits=1000)
print(cert.certificate_id)  # sha256:abc123...`,

        js: `npm install aqoe-sdk

import { AQOEClient } from 'aqoe-sdk';

const client = new AQOEClient({ apiKey: 'aqoe_live_YOUR_KEY' });

// O(1) amplitude computation
const result = await client.compute({ qubits: 1000 });
console.log(\`P = \${result.probability}\`);   // 0.999999...
console.log(\`Engine: \${result.engine}\`);     // rust_native

// Batch computation
const batch = await client.batch({
  qubits: 1000,
  targets: Array.from({ length: 100 }, (_, i) => i / 100),
});
console.log(\`Processed: \${batch.results.length} targets\`);`,

        curl: `# Set your key
KEY="aqoe_live_YOUR_KEY"
BASE="https://api.aqoe.io/api/v1"

# O(1) compute
curl -s -X POST "$BASE/optimize" \\
  -H "X-API-Key: $KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"qubits": 1000, "target": 0.5}' | jq .

# Sandbox (free, no credits consumed)
curl -s -X POST "$BASE/developer/sandbox/compute" \\
  -H "X-API-Key: aqoe_test_YOUR_TEST_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"qubits": 64, "targets": [0.3, 0.7, 0.9]}' | jq .

# List your keys
curl -s "$BASE/developer/keys" \\
  -H "Authorization: Bearer YOUR_JWT_TOKEN" | jq .`,
    };

    const langBtns: { id: Lang; label: string }[] = [
        { id: 'python', label: 'Python' },
        { id: 'js',     label: 'JavaScript' },
        { id: 'curl',   label: 'curl' },
    ];

    return (
        <>
            {/* Install & auth */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
                {[
                    { step: '1', title: 'Реєстрація', desc: 'Створіть обліковий запис та перейдіть на вкладку API KEYS' },
                    { step: '2', title: 'Отримайте ключ', desc: 'Натисніть + CREATE KEY → виберіть test для sandbox або live для production' },
                    { step: '3', title: 'Перший виклик', desc: 'Встановіть SDK та зробіть перший O(1) запит за 5 хвилин' },
                ].map(({ step, title, desc }) => (
                    <div key={step} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem' }}>
                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.15em', marginBottom: '0.3rem' }}>КРОК {step}</div>
                        <div style={{ ...mono, fontSize: '0.75rem', color: 'var(--text-primary)', fontWeight: 600, marginBottom: '0.3rem' }}>{title}</div>
                        <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>{desc}</div>
                    </div>
                ))}
            </div>

            {/* Code snippet */}
            <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', overflow: 'hidden' }}>
                {/* Lang selector */}
                <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', padding: '0.5rem 1rem', gap: '0.5rem' }}>
                    {langBtns.map(b => (
                        <button key={b.id} onClick={() => setLang(b.id)}
                            style={{ background: lang === b.id ? 'rgba(0,212,255,0.1)' : 'transparent', border: lang === b.id ? '1px solid var(--cyan)' : '1px solid transparent', color: lang === b.id ? 'var(--cyan)' : 'var(--text-dim)', ...mono, fontSize: '0.65rem', padding: '0.2rem 0.7rem', cursor: 'pointer', letterSpacing: '0.05em', transition: 'all 0.15s' }}>
                            {b.label}
                        </button>
                    ))}
                    <button onClick={() => navigator.clipboard.writeText(snippets[lang])}
                        style={{ marginLeft: 'auto', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', ...mono, fontSize: '0.6rem', padding: '0.2rem 0.6rem', cursor: 'pointer', letterSpacing: '0.08em' }}>
                        COPY
                    </button>
                </div>
                <pre style={{ margin: 0, padding: '1.25rem', overflowX: 'auto', ...mono, fontSize: '0.72rem', color: 'var(--text-secondary)', lineHeight: 1.7, background: 'var(--bg-panel)' }}>
                    {snippets[lang]}
                </pre>
            </div>

            {/* Tiers table */}
            <TiersTable />

            {/* Links */}
            <div style={{ marginTop: '1.5rem', padding: '1rem', borderTop: '1px solid var(--border-dim)' }}>
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 2 }}>
                    <span style={{ color: 'var(--text-secondary)' }}>SDK Python:</span>
                    {' '}<span style={{ color: 'var(--cyan)' }}>pip install aqoe</span>
                    {' · '}
                    <span style={{ color: 'var(--text-secondary)' }}>SDK JS:</span>
                    {' '}<span style={{ color: 'var(--cyan)' }}>npm install aqoe-sdk</span>
                    <br />
                    <span style={{ color: 'var(--text-secondary)' }}>Підтримка:</span>
                    {' '}<span style={{ color: 'var(--cyan)' }}>obukhivua@gmail.com</span>
                </div>
            </div>
        </>
    );
}

// ── Tab: Usage ────────────────────────────────────────────────────────────────

function UsageTab() {
    const { isAuthenticated } = useAuth();
    const [summary, setSummary]   = useState<UsageSummary | null>(null);
    const [byKey, setByKey]       = useState<UsageKeyRow[]>([]);
    const [loading, setLoading]   = useState(true);

    useEffect(() => {
        if (!isAuthenticated) return;
        setLoading(true);
        apiClient.get('/developer/usage')
            .then(r => {
                setSummary(r.data?.summary ?? null);
                setByKey(Array.isArray(r.data?.by_key) ? r.data.by_key : []);
            })
            .catch(() => {})
            .finally(() => setLoading(false));
    }, [isAuthenticated]);

    if (loading) {
        return <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '2rem', textAlign: 'center' }}>Loading...</div>;
    }

    return (
        <>
            {/* Summary cards */}
            {summary && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: '0.75rem', marginBottom: '1.5rem' }}>
                    {([
                        { label: 'TODAY',       value: summary.total_calls_today.toLocaleString(),  color: 'var(--cyan)' },
                        { label: 'ALL TIME',    value: summary.total_calls_total.toLocaleString(),  color: 'var(--text-secondary)' },
                        { label: 'ACTIVE KEYS', value: String(summary.active_keys_count),           color: 'var(--cyan)' },
                        { label: 'TOTAL KEYS',  value: String(summary.total_keys_count),            color: 'var(--text-dim)' },
                    ] as const).map(({ label, value, color }) => (
                        <div key={label} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.85rem 1rem' }}>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.25rem' }}>{label}</div>
                            <div style={{ ...mono, fontSize: '1.4rem', fontWeight: 700, color }}>{value}</div>
                        </div>
                    ))}
                </div>
            )}

            {summary?.peak_calls_today_key && (
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '1.25rem' }}>
                    Peak key today:{' '}
                    <span style={{ color: 'var(--cyan)' }}>{summary.peak_calls_today_key}</span>
                </div>
            )}

            {/* Per-key breakdown */}
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                USAGE BY KEY
            </div>
            {byKey.length === 0 ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2.5rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No API keys yet. Create one in the API KEYS tab.
                </div>
            ) : (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', overflow: 'hidden' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.68rem' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                {['KEY', 'ENV', 'TIER', 'TODAY', 'ALL TIME', 'LIMIT USAGE'].map(h => (
                                    <th key={h} style={{ padding: '0.45rem 0.75rem', textAlign: 'left', color: 'var(--text-dim)', letterSpacing: '0.08em', fontSize: '0.58rem', fontWeight: 400 }}>{h}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {byKey.map(row => {
                                const envColor = row.environment === 'live' ? 'var(--cyan)' : 'var(--amber)';
                                const pctColor = usagePctColor(row.usage_pct);
                                return (
                                    <tr key={row.key_id} style={{ borderBottom: '1px solid var(--border-dim)', opacity: row.is_active ? 1 : 0.45 }}>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-primary)' }}>
                                            {row.key_prefix}••••
                                            {!row.is_active && <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--red)', marginLeft: '0.4rem' }}>REVOKED</span>}
                                        </td>
                                        <td style={{ padding: '0.4rem 0.75rem', color: envColor }}>{row.environment.toUpperCase()}</td>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-dim)' }}>{row.tier}</td>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-primary)' }}>{row.calls_today.toLocaleString()}</td>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-secondary)' }}>{row.calls_total.toLocaleString()}</td>
                                        <td style={{ padding: '0.4rem 0.75rem', minWidth: '120px' }}>
                                            {row.usage_pct === null ? (
                                                <span style={{ color: 'var(--cyan)', fontSize: '0.62rem' }}>unlimited</span>
                                            ) : (
                                                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                                    <div style={{ flex: 1, height: '3px', background: 'var(--border)', borderRadius: '2px' }}>
                                                        <div style={{ width: `${Math.min(100, row.usage_pct)}%`, height: '100%', background: pctColor, borderRadius: '2px' }} />
                                                    </div>
                                                    <span style={{ fontSize: '0.6rem', color: pctColor, whiteSpace: 'nowrap' }}>{formatUsagePct(row.usage_pct)}</span>
                                                </div>
                                            )}
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            )}
        </>
    );
}

// ── Tab: Analytics ───────────────────────────────────────────────────────────

type AnalyticsPeriod = 'day' | 'week' | 'month';

function AnalyticsTab() {
    const { isAuthenticated } = useAuth();
    const [period, setPeriod]   = useState<AnalyticsPeriod>('week');
    const [data, setData]       = useState<AnalyticsData | null>(null);
    const [loading, setLoading] = useState(true);

    const load = useCallback((p: AnalyticsPeriod) => {
        setLoading(true);
        apiClient.get(`/developer/analytics?period=${p}`)
            .then(r => setData(r.data ?? null))
            .catch(() => {})
            .finally(() => setLoading(false));
    }, []);

    useEffect(() => { if (isAuthenticated) load(period); }, [isAuthenticated, period, load]);

    const handlePeriod = (p: AnalyticsPeriod) => { setPeriod(p); };

    const n_days = period === 'day' ? 1 : period === 'week' ? 7 : 30;

    const maxCalls = data ? Math.max(...data.calls_by_day.map(d => d.calls), 1) : 1;

    return (
        <>
            {/* Period selector */}
            <div style={{ display: 'flex', gap: '0.4rem', marginBottom: '1.25rem' }}>
                {(['day', 'week', 'month'] as AnalyticsPeriod[]).map(p => (
                    <button key={p} onClick={() => handlePeriod(p)}
                        style={{
                            background: period === p ? 'rgba(0,212,255,0.1)' : 'transparent',
                            border: period === p ? '1px solid var(--cyan)' : '1px solid var(--border)',
                            color: period === p ? 'var(--cyan)' : 'var(--text-dim)',
                            ...mono, fontSize: '0.65rem', padding: '0.25rem 0.9rem',
                            cursor: 'pointer', letterSpacing: '0.1em', transition: 'all 0.15s',
                        }}
                    >
                        {p.toUpperCase()}
                    </button>
                ))}
            </div>

            {loading ? (
                <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '2rem', textAlign: 'center' }}>Loading...</div>
            ) : !data ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No analytics data available.
                </div>
            ) : (
                <>
                    {/* Summary cards */}
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: '0.75rem', marginBottom: '1.5rem' }}>
                        {([
                            { label: 'TOTAL',        value: data.total_calls.toLocaleString(),    color: 'var(--cyan)' },
                            { label: 'AVG / DAY',    value: avgCallsLabel(data.total_calls, n_days), color: 'var(--text-secondary)' },
                            { label: 'SUCCESS',      value: data.success_calls.toLocaleString(), color: 'var(--cyan)' },
                            { label: 'ERRORS',       value: data.error_calls.toLocaleString(),   color: data.error_calls > 0 ? 'var(--red)' : 'var(--text-dim)' },
                            { label: 'ERROR RATE',   value: formatErrorRate(data.error_rate),    color: data.error_rate > 1 ? 'var(--amber)' : 'var(--text-dim)' },
                        ] as const).map(({ label, value, color }) => (
                            <div key={label} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.75rem 0.85rem' }}>
                                <div style={{ ...mono, fontSize: '0.53rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.2rem' }}>{label}</div>
                                <div style={{ ...mono, fontSize: '1.1rem', fontWeight: 700, color }}>{value}</div>
                            </div>
                        ))}
                    </div>

                    {/* Bar chart */}
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.5rem' }}>
                        CALLS BY {period === 'day' ? 'HOUR' : period === 'week' ? 'DAY' : 'DATE'}
                    </div>
                    <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1.25rem 1rem 0.75rem' }}>
                        <div style={{ display: 'flex', alignItems: 'flex-end', gap: period === 'month' ? '3px' : '6px', height: '80px' }}>
                            {data.calls_by_day.map((dp) => {
                                const h = barHeightPct(dp.calls, maxCalls);
                                const isToday = dp.date === new Date().toISOString().slice(0, 10);
                                return (
                                    <div key={dp.date} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0' }}>
                                        <div
                                            title={`${dp.date}: ${dp.calls.toLocaleString()} calls`}
                                            style={{
                                                width: '100%',
                                                height: `${Math.max(2, h)}%`,
                                                minHeight: '2px',
                                                background: isToday ? 'var(--cyan)' : 'rgba(0,212,255,0.35)',
                                                borderRadius: '1px 1px 0 0',
                                                transition: 'height 0.3s',
                                                cursor: 'default',
                                            }}
                                        />
                                    </div>
                                );
                            })}
                        </div>
                        {/* X-axis labels */}
                        <div style={{ display: 'flex', gap: period === 'month' ? '3px' : '6px', marginTop: '0.3rem' }}>
                            {data.calls_by_day.map((dp) => (
                                <div key={dp.date} style={{ flex: 1, textAlign: 'center', ...mono, fontSize: '0.5rem', color: 'var(--text-dim)', overflow: 'hidden' }}>
                                    {period === 'month' ? formatPeriodLabel(dp.date, 'month') : formatPeriodLabel(dp.date, 'week')}
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Top endpoints */}
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', margin: '1.25rem 0 0.5rem' }}>
                        TOP ENDPOINTS
                    </div>
                    <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', overflow: 'hidden' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.68rem' }}>
                            <thead>
                                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                    {['ENDPOINT', 'CALLS', 'SHARE'].map(h => (
                                        <th key={h} style={{ padding: '0.4rem 0.75rem', textAlign: 'left', color: 'var(--text-dim)', letterSpacing: '0.08em', fontSize: '0.58rem', fontWeight: 400 }}>{h}</th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody>
                                {data.top_endpoints.map(ep => (
                                    <tr key={ep.endpoint} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--cyan)' }}>{ep.endpoint}</td>
                                        <td style={{ padding: '0.4rem 0.75rem', color: 'var(--text-primary)' }}>{ep.calls.toLocaleString()}</td>
                                        <td style={{ padding: '0.4rem 0.75rem' }}>
                                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                                                <div style={{ width: '60px', height: '3px', background: 'var(--border)', borderRadius: '2px' }}>
                                                    <div style={{ width: `${ep.pct}%`, height: '100%', background: 'var(--cyan)', borderRadius: '2px' }} />
                                                </div>
                                                <span style={{ color: 'var(--text-dim)', fontSize: '0.62rem' }}>{ep.pct}%</span>
                                            </div>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </>
            )}
        </>
    );
}

// ── Tab: Marketplace ──────────────────────────────────────────────────────────

function MarketplaceTab() {
    const [items, setItems]           = useState<MarketplaceItem[]>([]);
    const [categories, setCategories] = useState<string[]>([]);
    const [category, setCategory]     = useState('all');
    const [search, setSearch]         = useState('');
    const [loading, setLoading]       = useState(true);
    const [copied, setCopied]         = useState<string | null>(null);

    useEffect(() => {
        setLoading(true);
        apiClient.get('/developer/marketplace')
            .then(r => {
                setItems(Array.isArray(r.data?.items) ? r.data.items : []);
                setCategories(Array.isArray(r.data?.categories) ? r.data.categories : ['all']);
            })
            .catch(() => {})
            .finally(() => setLoading(false));
    }, []);

    const visible = filterMarketplaceItems(items, category, search);

    const handleCopy = (cmd: string, id: string) => {
        navigator.clipboard.writeText(cmd);
        setCopied(id);
        setTimeout(() => setCopied(null), 1500);
    };

    return (
        <>
            {/* Filter + Search bar */}
            <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.25rem', flexWrap: 'wrap', alignItems: 'center' }}>
                <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                    {categories.map(cat => (
                        <button
                            key={cat}
                            onClick={() => setCategory(cat)}
                            style={{
                                background: category === cat ? 'rgba(0,212,255,0.1)' : 'transparent',
                                border: category === cat ? '1px solid var(--cyan)' : '1px solid var(--border)',
                                color: category === cat ? 'var(--cyan)' : 'var(--text-dim)',
                                ...mono, fontSize: '0.62rem', padding: '0.25rem 0.75rem',
                                cursor: 'pointer', letterSpacing: '0.06em', transition: 'all 0.15s',
                            }}
                        >
                            {cat === 'all' ? 'ALL' : cat.toUpperCase()}
                        </button>
                    ))}
                </div>
                <input
                    type="text"
                    placeholder="Search integrations..."
                    value={search}
                    onChange={e => setSearch(e.target.value)}
                    style={{ flex: 1, minWidth: '160px', background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.7rem', padding: '0.35rem 0.6rem', outline: 'none' }}
                />
            </div>

            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.75rem' }}>
                {visible.length} INTEGRATION{visible.length !== 1 ? 'S' : ''}
            </div>

            {loading ? (
                <div style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-dim)', padding: '2rem', textAlign: 'center' }}>Loading...</div>
            ) : visible.length === 0 ? (
                <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '2.5rem', textAlign: 'center', ...mono, fontSize: '0.72rem', color: 'var(--text-dim)' }}>
                    No integrations match your filter.
                </div>
            ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '0.75rem' }}>
                    {visible.map(item => {
                        const catColor = categoryBadgeColor(item.category);
                        const isStable = item.status === 'stable';
                        return (
                            <div key={item.id} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '1rem 1.1rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                                {/* Header */}
                                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '0.5rem' }}>
                                    <div style={{ ...mono, fontSize: '0.78rem', color: 'var(--text-primary)', fontWeight: 600 }}>{item.name}</div>
                                    <div style={{ display: 'flex', gap: '0.3rem', flexShrink: 0 }}>
                                        <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: 'transparent', color: catColor, border: `1px solid ${catColor}`, letterSpacing: '0.05em' }}>
                                            {item.category === 'Lab Integration' ? 'LAB' : item.category.toUpperCase()}
                                        </span>
                                        <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: isStable ? 'rgba(0,212,255,0.06)' : 'rgba(245,158,11,0.06)', color: isStable ? 'var(--cyan)' : 'var(--amber)', border: `1px solid ${isStable ? 'var(--cyan)' : 'var(--amber)'}`, letterSpacing: '0.05em' }}>
                                            {item.status.toUpperCase()}
                                        </span>
                                    </div>
                                </div>

                                {/* Description */}
                                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
                                    {item.description}
                                </div>

                                {/* Install command */}
                                {item.install_cmd && (
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.3rem 0.6rem' }}>
                                        <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-secondary)', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                            {item.install_cmd}
                                        </span>
                                        <button
                                            onClick={() => handleCopy(item.install_cmd, item.id)}
                                            style={{ background: 'none', border: 'none', color: copied === item.id ? 'var(--cyan)' : 'var(--text-dim)', ...mono, fontSize: '0.6rem', cursor: 'pointer', padding: '0 0.2rem', flexShrink: 0 }}
                                        >
                                            {copied === item.id ? '✓' : 'COPY'}
                                        </button>
                                    </div>
                                )}

                                {/* Footer: tests count + tags */}
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 'auto', paddingTop: '0.3rem' }}>
                                    <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                                        {item.tests_count} tests
                                    </span>
                                    <div style={{ display: 'flex', gap: '0.2rem', flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                                        {item.tags.slice(0, 3).map(tag => (
                                            <span key={tag} style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', background: 'var(--bg-panel)', padding: '0.05rem 0.3rem', border: '1px solid var(--border-dim)' }}>
                                                {tag}
                                            </span>
                                        ))}
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}
        </>
    );
}

function TiersTable() {
    const [tiers, setTiers] = useState<TierInfo[]>([]);
    useEffect(() => {
        apiClient.get('/developer/tiers')
            .then(r => setTiers(Array.isArray(r.data?.tiers) ? r.data.tiers : []))
            .catch(() => {});
    }, []);

    if (tiers.length === 0) return null;

    return (
        <>
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', margin: '1.5rem 0 0.5rem' }}>ТАРИФИ</div>
            <div style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', overflow: 'hidden' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.7rem' }}>
                    <thead>
                        <tr style={{ borderBottom: '1px solid var(--border)' }}>
                            {['TIER', 'REQ/MIN', 'REQ/DAY', 'ЦІНА'].map(h => (
                                <th key={h} style={{ padding: '0.5rem 1rem', textAlign: 'left', color: 'var(--text-dim)', letterSpacing: '0.1em', fontSize: '0.6rem', fontWeight: 400 }}>{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {tiers.map(t => (
                            <tr key={t.tier} style={{ borderBottom: '1px solid var(--border-dim)' }}>
                                <td style={{ padding: '0.5rem 1rem', color: 'var(--cyan)' }}>{t.tier.toUpperCase()}</td>
                                <td style={{ padding: '0.5rem 1rem', color: 'var(--text-primary)' }}>{t.rate_limit_rpm}</td>
                                <td style={{ padding: '0.5rem 1rem', color: 'var(--text-primary)' }}>
                                    {t.daily_call_limit === 0 || t.daily_call_limit === 'unlimited' ? '∞' : Number(t.daily_call_limit).toLocaleString()}
                                </td>
                                <td style={{ padding: '0.5rem 1rem', color: 'var(--text-secondary)' }}>
                                    {t.price_usd_mo === -1 || t.price_usd_mo === 'contact' ? 'контракт' : t.price_usd_mo === 0 ? 'безкоштовно' : `$${t.price_usd_mo}/мс`}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </>
    );
}

// ── Tab: Changelog ────────────────────────────────────────────────────────────

type ChangelogEntry = {
    id: string; version: string; date: string; category: string;
    title: string; description: string; affected_endpoints: string[];
};

function ChangelogTab() {
    const [entries, setEntries]       = useState<ChangelogEntry[]>([]);
    const [loading, setLoading]       = useState(true);
    const [activeCat, setActiveCat]   = useState('all');

    useEffect(() => {
        fetch('/api/v1/developer/changelog')
            .then(r => r.ok ? r.json() : { entries: [] })
            .then(d => setEntries(d.entries ?? []))
            .finally(() => setLoading(false));
    }, []);

    const categories = ['all', 'feat', 'fix', 'breaking', 'deprecation'];
    const visible = filterChangelog(entries, activeCat);

    return (
        <>
            <div style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '1rem' }}>
                AQOE API — RELEASE HISTORY
            </div>

            {/* Category filter */}
            <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem', flexWrap: 'wrap' }}>
                {categories.map(c => (
                    <button
                        key={c}
                        onClick={() => setActiveCat(c)}
                        style={{
                            ...mono, fontSize: '0.6rem', letterSpacing: '0.1em',
                            background: activeCat === c ? changelogCategoryColor(c === 'all' ? 'feat' : c) : 'var(--surface)',
                            color: activeCat === c ? (c === 'all' ? '#000' : '#000') : 'var(--text-dim)',
                            border: `1px solid ${activeCat === c ? changelogCategoryColor(c === 'all' ? 'feat' : c) : 'var(--border)'}`,
                            borderRadius: '3px', padding: '0.25rem 0.65rem', cursor: 'pointer',
                            textTransform: 'uppercase',
                        }}
                    >
                        {c === 'all' ? 'All' : changelogCategoryLabel(c)}
                    </button>
                ))}
            </div>

            {loading ? (
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
            ) : visible.length === 0 ? (
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>No entries for this filter.</div>
            ) : (
                <div style={{ position: 'relative' }}>
                    {/* Timeline line */}
                    <div style={{ position: 'absolute', left: '68px', top: 0, bottom: 0, width: '1px', background: 'var(--border)' }} />

                    {visible.map((e, idx) => (
                        <div key={e.id} style={{ display: 'flex', gap: '1.25rem', marginBottom: '1.5rem', position: 'relative' }}>
                            {/* Date + version */}
                            <div style={{ minWidth: '60px', textAlign: 'right', paddingTop: '2px' }}>
                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>{formatChangelogDate(e.date)}</div>
                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--cyan)', marginTop: '2px' }}>v{e.version}</div>
                            </div>

                            {/* Dot on timeline */}
                            <div style={{ position: 'absolute', left: '62px', top: '6px', width: '13px', height: '13px', borderRadius: '50%', background: changelogCategoryColor(e.category), border: '2px solid var(--bg)', zIndex: 1 }} />

                            {/* Content */}
                            <div style={{ flex: 1, paddingLeft: '1.5rem', background: 'var(--surface)', border: `1px solid var(--border)`, borderRadius: '6px', padding: '0.85rem 1rem' }}>
                                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.4rem' }}>
                                    <span style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.1em', color: changelogCategoryColor(e.category), background: 'var(--bg)', border: `1px solid ${changelogCategoryColor(e.category)}`, borderRadius: '3px', padding: '0.1rem 0.4rem' }}>
                                        {changelogCategoryLabel(e.category).toUpperCase()}
                                    </span>
                                    <span style={{ ...mono, fontSize: '0.7rem', fontWeight: 600, color: 'var(--text)' }}>{e.title}</span>
                                </div>
                                <p style={{ ...mono, fontSize: '0.62rem', color: 'var(--text-dim)', margin: '0 0 0.5rem', lineHeight: 1.6 }}>{e.description}</p>
                                <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                                    {e.affected_endpoints.map(ep => (
                                        <code key={ep} style={{ ...mono, fontSize: '0.55rem', color: 'var(--cyan)', background: 'var(--bg)', borderRadius: '3px', padding: '0.1rem 0.4rem' }}>{ep}</code>
                                    ))}
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </>
    );
}

// ── Tab: Partner ──────────────────────────────────────────────────────────────

const _TIER_DESCRIPTIONS: Record<string, string> = {
    integration: 'API access + public listing + community support',
    solution:    'Co-marketing + Dedicated Slack + custom endpoints',
    premier:     'SLA 99.9% + joint sales + custom pricing',
    oem:         'White-label license + custom IP terms + NDA',
};

type PartnerApp = {
    id: string; user_id: string; partner_tier: string; company_name: string;
    website: string; use_case: string; estimated_monthly_calls: number;
    status: string; review_reason: string; benefits: string[];
    rev_share_pct: number; created_at: string; reviewed_at: string | null;
};

function PartnerTab() {
    const { token } = useAuth();
    const [app, setApp]           = useState<PartnerApp | null>(null);
    const [notFound, setNotFound] = useState(false);
    const [loading, setLoading]   = useState(true);
    const [saving, setSaving]     = useState(false);
    const [tier, setTier]         = useState('integration');
    const [company, setCompany]   = useState('');
    const [website, setWebsite]   = useState('https://');
    const [useCase, setUseCase]   = useState('');
    const [estCalls, setEstCalls] = useState('0');
    const [err, setErr]           = useState('');

    const hdr = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

    async function load() {
        setLoading(true);
        try {
            const r = await fetch('/api/v1/developer/partners/status', { headers: hdr });
            if (r.status === 404) { setNotFound(true); setApp(null); }
            else if (r.ok) { setApp(await r.json()); setNotFound(false); }
        } finally { setLoading(false); }
    }
    useEffect(() => { load(); }, []);

    async function apply() {
        setErr('');
        if (!validatePartnerApplication(company, website, useCase)) {
            setErr('Company (≥2 chars), valid website URL, and use case (≥10 chars) are required.');
            return;
        }
        setSaving(true);
        try {
            const r = await fetch('/api/v1/developer/partners/apply', {
                method: 'POST', headers: hdr,
                body: JSON.stringify({ partner_tier: tier, company_name: company, website, use_case: useCase, estimated_monthly_calls: parseInt(estCalls) || 0 }),
            });
            if (r.ok) { await load(); }
            else { const d = await r.json(); setErr(d.detail ?? 'Error'); }
        } finally { setSaving(false); }
    }

    if (loading) return <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', padding: '2rem', textAlign: 'center' }}>Loading…</div>;

    // ── Approved ──
    if (app?.status === 'approved') return (
        <div style={{ background: 'var(--surface)', border: '1px solid var(--cyan)', borderRadius: '8px', padding: '1.75rem' }}>
            <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.2em', color: 'var(--cyan)', marginBottom: '0.5rem' }}>VERIFIED PARTNER</div>
            <div style={{ ...mono, fontSize: '1.1rem', fontWeight: 700, color: 'var(--cyan)', marginBottom: '0.25rem' }}>{partnerTierLabel(app.partner_tier)}</div>
            <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', marginBottom: '1.25rem' }}>{app.company_name} · {app.website}</div>
            <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
                <div style={{ ...mono, fontSize: '1.2rem', fontWeight: 700, color: 'var(--cyan)' }}>{app.rev_share_pct}%</div>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', alignSelf: 'center' }}>Revenue Share on Marketplace GMV</div>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                {app.benefits.map(b => (
                    <span key={b} style={{ ...mono, fontSize: '0.6rem', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.2rem 0.5rem', color: 'var(--text)' }}>{b}</span>
                ))}
            </div>
        </div>
    );

    // ── Pending ──
    if (app?.status === 'pending') return (
        <div style={{ background: 'var(--surface)', border: '1px solid var(--amber)', borderRadius: '8px', padding: '1.75rem' }}>
            <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.2em', color: 'var(--amber)', marginBottom: '0.5rem' }}>APPLICATION PENDING REVIEW</div>
            <div style={{ ...mono, fontSize: '0.9rem', color: 'var(--text)', marginBottom: '1rem' }}>{app.company_name}</div>
            {[
                ['Tier',    partnerTierLabel(app.partner_tier)],
                ['Website', app.website],
                ['Est. calls/mo', app.estimated_monthly_calls.toLocaleString()],
                ['Submitted', new Date(app.created_at).toLocaleDateString()],
            ].map(([k, v]) => (
                <div key={String(k)} style={{ display: 'flex', gap: '1rem', marginBottom: '0.35rem' }}>
                    <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', minWidth: '110px' }}>{k}</span>
                    <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text)' }}>{v}</span>
                </div>
            ))}
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginTop: '1rem' }}>
                Typical review time: 2–5 business days.
            </div>
        </div>
    );

    // ── Rejected ──
    if (app?.status === 'rejected') return (
        <div>
            <div style={{ background: 'var(--surface)', border: '1px solid #ef4444', borderRadius: '8px', padding: '1.25rem', marginBottom: '1.5rem' }}>
                <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.2em', color: '#ef4444', marginBottom: '0.4rem' }}>APPLICATION NOT APPROVED</div>
                {app.review_reason && <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)' }}>{app.review_reason}</div>}
            </div>
            {_renderApplyForm()}
        </div>
    );

    // ── No application ──
    function _renderApplyForm() {
        return (
            <>
                {/* Tier cards */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
                    {(['integration', 'solution', 'premier', 'oem'] as const).map(t => (
                        <div
                            key={t}
                            onClick={() => setTier(t)}
                            style={{ background: 'var(--surface)', border: `1px solid ${tier === t ? 'var(--cyan)' : 'var(--border)'}`, borderRadius: '6px', padding: '1rem', cursor: 'pointer' }}
                        >
                            <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.15em', color: tier === t ? 'var(--cyan)' : 'var(--text-dim)', marginBottom: '0.3rem', textTransform: 'uppercase' }}>{t}</div>
                            <div style={{ ...mono, fontSize: '1rem', fontWeight: 700, color: tier === t ? 'var(--cyan)' : 'var(--text)' }}>{partnerTierRevShare(t)}%</div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.25rem' }}>{_TIER_DESCRIPTIONS[t]}</div>
                        </div>
                    ))}
                </div>

                {/* Application form */}
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1.25rem' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', letterSpacing: '0.15em', color: 'var(--text-dim)', marginBottom: '1rem' }}>APPLY — {partnerTierLabel(tier)}</div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>COMPANY NAME</div>
                            <input value={company} onChange={e => setCompany(e.target.value)} placeholder="Acme Labs" style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px', boxSizing: 'border-box' }} />
                        </div>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>WEBSITE</div>
                            <input value={website} onChange={e => setWebsite(e.target.value)} placeholder="https://acmelabs.com" style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px', boxSizing: 'border-box' }} />
                        </div>
                    </div>
                    <div style={{ marginBottom: '0.75rem' }}>
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>USE CASE (min 10 chars)</div>
                        <textarea value={useCase} onChange={e => setUseCase(e.target.value)} rows={3} placeholder="Describe how you will use AQOE API in your product..." style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px', resize: 'vertical', boxSizing: 'border-box' }} />
                    </div>
                    <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end' }}>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>EST. CALLS/MONTH</div>
                            <input type="number" value={estCalls} onChange={e => setEstCalls(e.target.value)} min={0} style={{ width: '130px', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px' }} />
                        </div>
                        <button onClick={apply} disabled={saving} style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.1em', background: 'var(--cyan)', color: '#000', border: 'none', borderRadius: '4px', padding: '0.45rem 1.1rem', cursor: 'pointer', opacity: saving ? 0.5 : 1 }}>
                            {saving ? 'SUBMITTING…' : 'APPLY NOW'}
                        </button>
                    </div>
                    {err && <div style={{ ...mono, fontSize: '0.62rem', color: '#ef4444', marginTop: '0.5rem' }}>{err}</div>}
                </div>
            </>
        );
    }

    return notFound ? _renderApplyForm() : null;
}

// ── Tab: Notifications ────────────────────────────────────────────────────────

type NotifRule = {
    id: string;
    trigger_type: string;
    threshold: number;
    channel: string;
    destination: string;
    enabled: boolean;
    created_at: string;
};

function NotificationsTab() {
    const { token } = useAuth();
    const [rules, setRules]           = useState<NotifRule[]>([]);
    const [loading, setLoading]       = useState(true);
    const [saving, setSaving]         = useState(false);
    const [trigger, setTrigger]       = useState('usage_pct');
    const [threshold, setThreshold]   = useState('80');
    const [channel, setChannel]       = useState('email');
    const [destination, setDest]      = useState('');
    const [err, setErr]               = useState('');

    const hdr = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };

    async function load() {
        setLoading(true);
        try {
            const r = await fetch('/api/v1/developer/notifications', { headers: hdr });
            if (r.ok) setRules((await r.json()).rules);
        } finally { setLoading(false); }
    }
    useEffect(() => { load(); }, []);

    async function create() {
        setErr('');
        if (!validateDestination(channel, destination)) {
            setErr(channel === 'email' ? 'Invalid email address.' : 'Invalid URL (must start with http/https).');
            return;
        }
        setSaving(true);
        try {
            const r = await fetch('/api/v1/developer/notifications', {
                method: 'POST', headers: hdr,
                body: JSON.stringify({ trigger_type: trigger, threshold: parseFloat(threshold), channel, destination }),
            });
            if (r.ok) { setDest(''); setThreshold('80'); await load(); }
            else { const d = await r.json(); setErr(d.detail ?? 'Error'); }
        } finally { setSaving(false); }
    }

    async function toggle(id: string) {
        await fetch(`/api/v1/developer/notifications/${id}/toggle`, { method: 'PUT', headers: hdr });
        await load();
    }

    async function remove(id: string) {
        await fetch(`/api/v1/developer/notifications/${id}`, { method: 'DELETE', headers: hdr });
        await load();
    }

    const severityColor: Record<string, string> = {
        info:     'var(--cyan)',
        warning:  'var(--amber)',
        critical: '#ef4444',
    };

    return (
        <>
            <div style={{ marginBottom: '1.5rem' }}>
                <div style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '1rem' }}>
                    ALERT RULES — отримуйте сповіщення при досягненні порогу
                </div>

                {/* Create form */}
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '6px', padding: '1.25rem', marginBottom: '1.5rem' }}>
                    <div style={{ ...mono, fontSize: '0.6rem', letterSpacing: '0.15em', color: 'var(--text-dim)', marginBottom: '1rem' }}>
                        + NEW ALERT RULE
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem', marginBottom: '0.75rem' }}>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>TRIGGER</div>
                            <select
                                value={trigger} onChange={e => setTrigger(e.target.value)}
                                style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px' }}
                            >
                                <option value="usage_pct">Usage %</option>
                                <option value="error_rate">Error Rate</option>
                                <option value="daily_limit">Daily Limit</option>
                                <option value="calls_spike">Calls Spike</option>
                            </select>
                        </div>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>
                                THRESHOLD {trigger === 'calls_spike' ? '(calls)' : '(%)'}
                            </div>
                            <input
                                type="number" value={threshold}
                                onChange={e => setThreshold(e.target.value)}
                                min={0} max={trigger === 'calls_spike' ? 1000000 : 100}
                                style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px', boxSizing: 'border-box' }}
                            />
                        </div>
                        <div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>CHANNEL</div>
                            <select
                                value={channel} onChange={e => setChannel(e.target.value)}
                                style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px' }}
                            >
                                <option value="email">Email</option>
                                <option value="webhook">Webhook</option>
                            </select>
                        </div>
                    </div>
                    <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end' }}>
                        <div style={{ flex: 1 }}>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>
                                {channel === 'email' ? 'EMAIL ADDRESS' : 'WEBHOOK URL'}
                            </div>
                            <input
                                type="text" value={destination}
                                onChange={e => setDest(e.target.value)}
                                placeholder={channel === 'email' ? 'alerts@example.com' : 'https://example.com/hook'}
                                style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', ...mono, fontSize: '0.7rem', padding: '0.4rem 0.5rem', borderRadius: '4px', boxSizing: 'border-box' }}
                            />
                        </div>
                        <button
                            onClick={create} disabled={saving || !destination}
                            style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.1em', background: 'var(--cyan)', color: '#000', border: 'none', borderRadius: '4px', padding: '0.45rem 1.1rem', cursor: 'pointer', opacity: saving || !destination ? 0.5 : 1 }}
                        >
                            {saving ? 'SAVING…' : 'ADD RULE'}
                        </button>
                    </div>
                    {err && <div style={{ ...mono, fontSize: '0.62rem', color: '#ef4444', marginTop: '0.5rem' }}>{err}</div>}
                </div>

                {/* Rules list */}
                {loading ? (
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
                ) : rules.length === 0 ? (
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>
                        No alert rules yet. Add one above.
                    </div>
                ) : (
                    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                {['TRIGGER', 'THRESHOLD', 'CHANNEL', 'DESTINATION', 'STATUS', ''].map(h => (
                                    <th key={h} style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.12em', color: 'var(--text-dim)', padding: '0.5rem 0.75rem', textAlign: 'left', fontWeight: 400 }}>{h}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {rules.map(r => {
                                const sev = notificationSeverity(r.trigger_type);
                                return (
                                    <tr key={r.id} style={{ borderBottom: '1px solid var(--border)', opacity: r.enabled ? 1 : 0.45 }}>
                                        <td style={{ padding: '0.65rem 0.75rem' }}>
                                            <span style={{ ...mono, fontSize: '0.65rem', color: severityColor[sev] }}>
                                                {triggerTypeLabel(r.trigger_type)}
                                            </span>
                                        </td>
                                        <td style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)', padding: '0.65rem 0.75rem' }}>
                                            {thresholdDisplay(r.trigger_type, r.threshold)}
                                        </td>
                                        <td style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', padding: '0.65rem 0.75rem', textTransform: 'uppercase' }}>
                                            {r.channel}
                                        </td>
                                        <td style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.65rem 0.75rem', maxWidth: '180px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                            {r.destination}
                                        </td>
                                        <td style={{ padding: '0.65rem 0.75rem' }}>
                                            <button
                                                onClick={() => toggle(r.id)}
                                                style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.1em', background: r.enabled ? 'var(--cyan)' : 'var(--surface)', color: r.enabled ? '#000' : 'var(--text-dim)', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.2rem 0.5rem', cursor: 'pointer' }}
                                            >
                                                {r.enabled ? 'ON' : 'OFF'}
                                            </button>
                                        </td>
                                        <td style={{ padding: '0.65rem 0.75rem' }}>
                                            <button
                                                onClick={() => remove(r.id)}
                                                style={{ ...mono, fontSize: '0.55rem', background: 'none', border: 'none', color: '#ef4444', cursor: 'pointer' }}
                                            >
                                                ✕
                                            </button>
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                )}
            </div>
        </>
    );
}

// ── Tab: Rate Limits ──────────────────────────────────────────────────────────

interface RateLimitItem {
    key_id: string;
    key_prefix: string;
    name: string;
    tier: string;
    tier_rpm: number;
    tier_daily: number;
    override_rpm: number | null;
    override_daily: number | null;
    effective_rpm: number;
    effective_daily: number;
    note: string;
    has_override: boolean;
}

interface RateLimitPreset {
    preset_id: string;
    label: string;
    rpm: number;
    daily: number;
    description: string;
}

function RateLimitsTab() {
    const { isAuthenticated } = useAuth();
    const [items, setItems]       = useState<RateLimitItem[]>([]);
    const [presets, setPresets]   = useState<RateLimitPreset[]>([]);
    const [loading, setLoading]   = useState(true);
    const [editing, setEditing]   = useState<string | null>(null);
    const [editRpm, setEditRpm]   = useState('');
    const [editDaily, setEditDaily] = useState('');
    const [editNote, setEditNote] = useState('');
    const [saving, setSaving]     = useState(false);

    const load = useCallback(() => {
        setLoading(true);
        Promise.all([
            apiClient.get('/developer/rate-limits'),
            apiClient.get('/developer/rate-limits/presets'),
        ])
            .then(([r1, r2]) => {
                setItems(Array.isArray(r1.data?.items) ? r1.data.items : []);
                setPresets(Array.isArray(r2.data?.presets) ? r2.data.presets : []);
            })
            .catch(() => {})
            .finally(() => setLoading(false));
    }, []);

    useEffect(() => { if (isAuthenticated) load(); }, [isAuthenticated, load]);

    const startEdit = (item: RateLimitItem) => {
        setEditing(item.key_id);
        setEditRpm(String(item.effective_rpm));
        setEditDaily(String(item.effective_daily));
        setEditNote(item.note);
    };

    const applyPreset = (p: RateLimitPreset) => {
        setEditRpm(String(p.rpm || 10));
        setEditDaily(String(p.daily));
    };

    const save = async (keyId: string) => {
        setSaving(true);
        try {
            await apiClient.put(`/developer/rate-limits/${keyId}`, {
                rpm: parseInt(editRpm) || 10,
                daily_limit: parseInt(editDaily) || 0,
                note: editNote,
            });
            setEditing(null);
            load();
        } catch { /* ignore */ } finally { setSaving(false); }
    };

    const clearOverride = async (keyId: string) => {
        try {
            await apiClient.delete(`/developer/rate-limits/${keyId}`);
            load();
        } catch { /* ignore */ }
    };

    return (
        <>
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '1rem' }}>
                PER-KEY RATE LIMITS
            </div>

            {/* Presets legend */}
            {presets.length > 0 && (
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1.5rem' }}>
                    {presets.filter(p => p.preset_id !== 'custom').map(p => (
                        <div key={p.preset_id} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.4rem 0.75rem' }}>
                            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--cyan)', letterSpacing: '0.1em' }}>{p.label.toUpperCase()}</div>
                            <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)' }}>{formatRpm(p.rpm)} · {formatDailyLimit(p.daily)}</div>
                        </div>
                    ))}
                </div>
            )}

            {loading ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', padding: '2rem 0' }}>loading…</div>
            ) : items.length === 0 ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', padding: '2rem 0' }}>
                    No active keys. Create a key in the API KEYS tab first.
                </div>
            ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                    {items.map(item => (
                        <div key={item.key_id} style={{ background: 'var(--bg-elevated)', border: `1px solid ${item.has_override ? 'var(--cyan)' : 'var(--border)'}`, padding: '1rem 1.25rem' }}>
                            {/* Key header */}
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
                                <span style={{ ...mono, fontSize: '0.72rem', color: 'var(--text-primary)', fontWeight: 600 }}>
                                    {item.key_prefix}••••
                                </span>
                                <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{item.name}</span>
                                <span style={{ ...mono, fontSize: '0.55rem', padding: '0.1rem 0.4rem', background: item.has_override ? 'rgba(0,212,255,0.1)' : 'var(--bg-panel)', color: item.has_override ? 'var(--cyan)' : 'var(--text-dim)', border: `1px solid ${item.has_override ? 'var(--cyan)' : 'var(--border)'}`, letterSpacing: '0.1em' }}>
                                    {overrideBadgeLabel(item.has_override)}
                                </span>
                            </div>

                            {/* Limits display */}
                            {editing !== item.key_id ? (
                                <>
                                    <div style={{ display: 'flex', gap: '2rem', marginBottom: '0.75rem', flexWrap: 'wrap' }}>
                                        <div>
                                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.2rem' }}>EFFECTIVE RPM</div>
                                            <div style={{ ...mono, fontSize: '0.9rem', color: rpmUsageColor(item.effective_rpm, item.tier_rpm), fontWeight: 700 }}>
                                                {formatRpm(item.effective_rpm)}
                                            </div>
                                            {item.has_override && (
                                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                                    tier default: {formatRpm(item.tier_rpm)}
                                                </div>
                                            )}
                                        </div>
                                        <div>
                                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.2rem' }}>DAILY LIMIT</div>
                                            <div style={{ ...mono, fontSize: '0.9rem', color: 'var(--text-primary)', fontWeight: 700 }}>
                                                {formatDailyLimit(item.effective_daily)}
                                            </div>
                                            {item.has_override && (
                                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                                    tier default: {formatDailyLimit(item.tier_daily)}
                                                </div>
                                            )}
                                        </div>
                                        {item.note && (
                                            <div>
                                                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.2rem' }}>NOTE</div>
                                                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>{item.note}</div>
                                            </div>
                                        )}
                                    </div>
                                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                                        <button onClick={() => startEdit(item)} style={{ ...mono, fontSize: '0.6rem', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.3rem 0.8rem', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                            CUSTOMIZE
                                        </button>
                                        {item.has_override && (
                                            <button onClick={() => clearOverride(item.key_id)} style={{ ...mono, fontSize: '0.6rem', background: 'none', border: '1px solid var(--border)', color: '#ef4444', padding: '0.3rem 0.8rem', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                                RESET TO TIER
                                            </button>
                                        )}
                                    </div>
                                </>
                            ) : (
                                /* Edit form */
                                <div>
                                    {/* Preset quick-apply */}
                                    <div style={{ marginBottom: '0.75rem' }}>
                                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.12em', marginBottom: '0.4rem' }}>PRESETS</div>
                                        <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                                            {presets.filter(p => p.preset_id !== 'custom').map(p => (
                                                <button key={p.preset_id} onClick={() => applyPreset(p)} style={{ ...mono, fontSize: '0.55rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.2rem 0.6rem', cursor: 'pointer' }}>
                                                    {p.label}
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end', marginBottom: '0.75rem' }}>
                                        <div>
                                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>RPM</div>
                                            <input type="number" value={editRpm} min={1} onChange={e => setEditRpm(e.target.value)}
                                                style={{ width: '90px', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.35rem 0.5rem', outline: 'none' }} />
                                        </div>
                                        <div>
                                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>DAILY (0=unlimited)</div>
                                            <input type="number" value={editDaily} min={0} onChange={e => setEditDaily(e.target.value)}
                                                style={{ width: '110px', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.35rem 0.5rem', outline: 'none' }} />
                                        </div>
                                        <div style={{ flex: 1, minWidth: '140px' }}>
                                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>NOTE</div>
                                            <input type="text" value={editNote} placeholder="optional" onChange={e => setEditNote(e.target.value)}
                                                style={{ width: '100%', background: 'var(--bg-panel)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.72rem', padding: '0.35rem 0.5rem', outline: 'none' }} />
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                                        <button onClick={() => save(item.key_id)} disabled={saving} style={{ ...mono, fontSize: '0.6rem', background: 'rgba(0,212,255,0.1)', border: '1px solid var(--cyan)', color: 'var(--cyan)', padding: '0.3rem 1rem', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                            {saving ? '...' : 'SAVE'}
                                        </button>
                                        <button onClick={() => setEditing(null)} style={{ ...mono, fontSize: '0.6rem', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.3rem 0.8rem', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                            CANCEL
                                        </button>
                                    </div>
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            )}
        </>
    );
}

// ── Tab: Logs ─────────────────────────────────────────────────────────────────

interface LogEntry {
    id: string;
    timestamp: string;
    key_id: string;
    key_prefix: string;
    method: string;
    endpoint: string;
    status_code: number;
    latency_ms: number;
    user_agent: string;
}

function LogsTab() {
    const { isAuthenticated } = useAuth();
    const [entries, setEntries]       = useState<LogEntry[]>([]);
    const [loading, setLoading]       = useState(true);
    const [filterStatus, setFilterStatus] = useState<'all' | 'success' | 'error'>('all');
    const [filterKey, setFilterKey]   = useState('');
    const [keys, setKeys]             = useState<{ key_id: string; key_prefix: string; name: string }[]>([]);

    const load = useCallback((status: string, keyId: string) => {
        setLoading(true);
        const params = new URLSearchParams({ status, limit: '100' });
        if (keyId) params.set('key_id', keyId);
        apiClient.get(`/developer/logs?${params}`)
            .then(r => setEntries(Array.isArray(r.data?.entries) ? r.data.entries : []))
            .catch(() => setEntries([]))
            .finally(() => setLoading(false));
    }, []);

    useEffect(() => {
        if (!isAuthenticated) return;
        apiClient.get('/developer/keys')
            .then(r => setKeys(Array.isArray(r.data) ? r.data : []))
            .catch(() => {});
    }, [isAuthenticated]);

    useEffect(() => {
        if (isAuthenticated) load(filterStatus, filterKey);
    }, [isAuthenticated, filterStatus, filterKey, load]);

    return (
        <>
            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '1rem' }}>
                API REQUEST LOG
            </div>

            {/* Filters */}
            <div style={{ display: 'flex', gap: '0.75rem', marginBottom: '1.25rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                <div>
                    <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>STATUS</div>
                    <div style={{ display: 'flex', gap: 0 }}>
                        {(['all', 'success', 'error'] as const).map(s => (
                            <button key={s} onClick={() => setFilterStatus(s)} style={{
                                ...mono, fontSize: '0.6rem', letterSpacing: '0.08em',
                                background: filterStatus === s ? 'rgba(0,212,255,0.12)' : 'var(--bg-elevated)',
                                border: `1px solid ${filterStatus === s ? 'var(--cyan)' : 'var(--border)'}`,
                                color: filterStatus === s ? 'var(--cyan)' : 'var(--text-dim)',
                                padding: '0.3rem 0.8rem', cursor: 'pointer',
                            }}>
                                {s.toUpperCase()}
                            </button>
                        ))}
                    </div>
                </div>
                {keys.length > 1 && (
                    <div>
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.1em', marginBottom: '0.25rem' }}>KEY</div>
                        <select value={filterKey} onChange={e => setFilterKey(e.target.value)}
                            style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', color: 'var(--text-primary)', ...mono, fontSize: '0.65rem', padding: '0.3rem 0.6rem', outline: 'none', cursor: 'pointer' }}>
                            <option value="">All keys</option>
                            {keys.map(k => (
                                <option key={k.key_id} value={k.key_id}>{k.key_prefix}•••• — {k.name}</option>
                            ))}
                        </select>
                    </div>
                )}
                <button onClick={() => load(filterStatus, filterKey)} style={{ ...mono, fontSize: '0.6rem', background: 'none', border: '1px solid var(--border)', color: 'var(--text-dim)', padding: '0.3rem 0.8rem', cursor: 'pointer', letterSpacing: '0.08em', alignSelf: 'flex-end' }}>
                    REFRESH
                </button>
            </div>

            {loading ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', padding: '2rem 0' }}>loading…</div>
            ) : entries.length === 0 ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', padding: '2rem 0' }}>No log entries found.</div>
            ) : (
                <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.62rem' }}>
                        <thead>
                            <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                {['TIME', 'KEY', 'METHOD', 'ENDPOINT', 'STATUS', 'LATENCY', 'CLIENT'].map(h => (
                                    <th key={h} style={{ textAlign: 'left', padding: '0.4rem 0.6rem', color: 'var(--text-dim)', fontWeight: 400, letterSpacing: '0.12em', fontSize: '0.55rem', whiteSpace: 'nowrap' }}>{h}</th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {entries.map(e => (
                                <tr key={e.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.03)' }}>
                                    <td style={{ padding: '0.4rem 0.6rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                                        {formatLogTimestamp(e.timestamp)}
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                                        {e.key_prefix}••••
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', color: e.method === 'POST' ? 'var(--cyan)' : 'var(--amber)', whiteSpace: 'nowrap' }}>
                                        {e.method}
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', color: 'var(--text-primary)', maxWidth: '220px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                        {e.endpoint}
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', whiteSpace: 'nowrap' }}>
                                        <span style={{ color: statusCodeColor(e.status_code), fontWeight: 600 }}>
                                            {e.status_code}
                                        </span>
                                        {' '}
                                        <span style={{ color: statusCodeColor(e.status_code), fontSize: '0.55rem', opacity: 0.8 }}>
                                            {logStatusBadge(e.status_code)}
                                        </span>
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', color: e.latency_ms > 100 ? 'var(--amber)' : 'var(--text-dim)', whiteSpace: 'nowrap' }}>
                                        {latencyLabel(e.latency_ms)}
                                    </td>
                                    <td style={{ padding: '0.4rem 0.6rem', color: 'var(--text-dim)', maxWidth: '140px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                        {e.user_agent}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </>
    );
}

// ── Tab: Status ───────────────────────────────────────────────────────────────

interface ServiceStatus {
    id: string;
    name: string;
    status: string;
    uptime_7d: number;
    avg_response_ms: number;
    description: string;
}

interface Incident {
    id: string;
    date: string;
    title: string;
    severity: string;
    affected: string[];
    duration_min: number;
    status: string;
    description: string;
}

interface ApiStatusData {
    overall_status: string;
    services: ServiceStatus[];
    incidents: Incident[];
    services_count: number;
    incidents_count: number;
    last_updated: string;
}

function StatusTab() {
    const [data, setData]     = useState<ApiStatusData | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        apiClient.get('/developer/status')
            .then(r => setData(r.data))
            .catch(() => setData(null))
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', padding: '2rem 0' }}>loading…</div>;
    if (!data)   return <div style={{ ...mono, fontSize: '0.7rem', color: '#ef4444', padding: '2rem 0' }}>Failed to load status.</div>;

    const overallColor = serviceStatusColor(data.overall_status);

    return (
        <>
            {/* Overall banner */}
            <div style={{ background: `rgba(${data.overall_status === 'operational' ? '34,197,94' : '245,158,11'},0.07)`, border: `1px solid ${overallColor}`, padding: '0.9rem 1.25rem', marginBottom: '1.75rem', display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <span style={{ fontSize: '1.1rem' }}>{data.overall_status === 'operational' ? '✓' : '!'}</span>
                <div>
                    <div style={{ ...mono, fontSize: '0.75rem', color: overallColor, fontWeight: 700, letterSpacing: '0.05em' }}>
                        {serviceStatusLabel(data.overall_status).toUpperCase()}
                    </div>
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                        All {data.services_count} services monitored · Updated {data.last_updated.slice(0, 10)}
                    </div>
                </div>
            </div>

            {/* Services grid */}
            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.75rem' }}>
                SERVICES
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem', marginBottom: '2rem' }}>
                {data.services.map(svc => (
                    <div key={svc.id} style={{ background: 'var(--bg-elevated)', border: '1px solid var(--border)', padding: '0.75rem 1.25rem', display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                        {/* Status dot */}
                        <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: serviceStatusColor(svc.status), flexShrink: 0 }} />

                        {/* Name + description */}
                        <div style={{ flex: 1, minWidth: '160px' }}>
                            <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-primary)', fontWeight: 600 }}>{svc.name}</div>
                            <div style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)' }}>{svc.description}</div>
                        </div>

                        {/* Uptime */}
                        <div style={{ textAlign: 'right', minWidth: '80px' }}>
                            <div style={{ ...mono, fontSize: '0.6rem', color: uptimeBadgeColor(svc.uptime_7d), fontWeight: 600 }}>
                                {svc.uptime_7d.toFixed(2)}%
                            </div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>uptime 7d</div>
                        </div>

                        {/* Response time */}
                        <div style={{ textAlign: 'right', minWidth: '70px' }}>
                            <div style={{ ...mono, fontSize: '0.6rem', color: svc.avg_response_ms > 50 ? 'var(--amber)' : 'var(--text-primary)', fontWeight: 600 }}>
                                {svc.avg_response_ms.toFixed(1)}ms
                            </div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>avg response</div>
                        </div>

                        {/* Status label */}
                        <div style={{ ...mono, fontSize: '0.55rem', padding: '0.15rem 0.5rem', background: `${serviceStatusColor(svc.status)}18`, color: serviceStatusColor(svc.status), border: `1px solid ${serviceStatusColor(svc.status)}`, letterSpacing: '0.1em', flexShrink: 0 }}>
                            {serviceStatusLabel(svc.status).toUpperCase()}
                        </div>
                    </div>
                ))}
            </div>

            {/* Incidents */}
            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.15em', marginBottom: '0.75rem' }}>
                INCIDENT HISTORY ({data.incidents_count})
            </div>
            {data.incidents.length === 0 ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)' }}>No incidents in the past 90 days.</div>
            ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {data.incidents.map(inc => (
                        <div key={inc.id} style={{ background: 'var(--bg-elevated)', border: `1px solid var(--border)`, borderLeft: `3px solid ${incidentSeverityColor(inc.severity)}`, padding: '0.75rem 1.25rem' }}>
                            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
                                <div style={{ flex: 1, minWidth: '200px' }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.3rem' }}>
                                        <span style={{ ...mono, fontSize: '0.68rem', color: 'var(--text-primary)', fontWeight: 600 }}>{inc.title}</span>
                                        <span style={{ ...mono, fontSize: '0.52rem', padding: '0.1rem 0.4rem', color: incidentSeverityColor(inc.severity), border: `1px solid ${incidentSeverityColor(inc.severity)}`, letterSpacing: '0.1em' }}>
                                            {inc.severity.toUpperCase()}
                                        </span>
                                    </div>
                                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>{inc.description}</div>
                                    <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>
                                        Affected: {inc.affected.join(', ')} · Duration: {inc.duration_min} min
                                    </div>
                                </div>
                                <div style={{ textAlign: 'right', flexShrink: 0 }}>
                                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{inc.date}</div>
                                    <div style={{ ...mono, fontSize: '0.55rem', color: inc.status === 'resolved' ? '#22c55e' : 'var(--amber)', marginTop: '0.15rem' }}>
                                        {inc.status.toUpperCase()}
                                    </div>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </>
    );
}

// ── Tab: Team ─────────────────────────────────────────────────────────────────

function TeamTab() {
    const [members, setMembers] = useState<any[]>([]);
    const [loading, setLoading]   = useState(true);
    const [email, setEmail]       = useState('');
    const [role,  setRole]        = useState('developer');
    const [note,  setNote]        = useState('');
    const [err,   setErr]         = useState('');
    const [busy,  setBusy]        = useState(false);

    const load = async () => {
        setLoading(true);
        try {
            const r = await fetch('/api/v1/developer/team', { headers: { Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` } });
            if (r.ok) { const d = await r.json(); setMembers(d.members ?? []); }
        } finally { setLoading(false); }
    };

    useEffect(() => { load(); }, []);

    const invite = async () => {
        setErr('');
        if (!validateInviteEmail(email)) { setErr('Invalid email address.'); return; }
        setBusy(true);
        try {
            const r = await fetch('/api/v1/developer/team/invite', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
                body: JSON.stringify({ email, role, note }),
            });
            if (r.status === 409) { setErr('Member already invited.'); return; }
            if (!r.ok) { setErr('Invite failed.'); return; }
            setEmail(''); setNote('');
            await load();
        } finally { setBusy(false); }
    };

    const remove = async (id: string) => {
        await fetch(`/api/v1/developer/team/${id}`, {
            method: 'DELETE',
            headers: { Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
        });
        await load();
    };

    const changeRole = async (id: string, newRole: string) => {
        await fetch(`/api/v1/developer/team/${id}/role`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
            body: JSON.stringify({ role: newRole }),
        });
        await load();
    };

    return (
        <>
            {/* Invite form */}
            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '1.25rem', marginBottom: '1.5rem' }}>
                <div style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.15em', color: 'var(--cyan)', marginBottom: '0.75rem' }}>INVITE COLLABORATOR</div>
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', alignItems: 'flex-end' }}>
                    <div style={{ flex: '1 1 220px' }}>
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>EMAIL</div>
                        <input
                            value={email} onChange={e => setEmail(e.target.value)}
                            placeholder="colleague@company.com"
                            style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.35rem 0.6rem', color: 'var(--text)', ...mono, fontSize: '0.7rem', boxSizing: 'border-box' }}
                        />
                    </div>
                    <div style={{ flex: '0 0 130px' }}>
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>ROLE</div>
                        <select
                            value={role} onChange={e => setRole(e.target.value)}
                            style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.35rem 0.6rem', color: 'var(--text)', ...mono, fontSize: '0.7rem' }}
                        >
                            <option value="viewer">Viewer</option>
                            <option value="developer">Developer</option>
                            <option value="admin">Admin</option>
                        </select>
                    </div>
                    <div style={{ flex: '1 1 160px' }}>
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>NOTE (optional)</div>
                        <input
                            value={note} onChange={e => setNote(e.target.value)}
                            placeholder="e.g. Lead integration dev"
                            style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.35rem 0.6rem', color: 'var(--text)', ...mono, fontSize: '0.7rem', boxSizing: 'border-box' }}
                        />
                    </div>
                    <button
                        onClick={invite} disabled={busy || !email}
                        style={{ flex: '0 0 auto', padding: '0.38rem 1rem', background: 'var(--cyan)', color: '#000', border: 'none', borderRadius: '4px', ...mono, fontSize: '0.65rem', letterSpacing: '0.1em', cursor: busy || !email ? 'not-allowed' : 'pointer', opacity: busy || !email ? 0.5 : 1 }}
                    >
                        {busy ? '...' : 'INVITE'}
                    </button>
                </div>
                {err && <div style={{ ...mono, fontSize: '0.6rem', color: '#ef4444', marginTop: '0.5rem' }}>{err}</div>}
            </div>

            {/* Members table */}
            {loading ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
            ) : members.length === 0 ? (
                <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>No collaborators yet. Invite your team above.</div>
            ) : (
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', overflow: 'hidden' }}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 120px 100px 1fr auto', gap: '0', borderBottom: '1px solid var(--border)', padding: '0.5rem 1rem', background: 'var(--bg)' }}>
                        {['EMAIL', 'ROLE', 'STATUS', 'NOTE', ''].map((h, i) => (
                            <div key={i} style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)' }}>{h}</div>
                        ))}
                    </div>
                    {members.map((m: any) => (
                        <div key={m.id} style={{ display: 'grid', gridTemplateColumns: '1fr 120px 100px 1fr auto', gap: '0', padding: '0.6rem 1rem', borderBottom: '1px solid var(--border)', alignItems: 'center' }}>
                            <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)' }}>{m.email}</div>
                            <div>
                                <select
                                    value={m.role}
                                    onChange={e => changeRole(m.id, e.target.value)}
                                    style={{ background: `${roleBadgeColor(m.role)}18`, color: roleBadgeColor(m.role), border: `1px solid ${roleBadgeColor(m.role)}`, borderRadius: '3px', padding: '0.1rem 0.35rem', ...mono, fontSize: '0.55rem', letterSpacing: '0.08em', cursor: 'pointer' }}
                                >
                                    <option value="viewer">Viewer</option>
                                    <option value="developer">Developer</option>
                                    <option value="admin">Admin</option>
                                </select>
                            </div>
                            <div style={{ ...mono, fontSize: '0.55rem', color: memberStatusColor(m.status), letterSpacing: '0.1em' }}>{m.status.toUpperCase()}</div>
                            <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{m.note || '—'}</div>
                            <button
                                onClick={() => remove(m.id)}
                                style={{ background: 'none', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.15rem 0.5rem', ...mono, fontSize: '0.55rem', color: '#ef4444', cursor: 'pointer', letterSpacing: '0.08em' }}
                            >
                                REMOVE
                            </button>
                        </div>
                    ))}
                </div>
            )}
        </>
    );
}

// ── Tab: Playground ───────────────────────────────────────────────────────────

interface PlaygroundEndpoint {
    slug: string; category: string; method: string; path: string;
    label: string; description: string;
    params: { name: string; type: string; default: unknown; required: boolean; options?: string[] }[];
}

function PlaygroundTab() {
    const [endpoints, setEndpoints]   = useState<PlaygroundEndpoint[]>([]);
    const [activeSlug, setActiveSlug] = useState('');
    const [params, setParams]         = useState<Record<string, string>>({});
    const [result, setResult]         = useState<any>(null);
    const [running, setRunning]       = useState(false);
    const [catFilter, setCatFilter]   = useState('all');
    const [codeTab, setCodeTab]       = useState<'curl' | 'python'>('curl');

    useEffect(() => {
        fetch('/api/v1/developer/playground/endpoints')
            .then(r => r.json())
            .then(d => {
                setEndpoints(d.endpoints ?? []);
                if (d.endpoints?.length) {
                    const first = d.endpoints[0];
                    setActiveSlug(first.slug);
                    setParams(Object.fromEntries((first.params ?? []).map((p: any) => [p.name, String(p.default ?? '')])));
                }
            });
    }, []);

    const activeEndpoint = endpoints.find(e => e.slug === activeSlug);
    const categories = ['all', ...Array.from(new Set(endpoints.map(e => e.category))).sort()];
    const visibleEndpoints = catFilter === 'all' ? endpoints : endpoints.filter(e => e.category === catFilter);

    const selectEndpoint = (ep: PlaygroundEndpoint) => {
        setActiveSlug(ep.slug);
        setParams(Object.fromEntries((ep.params ?? []).map(p => [p.name, String(p.default ?? '')])));
        setResult(null);
    };

    const run = async () => {
        if (!activeSlug) return;
        setRunning(true);
        setResult(null);
        try {
            const body = { slug: activeSlug, params: Object.fromEntries(Object.entries(params).map(([k, v]) => {
                const num = Number(v);
                return [k, isNaN(num) || v === '' ? v : num];
            })) };
            const r = await fetch('/api/v1/developer/playground/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
                body: JSON.stringify(body),
            });
            setResult({ ...(await r.json()), _status: r.status });
        } finally { setRunning(false); }
    };

    const curlSnippet = activeEndpoint ? `curl -X ${activeEndpoint.method} \\
  "https://api.aqoe.io${activeEndpoint.path}" \\
  -H "Authorization: Bearer $AQOE_TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '${JSON.stringify(params, null, 2)}'` : '';

    const pythonSnippet = activeEndpoint ? `import aqoe
client = aqoe.Client(api_key="$AQOE_TOKEN")
result = client.${activeEndpoint.slug.replace(/_/g, '.')}(
${Object.entries(params).map(([k, v]) => `    ${k}=${isNaN(Number(v)) ? JSON.stringify(v) : v}`).join(',\n')}
)
print(result)` : '';

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: '1rem', alignItems: 'start' }}>
            {/* Left — endpoint list */}
            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', overflow: 'hidden' }}>
                <div style={{ padding: '0.6rem 0.75rem', borderBottom: '1px solid var(--border)', background: 'var(--bg)' }}>
                    <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>CATEGORY</div>
                    <select
                        value={catFilter} onChange={e => setCatFilter(e.target.value)}
                        style={{ width: '100%', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.2rem 0.4rem', color: 'var(--text)', ...mono, fontSize: '0.6rem' }}
                    >
                        {categories.map(c => <option key={c} value={c}>{c === 'all' ? 'All' : endpointCategoryLabel(c)}</option>)}
                    </select>
                </div>
                {visibleEndpoints.map(ep => (
                    <button
                        key={ep.slug}
                        onClick={() => selectEndpoint(ep)}
                        style={{ display: 'block', width: '100%', textAlign: 'left', background: ep.slug === activeSlug ? 'var(--bg)' : 'none', border: 'none', borderLeft: `3px solid ${ep.slug === activeSlug ? 'var(--cyan)' : 'transparent'}`, padding: '0.5rem 0.75rem', cursor: 'pointer' }}
                    >
                        <span style={{ ...mono, fontSize: '0.5rem', color: playgroundMethodColor(ep.method), letterSpacing: '0.1em' }}>{ep.method}</span>
                        <div style={{ ...mono, fontSize: '0.6rem', color: ep.slug === activeSlug ? 'var(--text)' : 'var(--text-dim)', marginTop: '0.1rem' }}>{ep.label}</div>
                    </button>
                ))}
            </div>

            {/* Right — params + result */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {/* Endpoint header */}
                {activeEndpoint && (
                    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.75rem 1rem' }}>
                        <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginBottom: '0.4rem' }}>
                            <span style={{ ...mono, fontSize: '0.55rem', color: playgroundMethodColor(activeEndpoint.method), background: `${playgroundMethodColor(activeEndpoint.method)}1a`, border: `1px solid ${playgroundMethodColor(activeEndpoint.method)}`, borderRadius: '3px', padding: '0.1rem 0.4rem', letterSpacing: '0.1em' }}>{activeEndpoint.method}</span>
                            <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)' }}>{activeEndpoint.path}</span>
                            <span style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginLeft: 'auto', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.1rem 0.4rem' }}>{endpointCategoryLabel(activeEndpoint.category)}</span>
                        </div>
                        <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)' }}>{activeEndpoint.description}</div>
                    </div>
                )}

                {/* Params */}
                {activeEndpoint && activeEndpoint.params.length > 0 && (
                    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.75rem 1rem' }}>
                        <div style={{ ...mono, fontSize: '0.55rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.6rem' }}>PARAMETERS</div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                            {activeEndpoint.params.map(p => (
                                <div key={p.name} style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
                                    <div style={{ flex: '0 0 120px', ...mono, fontSize: '0.6rem', color: 'var(--text)' }}>
                                        {p.name}
                                        {p.required && <span style={{ color: '#ef4444', marginLeft: '0.2rem' }}>*</span>}
                                    </div>
                                    <div style={{ flex: '0 0 60px', ...mono, fontSize: '0.5rem', color: 'var(--text-dim)' }}>{p.type}</div>
                                    {p.type === 'enum' && p.options ? (
                                        <select
                                            value={params[p.name] ?? String(p.default)}
                                            onChange={e => setParams(prev => ({ ...prev, [p.name]: e.target.value }))}
                                            style={{ flex: 1, background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.25rem 0.5rem', color: 'var(--text)', ...mono, fontSize: '0.65rem' }}
                                        >
                                            {p.options.map(o => <option key={o} value={o}>{o}</option>)}
                                        </select>
                                    ) : (
                                        <input
                                            value={params[p.name] ?? ''}
                                            onChange={e => setParams(prev => ({ ...prev, [p.name]: e.target.value }))}
                                            style={{ flex: 1, background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.25rem 0.5rem', color: 'var(--text)', ...mono, fontSize: '0.65rem' }}
                                        />
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>
                )}

                {/* Run button */}
                <button
                    onClick={run} disabled={running || !activeSlug}
                    style={{ alignSelf: 'flex-start', padding: '0.4rem 1.5rem', background: 'var(--cyan)', color: '#000', border: 'none', borderRadius: '4px', ...mono, fontSize: '0.65rem', letterSpacing: '0.1em', cursor: running || !activeSlug ? 'not-allowed' : 'pointer', opacity: running || !activeSlug ? 0.5 : 1 }}
                >
                    {running ? 'RUNNING…' : '▶  RUN'}
                </button>

                {/* Result */}
                {result && (
                    <div style={{ background: 'var(--surface)', border: `1px solid ${result._status < 400 ? '#22c55e' : '#ef4444'}`, borderRadius: '8px', overflow: 'hidden' }}>
                        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', padding: '0.5rem 1rem', background: 'var(--bg)', borderBottom: '1px solid var(--border)' }}>
                            <span style={{ ...mono, fontSize: '0.6rem', color: result._status < 400 ? '#22c55e' : '#ef4444', fontWeight: 600 }}>{formatPlaygroundStatus(result._status)}</span>
                            {result.latency_ms != null && <span style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)' }}>{result.latency_ms} ms</span>}
                            {result.engine && <span style={{ ...mono, fontSize: '0.5rem', color: 'var(--cyan)', background: 'var(--bg)', border: '1px solid var(--cyan)', borderRadius: '3px', padding: '0.05rem 0.35rem', letterSpacing: '0.08em' }}>{result.engine}</span>}
                        </div>
                        <pre style={{ margin: 0, padding: '0.75rem 1rem', ...mono, fontSize: '0.6rem', color: 'var(--text)', overflowX: 'auto', maxHeight: '260px' }}>
                            {JSON.stringify(result.response ?? result, null, 2)}
                        </pre>
                    </div>
                )}

                {/* Code snippets */}
                {activeEndpoint && (
                    <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', overflow: 'hidden' }}>
                        <div style={{ display: 'flex', borderBottom: '1px solid var(--border)', background: 'var(--bg)' }}>
                            {(['curl', 'python'] as const).map(t => (
                                <button key={t} onClick={() => setCodeTab(t)}
                                    style={{ background: 'none', border: 'none', borderBottom: codeTab === t ? '2px solid var(--cyan)' : '2px solid transparent', color: codeTab === t ? 'var(--cyan)' : 'var(--text-dim)', ...mono, fontSize: '0.6rem', letterSpacing: '0.1em', padding: '0.4rem 0.75rem', cursor: 'pointer' }}>
                                    {t.toUpperCase()}
                                </button>
                            ))}
                        </div>
                        <pre style={{ margin: 0, padding: '0.75rem 1rem', ...mono, fontSize: '0.6rem', color: 'var(--text)', overflowX: 'auto' }}>
                            {codeTab === 'curl' ? curlSnippet : pythonSnippet}
                        </pre>
                    </div>
                )}
            </div>
        </div>
    );
}

// ── Tab: Settings ─────────────────────────────────────────────────────────────

const _ENGINES   = ['auto', 'rust_native', 'wasm_log_scalar'] as const;
const _TIMEZONES = [
    'UTC', 'Europe/Kyiv', 'Europe/Berlin', 'Europe/London',
    'America/New_York', 'America/Chicago', 'America/Los_Angeles',
    'Asia/Tokyo', 'Asia/Singapore', 'Australia/Sydney',
];

function SettingsTab() {
    const [settings, setSettings] = useState<Record<string, any>>({});
    const [dirty,    setDirty]    = useState(false);
    const [saving,   setSaving]   = useState(false);
    const [saved,    setSaved]    = useState(false);
    const [emailErr, setEmailErr] = useState('');

    useEffect(() => {
        fetch('/api/v1/developer/settings', {
            headers: { Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
        })
            .then(r => r.json())
            .then(d => setSettings(d));
    }, []);

    const set = (key: string, value: unknown) => {
        setSettings(prev => ({ ...prev, [key]: value }));
        setDirty(true);
        setSaved(false);
        if (key === 'notification_email') setEmailErr('');
    };

    const save = async () => {
        const email = settings.notification_email ?? '';
        if (!validateSettingsEmail(email)) { setEmailErr('Invalid email address.'); return; }
        setSaving(true);
        try {
            const r = await fetch('/api/v1/developer/settings', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
                body: JSON.stringify(settings),
            });
            if (r.ok) { setDirty(false); setSaved(true); }
        } finally { setSaving(false); }
    };

    const row = (label: string, hint: string, child: React.ReactNode) => (
        <div style={{ display: 'grid', gridTemplateColumns: '220px 1fr', gap: '0.75rem', alignItems: 'start', padding: '0.85rem 1rem', borderBottom: '1px solid var(--border)' }}>
            <div>
                <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)' }}>{label}</div>
                <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.15rem', lineHeight: 1.5 }}>{hint}</div>
            </div>
            <div>{child}</div>
        </div>
    );

    const inputStyle = { background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.3rem 0.6rem', color: 'var(--text)', ...mono, fontSize: '0.65rem', width: '100%', boxSizing: 'border-box' as const };
    const selectStyle = { ...inputStyle };

    if (!settings.default_engine) return (
        <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
    );

    return (
        <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', overflow: 'hidden' }}>
            {/* Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.75rem 1rem', background: 'var(--bg)', borderBottom: '1px solid var(--border)' }}>
                <div style={{ ...mono, fontSize: '0.65rem', letterSpacing: '0.15em', color: 'var(--cyan)' }}>DEVELOPER PREFERENCES</div>
                <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    {dirty && <span style={{ ...mono, fontSize: '0.5rem', color: 'var(--amber)', letterSpacing: '0.1em' }}>UNSAVED CHANGES</span>}
                    {saved && !dirty && <span style={{ ...mono, fontSize: '0.5rem', color: '#22c55e', letterSpacing: '0.1em' }}>SAVED ✓</span>}
                    <button
                        onClick={save} disabled={saving || !dirty}
                        style={{ padding: '0.3rem 0.9rem', background: dirty ? 'var(--cyan)' : 'var(--surface)', color: dirty ? '#000' : 'var(--text-dim)', border: '1px solid var(--border)', borderRadius: '4px', ...mono, fontSize: '0.6rem', letterSpacing: '0.1em', cursor: saving || !dirty ? 'not-allowed' : 'pointer', opacity: saving ? 0.6 : 1 }}
                    >
                        {saving ? 'SAVING…' : 'SAVE'}
                    </button>
                </div>
            </div>

            {/* Notification email */}
            {row('Notification Email', 'Alert emails go here. Leave empty to use your account email.',
                <>
                    <input value={settings.notification_email ?? ''} onChange={e => set('notification_email', e.target.value)} placeholder="alerts@yourcompany.com" style={inputStyle} />
                    {emailErr && <div style={{ ...mono, fontSize: '0.55rem', color: '#ef4444', marginTop: '0.3rem' }}>{emailErr}</div>}
                </>
            )}

            {/* Default engine */}
            {row('Default Engine', 'Engine used when no X-AQOE-Engine-Mode header is set.',
                <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {_ENGINES.map(e => (
                        <button
                            key={e} onClick={() => set('default_engine', e)}
                            style={{ padding: '0.25rem 0.7rem', background: settings.default_engine === e ? `${defaultEngineColor(e)}1a` : 'var(--bg)', color: settings.default_engine === e ? defaultEngineColor(e) : 'var(--text-dim)', border: `1px solid ${settings.default_engine === e ? defaultEngineColor(e) : 'var(--border)'}`, borderRadius: '4px', ...mono, fontSize: '0.6rem', cursor: 'pointer', letterSpacing: '0.08em' }}
                        >
                            {engineLabel(e)}
                        </button>
                    ))}
                </div>
            )}

            {/* Timezone */}
            {row('Timezone', 'Used for log timestamps and scheduled reports.',
                <select value={settings.timezone ?? 'UTC'} onChange={e => set('timezone', e.target.value)} style={selectStyle}>
                    {_TIMEZONES.map(tz => (
                        <option key={tz} value={tz}>{tz} ({timezoneOffset(tz)})</option>
                    ))}
                </select>
            )}

            {/* Webhook retry count */}
            {row('Webhook Retry Count', 'How many times to retry a failed webhook delivery (1–5).',
                <input type="number" min={1} max={5} value={settings.webhook_retry_count ?? 3} onChange={e => set('webhook_retry_count', parseInt(e.target.value) || 3)} style={{ ...inputStyle, width: '80px' }} />
            )}

            {/* Key expiry alert days */}
            {row('Key Expiry Alert (days)', 'Send an alert this many days before an API key expires (1–90).',
                <input type="number" min={1} max={90} value={settings.key_expiry_alert_days ?? 7} onChange={e => set('key_expiry_alert_days', parseInt(e.target.value) || 7)} style={{ ...inputStyle, width: '80px' }} />
            )}

            {/* Rate limit alert % */}
            {row('Rate Limit Alert (%)', 'Trigger an alert when daily usage exceeds this % of your limit (50–95).',
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <input type="range" min={50} max={95} step={5} value={settings.rate_limit_alert_pct ?? 80} onChange={e => set('rate_limit_alert_pct', parseInt(e.target.value))} style={{ width: '160px', accentColor: 'var(--cyan)' }} />
                    <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--cyan)', minWidth: '36px' }}>{settings.rate_limit_alert_pct ?? 80}%</span>
                </div>
            )}
        </div>
    );
}

// ── Tab: Console ──────────────────────────────────────────────────────────────

interface ConsoleData {
    account_health: string; keys_total: number; keys_active: number;
    calls_today: number; calls_week: number; calls_month: number;
    error_rate: number; rate_usage_pct: number;
    team_members: number; webhooks_active: number;
    notification_rules: number; open_incidents: number;
    partner_status: string; last_updated: string;
}

function ConsoleTab() {
    const [data,    setData]    = useState<ConsoleData | null>(null);
    const [loading, setLoading] = useState(true);

    const load = async () => {
        setLoading(true);
        try {
            const r = await fetch('/api/v1/developer/console', {
                headers: { Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
            });
            if (r.ok) setData(await r.json());
        } finally { setLoading(false); }
    };

    useEffect(() => { load(); }, []);

    if (loading || !data) return (
        <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
    );

    const hColor = healthStatusColor(data.account_health);

    const card = (label: string, value: string | number, sub: string, section: string) => (
        <div style={{ background: 'var(--surface)', border: `1px solid var(--border)`, borderTop: `3px solid ${consoleCardAccent(section)}`, borderRadius: '8px', padding: '0.85rem 1rem' }}>
            <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>{label}</div>
            <div style={{ ...mono, fontSize: '1.4rem', fontWeight: 700, color: 'var(--text)', lineHeight: 1 }}>
                {typeof value === 'number' ? formatConsoleMetric(value) : value}
            </div>
            <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.3rem' }}>{sub}</div>
        </div>
    );

    return (
        <>
            {/* Health banner */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', padding: '0.75rem 1rem', background: `${hColor}12`, border: `1px solid ${hColor}40`, borderRadius: '8px', marginBottom: '1.25rem' }}>
                <div style={{ width: '10px', height: '10px', borderRadius: '50%', background: hColor, flexShrink: 0 }} />
                <div style={{ ...mono, fontSize: '0.7rem', color: hColor, fontWeight: 600 }}>{healthStatusLabel(data.account_health)}</div>
                {data.open_incidents > 0 && (
                    <span style={{ ...mono, fontSize: '0.55rem', color: '#ef4444', background: '#ef444418', border: '1px solid #ef4444', borderRadius: '3px', padding: '0.1rem 0.4rem', marginLeft: 'auto' }}>
                        {data.open_incidents} OPEN INCIDENT{data.open_incidents > 1 ? 'S' : ''}
                    </span>
                )}
                <span style={{ ...mono, fontSize: '0.5rem', color: 'var(--text-dim)', marginLeft: data.open_incidents > 0 ? 0 : 'auto' }}>
                    updated {new Date(data.last_updated).toLocaleTimeString()}
                </span>
                <button onClick={load} style={{ background: 'none', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.1rem 0.5rem', color: 'var(--text-dim)', ...mono, fontSize: '0.5rem', cursor: 'pointer', letterSpacing: '0.08em' }}>↻</button>
            </div>

            {/* Metrics grid */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))', gap: '0.75rem', marginBottom: '1.25rem' }}>
                {card('CALLS TODAY',         data.calls_today,         `${data.rate_usage_pct}% of daily limit`, 'usage')}
                {card('CALLS THIS WEEK',     data.calls_week,          'rolling 7 days',                         'usage')}
                {card('CALLS THIS MONTH',    data.calls_month,         'calendar month',                         'usage')}
                {card('ERROR RATE',          `${data.error_rate}%`,    'last 24 h',                              data.error_rate > 2 ? 'incidents' : 'usage')}
                {card('API KEYS',            `${data.keys_active}/${data.keys_total}`, 'active / total',         'keys')}
                {card('TEAM MEMBERS',        data.team_members,        'invited collaborators',                  'team')}
                {card('WEBHOOKS',            data.webhooks_active,     'active endpoints',                       'webhooks')}
                {card('ALERT RULES',         data.notification_rules,  'configured triggers',                    'notifications')}
            </div>

            {/* Status row */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                {/* Rate usage bar */}
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.85rem 1rem' }}>
                    <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>DAILY RATE LIMIT USAGE</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <div style={{ flex: 1, height: '6px', background: 'var(--bg)', borderRadius: '3px', overflow: 'hidden' }}>
                            <div style={{ width: `${Math.min(data.rate_usage_pct, 100)}%`, height: '100%', background: data.rate_usage_pct > 85 ? '#ef4444' : data.rate_usage_pct > 70 ? 'var(--amber)' : 'var(--cyan)', borderRadius: '3px', transition: 'width 0.3s ease' }} />
                        </div>
                        <span style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)', minWidth: '36px' }}>{data.rate_usage_pct}%</span>
                    </div>
                </div>

                {/* Partner status */}
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.85rem 1rem' }}>
                    <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>PARTNER STATUS</div>
                    <div style={{ ...mono, fontSize: '0.7rem', color: data.partner_status === 'approved' ? '#22c55e' : data.partner_status === 'pending' ? 'var(--amber)' : 'var(--text-dim)', fontWeight: 600 }}>
                        {data.partner_status === 'none' ? 'Not enrolled' : data.partner_status.toUpperCase()}
                    </div>
                    {data.partner_status === 'none' && (
                        <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>Apply in the PARTNER tab</div>
                    )}
                </div>
            </div>
        </>
    );
}

// ── Tab: Billing ─────────────────────────────────────────────────────────────

interface Invoice {
    id: string; period: string; amount_cents: number; status: string; issued: string;
}

interface BillingData {
    tier: string; tier_label: string; monthly_price_usd: number;
    calls_this_month: number; calls_included: number; overage_rate_per_1k: number;
    estimated_bill_usd: number; next_billing_date: string;
    invoices: Invoice[]; payment_method: string;
    can_upgrade: boolean; can_downgrade: boolean;
}

function BillingTab() {
    const [data,    setData]    = useState<BillingData | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        (async () => {
            try {
                const r = await fetch('/api/v1/developer/billing', {
                    headers: { Authorization: `Bearer ${localStorage.getItem('token') ?? ''}` },
                });
                if (r.ok) setData(await r.json());
            } finally { setLoading(false); }
        })();
    }, []);

    if (loading || !data) return (
        <div style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', textAlign: 'center', padding: '2rem' }}>Loading…</div>
    );

    const usagePct = Math.min(100, data.calls_this_month / data.calls_included * 100);
    const tColor   = tierBadgeColor(data.tier);
    const overage  = estimateMonthlyOverage(data.calls_this_month, data.calls_included, data.overage_rate_per_1k);

    return (
        <>
            {/* Current plan */}
            <div style={{ background: 'var(--surface)', border: `1px solid var(--border)`, borderTop: `3px solid ${tColor}`, borderRadius: '8px', padding: '1rem 1.25rem', marginBottom: '1rem', display: 'flex', alignItems: 'center', gap: '1rem', flexWrap: 'wrap' }}>
                <div>
                    <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>CURRENT PLAN</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span style={{ ...mono, fontSize: '1.1rem', fontWeight: 700, color: tColor }}>{data.tier_label}</span>
                        <span style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', border: `1px solid ${tColor}`, borderRadius: '3px', padding: '0.1rem 0.35rem', letterSpacing: '0.06em' }}>
                            {data.monthly_price_usd === 0 ? 'FREE' : `$${data.monthly_price_usd}/mo`}
                        </span>
                    </div>
                </div>
                <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', marginLeft: 'auto' }}>
                    <span>Next billing: </span>
                    <span style={{ color: 'var(--text)' }}>{data.next_billing_date}</span>
                    <span style={{ margin: '0 0.5rem' }}>·</span>
                    <span>Payment: </span>
                    <span style={{ color: 'var(--text)' }}>{data.payment_method}</span>
                </div>
                <div style={{ display: 'flex', gap: '0.4rem', flexShrink: 0 }}>
                    {data.can_downgrade && (
                        <span style={{ ...mono, fontSize: '0.5rem', border: '1px solid var(--border)', borderRadius: '3px', padding: '0.25rem 0.6rem', color: 'var(--text-dim)', cursor: 'pointer', letterSpacing: '0.06em' }}>DOWNGRADE</span>
                    )}
                    {data.can_upgrade && (
                        <span style={{ ...mono, fontSize: '0.5rem', border: `1px solid ${tColor}`, borderRadius: '3px', padding: '0.25rem 0.6rem', color: tColor, cursor: 'pointer', letterSpacing: '0.06em' }}>UPGRADE</span>
                    )}
                </div>
            </div>

            {/* Usage & estimated bill */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', marginBottom: '1rem' }}>
                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.85rem 1rem' }}>
                    <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.45rem' }}>CALLS THIS MONTH</div>
                    <div style={{ ...mono, fontSize: '1.3rem', fontWeight: 700, color: 'var(--text)', marginBottom: '0.5rem' }}>
                        {formatConsoleMetric(data.calls_this_month)}
                        <span style={{ fontSize: '0.6rem', color: 'var(--text-dim)', fontWeight: 400, marginLeft: '0.35rem' }}>/ {formatConsoleMetric(data.calls_included)}</span>
                    </div>
                    <div style={{ height: '5px', background: 'var(--bg)', borderRadius: '3px', overflow: 'hidden' }}>
                        <div style={{ width: `${usagePct}%`, height: '100%', background: usagePct > 90 ? '#ef4444' : usagePct > 70 ? 'var(--amber)' : 'var(--cyan)', borderRadius: '3px', transition: 'width 0.3s ease' }} />
                    </div>
                    <div style={{ ...mono, fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.3rem' }}>{usagePct.toFixed(1)}% of included calls used</div>
                </div>

                <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.85rem 1rem' }}>
                    <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.45rem' }}>ESTIMATED BILL</div>
                    <div style={{ ...mono, fontSize: '1.3rem', fontWeight: 700, color: 'var(--text)' }}>${data.estimated_bill_usd.toFixed(2)}</div>
                    <div style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', marginTop: '0.3rem' }}>
                        Base: ${data.monthly_price_usd.toFixed(2)}
                        {overage > 0 && <span style={{ color: 'var(--amber)' }}> + ${overage.toFixed(2)} overage</span>}
                    </div>
                    <div style={{ ...mono, fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.15rem' }}>
                        ${data.overage_rate_per_1k.toFixed(2)} per 1K calls over limit
                    </div>
                </div>
            </div>

            {/* Invoice history */}
            <div style={{ background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '8px', padding: '0.85rem 1rem' }}>
                <div style={{ ...mono, fontSize: '0.5rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.75rem' }}>INVOICE HISTORY</div>
                {data.invoices.length === 0 ? (
                    <div style={{ ...mono, fontSize: '0.65rem', color: 'var(--text-dim)' }}>No invoices yet.</div>
                ) : (
                    <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                        <thead>
                            <tr>
                                {(['PERIOD','AMOUNT','STATUS','ISSUED',''].map(h => (
                                    <th key={h} style={{ ...mono, fontSize: '0.45rem', letterSpacing: '0.1em', color: 'var(--text-dim)', textAlign: 'left', paddingBottom: '0.4rem', borderBottom: '1px solid var(--border)', fontWeight: 400 }}>{h}</th>
                                )))}
                            </tr>
                        </thead>
                        <tbody>
                            {data.invoices.map(inv => (
                                <tr key={inv.id} style={{ borderBottom: '1px solid var(--border)' }}>
                                    <td style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)', padding: '0.45rem 0.25rem 0.45rem 0' }}>{inv.period}</td>
                                    <td style={{ ...mono, fontSize: '0.65rem', color: 'var(--text)', padding: '0.45rem 0.25rem' }}>{formatInvoiceAmount(inv.amount_cents)}</td>
                                    <td style={{ ...mono, fontSize: '0.6rem', padding: '0.45rem 0.25rem' }}>
                                        <span style={{ color: billingStatusColor(inv.status), textTransform: 'uppercase', letterSpacing: '0.06em' }}>{inv.status}</span>
                                    </td>
                                    <td style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', padding: '0.45rem 0.25rem' }}>{inv.issued}</td>
                                    <td style={{ ...mono, fontSize: '0.5rem', padding: '0.45rem 0 0.45rem 0.25rem' }}>
                                        <span style={{ color: 'var(--cyan)', cursor: 'pointer', letterSpacing: '0.06em' }}>PDF</span>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>
        </>
    );
}

// ── Tab: Docs ─────────────────────────────────────────────────────────────────

interface DocsEndpoint {
    slug: string; method: string; path: string; category: string;
    summary: string; description: string;
    params: Array<{ name: string; type: string; required: boolean; description: string }>;
    response: Record<string, string>;
    code_examples: { curl: string; python: string; javascript: string };
    rate_limit: string;
}

function DocsTab() {
    const [endpoints, setEndpoints] = useState<DocsEndpoint[]>([]);
    const [loading, setLoading]     = useState(true);
    const [search, setSearch]       = useState('');
    const [category, setCategory]   = useState('');
    const [selected, setSelected]   = useState<DocsEndpoint | null>(null);
    const [codeTab, setCodeTab]     = useState<'curl' | 'python' | 'javascript'>('curl');

    const CATEGORIES = ['', 'compute', 'optimize', 'pharma', 'logistics', 'finance', 'defense', 'certify', 'benchmark', 'platform'];

    useEffect(() => {
        fetch('/api/v1/developer/docs/endpoints')
            .then(r => r.json())
            .then(d => { setEndpoints(d.endpoints ?? []); setLoading(false); })
            .catch(() => setLoading(false));
    }, []);

    const visible = searchDocsEndpoints(
        category ? endpoints.filter(ep => ep.category === category) : endpoints,
        search,
    );

    if (loading) return <div style={{ ...mono, color: 'var(--text-dim)', fontSize: '0.7rem' }}>Loading docs…</div>;

    return (
        <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr', gap: '1.5rem', minHeight: '500px' }}>
            {/* Left: search + filter + list */}
            <div>
                <input
                    value={search}
                    onChange={e => setSearch(e.target.value)}
                    placeholder="Search endpoints…"
                    style={{ ...mono, width: '100%', padding: '0.5rem 0.75rem', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '6px', color: 'var(--text)', fontSize: '0.68rem', boxSizing: 'border-box', marginBottom: '0.75rem' }}
                />
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem', marginBottom: '1rem' }}>
                    {CATEGORIES.map(cat => (
                        <button key={cat || 'all'} onClick={() => setCategory(cat)}
                            style={{ ...mono, fontSize: '0.55rem', padding: '0.2rem 0.5rem', borderRadius: '4px', border: '1px solid var(--border)', background: category === cat ? 'var(--cyan)' : 'var(--surface)', color: category === cat ? '#0a0a0a' : 'var(--text-dim)', cursor: 'pointer', letterSpacing: '0.05em' }}>
                            {cat ? docsCategoryLabel(cat).toUpperCase().slice(0, 8) : 'ALL'}
                        </button>
                    ))}
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {visible.length === 0 && (
                        <div style={{ ...mono, color: 'var(--text-dim)', fontSize: '0.65rem' }}>No endpoints match.</div>
                    )}
                    {visible.map(ep => (
                        <button key={ep.slug} onClick={() => { setSelected(ep); setCodeTab('curl'); }}
                            style={{ background: selected?.slug === ep.slug ? 'rgba(0,255,255,0.06)' : 'var(--surface)', border: `1px solid ${selected?.slug === ep.slug ? 'var(--cyan)' : 'var(--border)'}`, borderRadius: '6px', padding: '0.6rem 0.75rem', cursor: 'pointer', textAlign: 'left' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.2rem' }}>
                                <span style={{ ...mono, fontSize: '0.55rem', fontWeight: 700, color: methodBadgeColor(ep.method), border: `1px solid ${methodBadgeColor(ep.method)}`, borderRadius: '3px', padding: '0.1rem 0.3rem', letterSpacing: '0.06em' }}>{ep.method}</span>
                                <span style={{ ...mono, fontSize: '0.58rem', color: 'var(--text-dim)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ep.path}</span>
                            </div>
                            <div style={{ ...mono, fontSize: '0.63rem', color: 'var(--text)', lineHeight: 1.3 }}>{ep.summary}</div>
                        </button>
                    ))}
                </div>
            </div>

            {/* Right: endpoint detail */}
            {selected ? (
                <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem' }}>
                        <span style={{ ...mono, fontSize: '0.6rem', fontWeight: 700, color: methodBadgeColor(selected.method), border: `1px solid ${methodBadgeColor(selected.method)}`, borderRadius: '4px', padding: '0.2rem 0.5rem' }}>{selected.method}</span>
                        <span style={{ ...mono, fontSize: '0.75rem', color: 'var(--cyan)', fontWeight: 700 }}>{selected.path}</span>
                        <span style={{ ...mono, fontSize: '0.55rem', color: 'var(--text-dim)', background: 'var(--surface)', border: '1px solid var(--border)', borderRadius: '4px', padding: '0.15rem 0.4rem' }}>{docsCategoryLabel(selected.category)}</span>
                    </div>

                    <p style={{ ...mono, fontSize: '0.68rem', color: 'var(--text)', lineHeight: 1.7, marginBottom: '1rem' }}>{selected.description}</p>

                    {/* Rate limit */}
                    <div style={{ ...mono, fontSize: '0.6rem', color: 'var(--text-dim)', background: 'rgba(0,255,255,0.04)', border: '1px solid var(--border)', borderRadius: '6px', padding: '0.5rem 0.75rem', marginBottom: '1rem' }}>
                        ⚡ {selected.rate_limit}
                    </div>

                    {/* Params */}
                    {selected.params.length > 0 && (
                        <div style={{ marginBottom: '1rem' }}>
                            <div style={{ ...mono, fontSize: '0.6rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>PARAMETERS</div>
                            <table style={{ width: '100%', borderCollapse: 'collapse', ...mono, fontSize: '0.63rem' }}>
                                <thead>
                                    <tr style={{ borderBottom: '1px solid var(--border)' }}>
                                        {['Name', 'Type', 'Required', 'Description'].map(h => (
                                            <th key={h} style={{ padding: '0.35rem 0.5rem', textAlign: 'left', color: 'var(--text-dim)', fontWeight: 400, letterSpacing: '0.06em' }}>{h.toUpperCase()}</th>
                                        ))}
                                    </tr>
                                </thead>
                                <tbody>
                                    {selected.params.map(p => (
                                        <tr key={p.name} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                                            <td style={{ padding: '0.35rem 0.5rem', color: 'var(--cyan)' }}>{p.name}</td>
                                            <td style={{ padding: '0.35rem 0.5rem', color: 'var(--amber)' }}>{p.type}</td>
                                            <td style={{ padding: '0.35rem 0.5rem', color: p.required ? '#22c55e' : 'var(--text-dim)' }}>{formatParamRequired(p.required)}</td>
                                            <td style={{ padding: '0.35rem 0.5rem', color: 'var(--text-dim)' }}>{p.description}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}

                    {/* Code snippets */}
                    <div style={{ ...mono, fontSize: '0.6rem', letterSpacing: '0.12em', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>CODE EXAMPLE</div>
                    <div style={{ borderRadius: '8px', border: '1px solid var(--border)', overflow: 'hidden' }}>
                        <div style={{ display: 'flex', borderBottom: '1px solid var(--border)' }}>
                            {(['curl', 'python', 'javascript'] as const).map(t => (
                                <button key={t} onClick={() => setCodeTab(t)}
                                    style={{ ...mono, fontSize: '0.6rem', padding: '0.4rem 0.85rem', background: 'none', border: 'none', borderBottom: codeTab === t ? '2px solid var(--cyan)' : '2px solid transparent', color: codeTab === t ? 'var(--cyan)' : 'var(--text-dim)', cursor: 'pointer', letterSpacing: '0.08em' }}>
                                    {t === 'javascript' ? 'JS / TS' : t.toUpperCase()}
                                </button>
                            ))}
                        </div>
                        <pre style={{ margin: 0, padding: '1rem', background: 'rgba(0,0,0,0.3)', color: 'var(--text)', fontSize: '0.65rem', overflow: 'auto', whiteSpace: 'pre-wrap', lineHeight: 1.6 }}>
                            {selected.code_examples[codeTab]}
                        </pre>
                    </div>
                </div>
            ) : (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', ...mono, color: 'var(--text-dim)', fontSize: '0.68rem' }}>
                    ← Select an endpoint to view details
                </div>
            )}
        </div>
    );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function DeveloperPage() {
    const [tab, setTab] = useState<Tab>('console');

    return (
        <div style={{ maxWidth: '900px', margin: '0 auto', padding: '2rem 1.5rem' }}>

            {/* Header */}
            <div style={{ marginBottom: '1.75rem' }}>
                <div style={{ ...mono, fontSize: '0.58rem', letterSpacing: '0.2em', color: 'var(--text-dim)', marginBottom: '0.4rem' }}>
                    REALITYFORGE AQOE — DEVELOPER PLATFORM
                </div>
                <h1 style={{ ...mono, fontSize: '1.5rem', fontWeight: 700, color: 'var(--cyan)', textShadow: 'var(--cyan-text-glow)', margin: '0 0 0.5rem', letterSpacing: '0.05em' }}>
                    OPEN AQOE API
                </h1>
                <p style={{ ...mono, fontSize: '0.7rem', color: 'var(--text-dim)', margin: 0, lineHeight: 1.7 }}>
                    O(1) amplitude amplification як сервіс. Ключі <code style={{ color: 'var(--cyan)' }}>aqoe_live_*</code> — production,{' '}
                    <code style={{ color: 'var(--amber)' }}>aqoe_test_*</code> — sandbox (безкоштовно, без кредитів).
                </p>
            </div>

            <TabBar active={tab} onChange={setTab} />

            {tab === 'keys'        && <KeysTab />}
            {tab === 'sandbox'     && <SandboxTab />}
            {tab === 'webhooks'    && <WebhooksTab />}
            {tab === 'quickstart'  && <QuickStartTab />}
            {tab === 'usage'          && <UsageTab />}
            {tab === 'analytics'      && <AnalyticsTab />}
            {tab === 'notifications'  && <NotificationsTab />}
            {tab === 'partner'        && <PartnerTab />}
            {tab === 'changelog'      && <ChangelogTab />}
            {tab === 'marketplace'    && <MarketplaceTab />}
            {tab === 'rate-limits'    && <RateLimitsTab />}
            {tab === 'logs'           && <LogsTab />}
            {tab === 'status'         && <StatusTab />}
            {tab === 'team'           && <TeamTab />}
            {tab === 'playground'     && <PlaygroundTab />}
            {tab === 'settings'       && <SettingsTab />}
            {tab === 'console'        && <ConsoleTab />}
            {tab === 'billing'        && <BillingTab />}
            {tab === 'docs'           && <DocsTab />}
        </div>
    );
}
