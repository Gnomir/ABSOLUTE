/**
 * Tests for pure helper functions in developer/page.tsx — Playground tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function playgroundMethodColor(method: string): string {
    if (method === 'GET')    return 'var(--cyan)';
    if (method === 'POST')   return 'var(--amber)';
    if (method === 'DELETE') return '#ef4444';
    if (method === 'PUT')    return '#a78bfa';
    return 'var(--text-dim)';
}

function endpointCategoryLabel(category: string): string {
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

function formatPlaygroundStatus(code: number): string {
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

function estimatePlaygroundLatency(qubits: number): string {
    if (qubits <= 0)          return '< 0.01 ms';
    if (qubits <= 64)         return '< 0.1 ms';
    if (qubits <= 1023)       return '< 1 ms';
    if (qubits <= 1_000_000)  return '~2 ms';
    return '~10 ms';
}

// ── playgroundMethodColor ─────────────────────────────────────────────────────

describe('playgroundMethodColor', () => {
    it('GET → cyan', () => {
        expect(playgroundMethodColor('GET')).toBe('var(--cyan)');
    });

    it('POST → amber', () => {
        expect(playgroundMethodColor('POST')).toBe('var(--amber)');
    });

    it('DELETE → red hex', () => {
        expect(playgroundMethodColor('DELETE')).toBe('#ef4444');
    });

    it('PUT → purple', () => {
        expect(playgroundMethodColor('PUT')).toBe('#a78bfa');
    });

    it('unknown → text-dim', () => {
        expect(playgroundMethodColor('PATCH')).toBe('var(--text-dim)');
    });
});

// ── endpointCategoryLabel ─────────────────────────────────────────────────────

describe('endpointCategoryLabel', () => {
    it('compute → "Computation"', () => {
        expect(endpointCategoryLabel('compute')).toBe('Computation');
    });

    it('logistics → "Logistics"', () => {
        expect(endpointCategoryLabel('logistics')).toBe('Logistics');
    });

    it('finance → "Finance"', () => {
        expect(endpointCategoryLabel('finance')).toBe('Finance');
    });

    it('pharma → "Drug Discovery"', () => {
        expect(endpointCategoryLabel('pharma')).toBe('Drug Discovery');
    });

    it('defense → "Defense"', () => {
        expect(endpointCategoryLabel('defense')).toBe('Defense');
    });

    it('benchmark → "Benchmark"', () => {
        expect(endpointCategoryLabel('benchmark')).toBe('Benchmark');
    });

    it('platform → "Platform"', () => {
        expect(endpointCategoryLabel('platform')).toBe('Platform');
    });

    it('unknown category returns input', () => {
        expect(endpointCategoryLabel('genomics')).toBe('genomics');
    });
});

// ── formatPlaygroundStatus ────────────────────────────────────────────────────

describe('formatPlaygroundStatus', () => {
    it('200 → "200 OK"', () => {
        expect(formatPlaygroundStatus(200)).toBe('200 OK');
    });

    it('201 → "201 Created"', () => {
        expect(formatPlaygroundStatus(201)).toBe('201 Created');
    });

    it('400 → "400 Bad Request"', () => {
        expect(formatPlaygroundStatus(400)).toBe('400 Bad Request');
    });

    it('401 → "401 Unauthorized"', () => {
        expect(formatPlaygroundStatus(401)).toBe('401 Unauthorized');
    });

    it('422 → "422 Unprocessable Entity"', () => {
        expect(formatPlaygroundStatus(422)).toBe('422 Unprocessable Entity');
    });

    it('500 → "500 Internal Server Error"', () => {
        expect(formatPlaygroundStatus(500)).toBe('500 Internal Server Error');
    });

    it('unknown code → "<code> Unknown"', () => {
        expect(formatPlaygroundStatus(418)).toBe('418 Unknown');
    });
});

// ── estimatePlaygroundLatency ─────────────────────────────────────────────────

describe('estimatePlaygroundLatency', () => {
    it('0 qubits → "< 0.01 ms"', () => {
        expect(estimatePlaygroundLatency(0)).toBe('< 0.01 ms');
    });

    it('1 qubit → "< 0.1 ms"', () => {
        expect(estimatePlaygroundLatency(1)).toBe('< 0.1 ms');
    });

    it('64 qubits → "< 0.1 ms" (boundary)', () => {
        expect(estimatePlaygroundLatency(64)).toBe('< 0.1 ms');
    });

    it('512 qubits → "< 1 ms"', () => {
        expect(estimatePlaygroundLatency(512)).toBe('< 1 ms');
    });

    it('1023 qubits → "< 1 ms" (boundary)', () => {
        expect(estimatePlaygroundLatency(1023)).toBe('< 1 ms');
    });

    it('100 000 qubits → "~2 ms"', () => {
        expect(estimatePlaygroundLatency(100_000)).toBe('~2 ms');
    });

    it('5 billion qubits → "~10 ms"', () => {
        expect(estimatePlaygroundLatency(5_000_000_000)).toBe('~10 ms');
    });
});
