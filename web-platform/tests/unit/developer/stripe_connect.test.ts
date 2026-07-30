/**
 * stripe_connect.test.ts — Jest tests for Stripe Connect helper functions
 * =========================================================================
 * Tests:
 *   TestStripeConnectStatusLabel  (3)  — connected/not-connected/true
 *   TestStripeConnectStatusColor  (3)  — cyan / red
 *   TestTransferStatusLabel       (7)  — all status values + unknown
 *   TestTransferStatusColor       (5)  — paid=cyan, rejected=red, pending=dim
 *   TestFormatTransferAmount      (7)  — $0.00 / $50.00 / decimals / negative
 *
 * Author: Inventor Mironov Mykhailo Viktorovych
 */

import {
    stripeConnectStatusLabel,
    stripeConnectStatusColor,
    transferStatusLabel,
    transferStatusColor,
    formatTransferAmount,
} from '../../../app/(dashboard)/developer/page';

// ── TestStripeConnectStatusLabel ──────────────────────────────────────────────

describe('TestStripeConnectStatusLabel', () => {
    test('connected=true → CONNECTED', () => {
        expect(stripeConnectStatusLabel(true)).toBe('CONNECTED');
    });
    test('connected=false → NOT CONNECTED', () => {
        expect(stripeConnectStatusLabel(false)).toBe('NOT CONNECTED');
    });
    test('true result is a string', () => {
        expect(typeof stripeConnectStatusLabel(true)).toBe('string');
    });
});

// ── TestStripeConnectStatusColor ──────────────────────────────────────────────

describe('TestStripeConnectStatusColor', () => {
    test('connected=true → cyan', () => {
        expect(stripeConnectStatusColor(true)).toBe('var(--cyan)');
    });
    test('connected=false → red', () => {
        expect(stripeConnectStatusColor(false)).toBe('var(--red)');
    });
    test('result starts with var(--', () => {
        expect(stripeConnectStatusColor(true)).toMatch(/^var\(--/);
    });
});

// ── TestTransferStatusLabel ───────────────────────────────────────────────────

describe('TestTransferStatusLabel', () => {
    test('paid → PAID', () => {
        expect(transferStatusLabel('paid')).toBe('PAID');
    });
    test('pending_transfer → PENDING TRANSFER', () => {
        expect(transferStatusLabel('pending_transfer')).toBe('PENDING TRANSFER');
    });
    test('rejected → REJECTED', () => {
        expect(transferStatusLabel('rejected')).toBe('REJECTED');
    });
    test('processing → PROCESSING', () => {
        expect(transferStatusLabel('processing')).toBe('PROCESSING');
    });
    test('pending → PENDING', () => {
        expect(transferStatusLabel('pending')).toBe('PENDING');
    });
    test('empty string → UNKNOWN', () => {
        expect(transferStatusLabel('')).toBe('UNKNOWN');
    });
    test('unknown status → UNKNOWN', () => {
        expect(transferStatusLabel('xyz_unknown_999')).toBe('UNKNOWN');
    });
});

// ── TestTransferStatusColor ───────────────────────────────────────────────────

describe('TestTransferStatusColor', () => {
    test('paid → cyan', () => {
        expect(transferStatusColor('paid')).toBe('var(--cyan)');
    });
    test('rejected → red', () => {
        expect(transferStatusColor('rejected')).toBe('var(--red)');
    });
    test('pending_transfer → amber', () => {
        expect(transferStatusColor('pending_transfer')).toBe('var(--amber)');
    });
    test('processing → amber', () => {
        expect(transferStatusColor('processing')).toBe('var(--amber)');
    });
    test('unknown → text-dim', () => {
        expect(transferStatusColor('anything_else')).toBe('var(--text-dim)');
    });
});

// ── TestFormatTransferAmount ──────────────────────────────────────────────────

describe('TestFormatTransferAmount', () => {
    test('0 → $0.00', () => {
        expect(formatTransferAmount(0)).toBe('$0.00');
    });
    test('50 → $50.00', () => {
        expect(formatTransferAmount(50)).toBe('$50.00');
    });
    test('1234.56 → $1234.56', () => {
        expect(formatTransferAmount(1234.56)).toBe('$1234.56');
    });
    test('negative → $0.00 (clamped)', () => {
        expect(formatTransferAmount(-10)).toBe('$0.00');
    });
    test('result starts with $', () => {
        expect(formatTransferAmount(75.5)).toMatch(/^\$/);
    });
    test('99.999 → $100.00 (rounds up)', () => {
        expect(formatTransferAmount(99.999)).toBe('$100.00');
    });
    test('0.01 → $0.01', () => {
        expect(formatTransferAmount(0.01)).toBe('$0.01');
    });
});
