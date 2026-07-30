/**
 * Tests for pure helper functions in developer/page.tsx — Team tab
 * (inline copies to keep tests self-contained)
 */

// ── Inline copies of helpers ──────────────────────────────────────────────────

function roleBadgeColor(role: string): string {
    if (role === 'admin')     return '#ef4444';
    if (role === 'developer') return 'var(--cyan)';
    if (role === 'viewer')    return 'var(--text-dim)';
    return 'var(--text-dim)';
}

function roleLabel(role: string): string {
    const labels: Record<string, string> = {
        admin:     'Admin',
        developer: 'Developer',
        viewer:    'Viewer',
    };
    return labels[role] ?? role;
}

function memberStatusColor(status: string): string {
    if (status === 'active')  return '#22c55e';
    if (status === 'pending') return 'var(--amber)';
    if (status === 'removed') return '#ef4444';
    return 'var(--text-dim)';
}

function validateInviteEmail(email: string): boolean {
    if (!email || email.length < 5) return false;
    const at = email.indexOf('@');
    if (at <= 0) return false;
    const domain = email.slice(at + 1);
    return domain.includes('.');
}

// ── roleBadgeColor ────────────────────────────────────────────────────────────

describe('roleBadgeColor', () => {
    it('admin → red hex', () => {
        expect(roleBadgeColor('admin')).toBe('#ef4444');
    });

    it('developer → cyan', () => {
        expect(roleBadgeColor('developer')).toBe('var(--cyan)');
    });

    it('viewer → text-dim', () => {
        expect(roleBadgeColor('viewer')).toBe('var(--text-dim)');
    });

    it('unknown → text-dim', () => {
        expect(roleBadgeColor('superuser')).toBe('var(--text-dim)');
    });

    it('empty string → text-dim', () => {
        expect(roleBadgeColor('')).toBe('var(--text-dim)');
    });
});

// ── roleLabel ─────────────────────────────────────────────────────────────────

describe('roleLabel', () => {
    it('admin → "Admin"', () => {
        expect(roleLabel('admin')).toBe('Admin');
    });

    it('developer → "Developer"', () => {
        expect(roleLabel('developer')).toBe('Developer');
    });

    it('viewer → "Viewer"', () => {
        expect(roleLabel('viewer')).toBe('Viewer');
    });

    it('unknown role returns input', () => {
        expect(roleLabel('contributor')).toBe('contributor');
    });

    it('empty string returns empty string', () => {
        expect(roleLabel('')).toBe('');
    });
});

// ── memberStatusColor ─────────────────────────────────────────────────────────

describe('memberStatusColor', () => {
    it('active → green hex', () => {
        expect(memberStatusColor('active')).toBe('#22c55e');
    });

    it('pending → amber', () => {
        expect(memberStatusColor('pending')).toBe('var(--amber)');
    });

    it('removed → red hex', () => {
        expect(memberStatusColor('removed')).toBe('#ef4444');
    });

    it('unknown → text-dim', () => {
        expect(memberStatusColor('suspended')).toBe('var(--text-dim)');
    });
});

// ── validateInviteEmail ───────────────────────────────────────────────────────

describe('validateInviteEmail', () => {
    it('valid simple email → true', () => {
        expect(validateInviteEmail('user@example.com')).toBe(true);
    });

    it('valid subdomain email → true', () => {
        expect(validateInviteEmail('dev@mail.company.org')).toBe(true);
    });

    it('missing @ → false', () => {
        expect(validateInviteEmail('userexample.com')).toBe(false);
    });

    it('missing domain dot → false', () => {
        expect(validateInviteEmail('user@localhost')).toBe(false);
    });

    it('empty string → false', () => {
        expect(validateInviteEmail('')).toBe(false);
    });

    it('too short → false', () => {
        expect(validateInviteEmail('a@b')).toBe(false);
    });

    it('@ at start → false', () => {
        expect(validateInviteEmail('@domain.com')).toBe(false);
    });

    it('valid corporate email → true', () => {
        expect(validateInviteEmail('john.doe@big-corp.io')).toBe(true);
    });
});
