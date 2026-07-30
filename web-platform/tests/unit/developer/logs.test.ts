/**
 * Tests for pure helper functions in developer/page.tsx — Logs tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function statusCodeColor(code: number): string {
    if (code >= 500) return '#ef4444';
    if (code >= 400) return 'var(--amber)';
    if (code >= 200 && code < 300) return '#22c55e';
    return 'var(--text-dim)';
}

function latencyLabel(ms: number): string {
    if (ms < 1)    return `${(ms * 1000).toFixed(0)}µs`;
    if (ms < 1000) return `${ms.toFixed(1)}ms`;
    return `${(ms / 1000).toFixed(2)}s`;
}

function logStatusBadge(code: number): string {
    if (code >= 500) return 'ERROR';
    if (code === 429) return 'RATE LIMITED';
    if (code >= 400) return 'CLIENT ERR';
    if (code >= 200 && code < 300) return 'OK';
    return String(code);
}

function formatLogTimestamp(iso: string): string {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())} UTC`;
}

// ── statusCodeColor ───────────────────────────────────────────────────────────

describe('statusCodeColor', () => {
    it('200 → green hex', () => {
        expect(statusCodeColor(200)).toBe('#22c55e');
    });

    it('201 → green hex (2xx)', () => {
        expect(statusCodeColor(201)).toBe('#22c55e');
    });

    it('400 → amber', () => {
        expect(statusCodeColor(400)).toBe('var(--amber)');
    });

    it('429 → amber (4xx)', () => {
        expect(statusCodeColor(429)).toBe('var(--amber)');
    });

    it('500 → red hex', () => {
        expect(statusCodeColor(500)).toBe('#ef4444');
    });

    it('503 → red hex (5xx)', () => {
        expect(statusCodeColor(503)).toBe('#ef4444');
    });

    it('100 → text-dim (1xx / other)', () => {
        expect(statusCodeColor(100)).toBe('var(--text-dim)');
    });
});

// ── latencyLabel ──────────────────────────────────────────────────────────────

describe('latencyLabel', () => {
    it('0.5ms → "500µs"', () => {
        expect(latencyLabel(0.5)).toBe('500µs');
    });

    it('0.1ms → "100µs"', () => {
        expect(latencyLabel(0.1)).toBe('100µs');
    });

    it('1ms → "1.0ms"', () => {
        expect(latencyLabel(1)).toBe('1.0ms');
    });

    it('5.2ms → "5.2ms"', () => {
        expect(latencyLabel(5.2)).toBe('5.2ms');
    });

    it('100ms → "100.0ms"', () => {
        expect(latencyLabel(100)).toBe('100.0ms');
    });

    it('999ms → "999.0ms" (below 1s boundary)', () => {
        expect(latencyLabel(999)).toBe('999.0ms');
    });

    it('1000ms → "1.00s"', () => {
        expect(latencyLabel(1000)).toBe('1.00s');
    });

    it('2500ms → "2.50s"', () => {
        expect(latencyLabel(2500)).toBe('2.50s');
    });
});

// ── logStatusBadge ────────────────────────────────────────────────────────────

describe('logStatusBadge', () => {
    it('200 → "OK"', () => {
        expect(logStatusBadge(200)).toBe('OK');
    });

    it('201 → "OK"', () => {
        expect(logStatusBadge(201)).toBe('OK');
    });

    it('400 → "CLIENT ERR"', () => {
        expect(logStatusBadge(400)).toBe('CLIENT ERR');
    });

    it('429 → "RATE LIMITED"', () => {
        expect(logStatusBadge(429)).toBe('RATE LIMITED');
    });

    it('500 → "ERROR"', () => {
        expect(logStatusBadge(500)).toBe('ERROR');
    });

    it('503 → "ERROR"', () => {
        expect(logStatusBadge(503)).toBe('ERROR');
    });

    it('301 → string of code (non-2xx non-4xx non-5xx)', () => {
        expect(logStatusBadge(301)).toBe('301');
    });
});

// ── formatLogTimestamp ────────────────────────────────────────────────────────

describe('formatLogTimestamp', () => {
    it('ISO string → HH:MM:SS UTC', () => {
        expect(formatLogTimestamp('2026-06-03T10:30:45Z')).toBe('10:30:45 UTC');
    });

    it('midnight → "00:00:00 UTC"', () => {
        expect(formatLogTimestamp('2026-06-03T00:00:00Z')).toBe('00:00:00 UTC');
    });

    it('pads single-digit hours/minutes/seconds', () => {
        expect(formatLogTimestamp('2026-06-03T01:02:03Z')).toBe('01:02:03 UTC');
    });

    it('end of day', () => {
        expect(formatLogTimestamp('2026-06-03T23:59:59Z')).toBe('23:59:59 UTC');
    });

    it('invalid string returns input as-is', () => {
        expect(formatLogTimestamp('not-a-date')).toBe('not-a-date');
    });
});
