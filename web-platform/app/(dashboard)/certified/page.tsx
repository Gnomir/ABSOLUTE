'use client';

import { useAuth } from '@/lib/context/auth-context';
import apiClient from '@/lib/api-client';
import { useEffect, useState, useCallback } from 'react';
import {
    Award,
    BookOpen,
    CheckCircle,
    ChevronLeft,
    ChevronRight,
    Loader2,
    RefreshCw,
    Search,
    Star,
    XCircle,
} from 'lucide-react';

// ── Pure helpers (exported for Jest) ─────────────────────────────────────────

export function certLevelFromScore(scorePct: number): string | null {
    if (scorePct >= 95) return 'AQOE Expert';
    if (scorePct >= 90) return 'AQOE Professional';
    if (scorePct >= 80) return 'AQOE Associate';
    return null;
}

export function certBadgeColor(level: string): string {
    if (level === 'AQOE Expert')       return 'var(--amber)';
    if (level === 'AQOE Professional') return 'var(--mint)';
    if (level === 'AQOE Associate')    return 'var(--cyan)';
    return 'var(--text-dim)';
}

export function formatScore(correct: number, total: number): string {
    if (total === 0) return '0.0%';
    return `${((correct / total) * 100).toFixed(1)}%`;
}

export function isExpiredCert(expiresAt: string): boolean {
    return new Date(expiresAt) < new Date();
}

export function certDirectionLabel(scorePct: number): string {
    if (scorePct >= 95) return 'Expert — top 5% of certified developers';
    if (scorePct >= 90) return 'Professional — advanced AQOE practitioner';
    if (scorePct >= 80) return 'Associate — certified AQOE developer';
    return `Need ${(80 - scorePct).toFixed(1)}% more to pass`;
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface ExamLevel {
    level: string;
    min_pct: number;
    max_pct: number;
}

interface ExamInfo {
    passing_score_pct: number;
    certificate_validity_years: number;
    price_usd: number;
    levels: ExamLevel[];
    exam_format: {
        questions_shown: number;
        total_pool: number;
        time_limit_minutes: number;
    };
}

interface ExamQuestion {
    id: string;
    text: string;
    options: string[];
    topic: string;
}

interface Certificate {
    cert_id: string;
    partner_name: string;
    level: string;
    score_pct: number;
    correct_answers: number;
    total_questions: number;
    issued_at: string;
    expires_at: string;
    valid: boolean;
    integrity_hash: string;
}

interface MyStatus {
    certified: boolean;
    current_level: string | null;
    current_cert_id: string | null;
    cert_expires_at: string | null;
    best_score_pct: number | null;
    total_attempts_taken: number;
    attempts_remaining: number;
    all_certs: Certificate[];
}

interface DirectoryEntry {
    cert_id: string;
    partner_name: string;
    level: string;
    score_pct: number;
    issued_at: string;
    expires_at: string;
}

// ── Shared components ─────────────────────────────────────────────────────────

function ErrorBanner({ msg }: { msg: string }) {
    return (
        <div style={{ background: 'var(--red)', color: '#fff', padding: '10px 16px', borderRadius: 6, marginBottom: 16, fontSize: 13 }}>
            {msg}
        </div>
    );
}

function LevelBadge({ level }: { level: string }) {
    return (
        <span style={{
            display: 'inline-block',
            padding: '2px 10px',
            borderRadius: 4,
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: '0.05em',
            color: '#000',
            background: certBadgeColor(level),
        }}>
            {level}
        </span>
    );
}

const PAGE_SIZE = 15;

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function CertifiedPage() {
    const { user } = useAuth();
    const [tab, setTab] = useState<'exam' | 'my-certs' | 'directory'>('exam');

    const tabs: { id: 'exam' | 'my-certs' | 'directory'; label: string }[] = [
        { id: 'exam',      label: 'EXAM' },
        { id: 'my-certs',  label: 'MY CERTIFICATES' },
        { id: 'directory', label: 'DIRECTORY' },
    ];

    return (
        <div style={{ padding: '24px 32px', fontFamily: 'var(--font-mono)', maxWidth: 960, margin: '0 auto' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
                <Award size={22} style={{ color: 'var(--amber)' }} />
                <h1 style={{ fontSize: 20, fontWeight: 700, letterSpacing: '0.1em', margin: 0 }}>
                    AQOE CERTIFIED
                </h1>
                <span style={{ fontSize: 11, color: 'var(--text-dim)', marginLeft: 4 }}>
                    Developer Certification Program
                </span>
            </div>

            {/* Tab bar */}
            <div style={{ display: 'flex', gap: 4, marginBottom: 24, borderBottom: '1px solid var(--border)' }}>
                {tabs.map(t => (
                    <button
                        key={t.id}
                        onClick={() => setTab(t.id)}
                        style={{
                            padding: '8px 20px',
                            fontSize: 12,
                            fontWeight: 700,
                            letterSpacing: '0.08em',
                            border: 'none',
                            background: 'none',
                            cursor: 'pointer',
                            color: tab === t.id ? 'var(--amber)' : 'var(--text-dim)',
                            borderBottom: tab === t.id ? '2px solid var(--amber)' : '2px solid transparent',
                        }}
                    >
                        {t.label}
                    </button>
                ))}
            </div>

            {tab === 'exam'      && <ExamTab user={user} />}
            {tab === 'my-certs' && <MyCertsTab />}
            {tab === 'directory' && <DirectoryTab />}
        </div>
    );
}

// ── EXAM TAB ──────────────────────────────────────────────────────────────────

function ExamTab({ user }: { user: any }) {
    const [info, setInfo] = useState<ExamInfo | null>(null);
    const [status, setStatus] = useState<MyStatus | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    // Exam session state
    const [sessionId, setSessionId] = useState<string | null>(null);
    const [questions, setQuestions] = useState<ExamQuestion[]>([]);
    const [answers, setAnswers] = useState<Record<string, number>>({});
    const [submitting, setSubmitting] = useState(false);
    const [result, setResult] = useState<any>(null);

    const load = useCallback(async () => {
        setLoading(true);
        try {
            const [infoRes, statusRes] = await Promise.all([
                apiClient.get('/api/v1/aqoe-certified/info'),
                apiClient.get('/api/v1/aqoe-certified/my-status'),
            ]);
            setInfo(infoRes.data);
            setStatus(statusRes.data);
        } catch (e: any) {
            setError(e.response?.data?.detail?.message || 'Failed to load exam info');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => { load(); }, [load]);

    const startExam = async () => {
        try {
            const r = await apiClient.post('/api/v1/aqoe-certified/start');
            setSessionId(r.data.session_id);
            setQuestions(r.data.questions);
            setAnswers({});
            setResult(null);
            await load();
        } catch (e: any) {
            setError(e.response?.data?.detail?.message || e.response?.data?.detail || 'Failed to start exam');
        }
    };

    const submitExam = async () => {
        if (!sessionId) return;
        setSubmitting(true);
        try {
            const answerList = Object.entries(answers).map(([question_id, selected_option]) => ({
                question_id,
                selected_option,
            }));
            const r = await apiClient.post('/api/v1/aqoe-certified/submit', {
                session_id: sessionId,
                answers: answerList,
            });
            setResult(r.data);
            setSessionId(null);
            setQuestions([]);
            await load();
        } catch (e: any) {
            setError(e.response?.data?.detail?.message || 'Submission failed');
        } finally {
            setSubmitting(false);
        }
    };

    if (loading) return <div style={{ color: 'var(--text-dim)', fontSize: 13 }}><Loader2 size={14} style={{ marginRight: 6 }} />Loading…</div>;

    // Result screen
    if (result) return (
        <div style={{ maxWidth: 600 }}>
            <div style={{
                padding: 24,
                borderRadius: 8,
                border: `2px solid ${result.passed ? 'var(--mint)' : 'var(--red)'}`,
                background: 'var(--card-bg)',
            }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
                    {result.passed
                        ? <CheckCircle size={28} color="var(--mint)" />
                        : <XCircle size={28} color="var(--red)" />}
                    <span style={{ fontSize: 20, fontWeight: 700 }}>
                        {result.passed ? 'PASSED' : 'NOT PASSED'}
                    </span>
                </div>
                <div style={{ fontSize: 32, fontWeight: 900, marginBottom: 8 }}>
                    {result.score_pct}%
                </div>
                <div style={{ fontSize: 13, color: 'var(--text-dim)', marginBottom: 16 }}>
                    {result.correct_answers} / {result.total_questions} correct
                </div>
                {result.passed && result.certificate && (
                    <div style={{ marginBottom: 16 }}>
                        <LevelBadge level={result.level} />
                        <div style={{ fontSize: 12, color: 'var(--text-dim)', marginTop: 8 }}>
                            Certificate: <code style={{ color: 'var(--amber)' }}>{result.certificate.cert_id}</code>
                        </div>
                    </div>
                )}
                <p style={{ fontSize: 13, color: 'var(--text-dim)', margin: '0 0 16px' }}>{result.message}</p>
                <button
                    onClick={() => { setResult(null); load(); }}
                    style={{ padding: '8px 20px', borderRadius: 4, border: '1px solid var(--border)', background: 'none', cursor: 'pointer', color: 'var(--text)', fontSize: 12 }}
                >
                    <RefreshCw size={12} style={{ marginRight: 6 }} />Back to Exam Info
                </button>
            </div>
        </div>
    );

    // Active exam
    if (sessionId && questions.length > 0) return (
        <div style={{ maxWidth: 700 }}>
            {error && <ErrorBanner msg={error} />}
            <div style={{ fontSize: 12, color: 'var(--text-dim)', marginBottom: 20 }}>
                {Object.keys(answers).length} / {questions.length} answered
            </div>
            {questions.map((q, idx) => (
                <div key={q.id} style={{ marginBottom: 24, padding: 16, borderRadius: 6, border: '1px solid var(--border)', background: 'var(--card-bg)' }}>
                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 12 }}>
                        <span style={{ color: 'var(--amber)', marginRight: 8 }}>Q{idx + 1}.</span>{q.text}
                    </div>
                    {q.options.map((opt, oi) => (
                        <label key={oi} style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, cursor: 'pointer', fontSize: 13, color: answers[q.id] === oi ? 'var(--amber)' : 'var(--text)' }}>
                            <input
                                type="radio"
                                name={q.id}
                                checked={answers[q.id] === oi}
                                onChange={() => setAnswers(prev => ({ ...prev, [q.id]: oi }))}
                            />
                            {opt}
                        </label>
                    ))}
                </div>
            ))}
            <button
                onClick={submitExam}
                disabled={submitting || Object.keys(answers).length < questions.length}
                style={{
                    padding: '10px 28px', borderRadius: 4, border: 'none',
                    background: Object.keys(answers).length === questions.length ? 'var(--amber)' : 'var(--border)',
                    color: '#000', fontWeight: 700, fontSize: 13, cursor: Object.keys(answers).length === questions.length ? 'pointer' : 'not-allowed',
                }}
            >
                {submitting ? <Loader2 size={14} /> : 'Submit Exam'}
            </button>
            {Object.keys(answers).length < questions.length && (
                <div style={{ marginTop: 8, fontSize: 11, color: 'var(--text-dim)' }}>
                    Answer all {questions.length} questions to submit
                </div>
            )}
        </div>
    );

    // Info / start screen
    return (
        <div style={{ maxWidth: 680 }}>
            {error && <ErrorBanner msg={error} />}

            {/* Status banner */}
            {status?.certified && (
                <div style={{ padding: '12px 16px', borderRadius: 6, border: '1px solid var(--amber)', background: 'var(--card-bg)', marginBottom: 20, display: 'flex', alignItems: 'center', gap: 12 }}>
                    <Star size={16} style={{ color: 'var(--amber)' }} />
                    <span style={{ fontSize: 13 }}>
                        You are <strong>{status.current_level}</strong> — cert valid until{' '}
                        <span style={{ color: 'var(--amber)' }}>{status.cert_expires_at?.split('T')[0]}</span>
                    </span>
                </div>
            )}

            {/* Format card */}
            {info && (
                <div style={{ padding: 20, borderRadius: 8, border: '1px solid var(--border)', background: 'var(--card-bg)', marginBottom: 20 }}>
                    <div style={{ fontSize: 14, fontWeight: 700, marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                        <BookOpen size={15} style={{ color: 'var(--amber)' }} />
                        EXAM FORMAT
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, fontSize: 13, marginBottom: 20 }}>
                        <div><span style={{ color: 'var(--text-dim)' }}>Questions shown:</span> {info.exam_format.questions_shown} of {info.exam_format.total_pool}</div>
                        <div><span style={{ color: 'var(--text-dim)' }}>Time limit:</span> {info.exam_format.time_limit_minutes} min</div>
                        <div><span style={{ color: 'var(--text-dim)' }}>Passing score:</span> {info.passing_score_pct}%</div>
                        <div><span style={{ color: 'var(--text-dim)' }}>Validity:</span> {info.certificate_validity_years} years</div>
                    </div>

                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Certificate Levels</div>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                        <thead>
                            <tr style={{ color: 'var(--text-dim)', borderBottom: '1px solid var(--border)' }}>
                                <th style={{ textAlign: 'left', padding: '4px 0' }}>Level</th>
                                <th style={{ textAlign: 'left', padding: '4px 0' }}>Score Range</th>
                            </tr>
                        </thead>
                        <tbody>
                            {info.levels.map(l => (
                                <tr key={l.level} style={{ borderBottom: '1px solid var(--border)' }}>
                                    <td style={{ padding: '8px 0' }}><LevelBadge level={l.level} /></td>
                                    <td style={{ padding: '8px 0', color: 'var(--text-dim)' }}>{l.min_pct}% – {l.max_pct}%</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {/* Attempt status */}
            <div style={{ marginBottom: 20, fontSize: 13 }}>
                <span style={{ color: 'var(--text-dim)' }}>Attempts remaining: </span>
                <strong style={{ color: (status?.attempts_remaining ?? 0) > 0 ? 'var(--mint)' : 'var(--red)' }}>
                    {status?.attempts_remaining ?? 0}
                </strong>
                {status?.best_score_pct != null && (
                    <span style={{ marginLeft: 16, color: 'var(--text-dim)' }}>
                        Best score: <strong>{status.best_score_pct}%</strong>
                    </span>
                )}
            </div>

            <button
                onClick={startExam}
                disabled={(status?.attempts_remaining ?? 0) < 1}
                style={{
                    padding: '10px 28px', borderRadius: 4, border: 'none',
                    background: (status?.attempts_remaining ?? 0) > 0 ? 'var(--amber)' : 'var(--border)',
                    color: '#000', fontWeight: 700, fontSize: 13,
                    cursor: (status?.attempts_remaining ?? 0) > 0 ? 'pointer' : 'not-allowed',
                }}
            >
                {(status?.attempts_remaining ?? 0) > 0 ? 'Start Exam' : 'No Attempts — Contact Admin'}
            </button>
        </div>
    );
}

// ── MY CERTIFICATES TAB ───────────────────────────────────────────────────────

function MyCertsTab() {
    const [status, setStatus] = useState<MyStatus | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        apiClient.get('/api/v1/aqoe-certified/my-status')
            .then(r => setStatus(r.data))
            .catch(e => setError(e.response?.data?.detail?.message || 'Failed to load'))
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div style={{ color: 'var(--text-dim)', fontSize: 13 }}><Loader2 size={14} style={{ marginRight: 6 }} />Loading…</div>;
    if (error) return <ErrorBanner msg={error} />;
    if (!status?.all_certs.length) return (
        <div style={{ color: 'var(--text-dim)', fontSize: 13, padding: 20, textAlign: 'center' }}>
            No certificates yet. Take the exam to earn your badge.
        </div>
    );

    return (
        <div style={{ maxWidth: 680 }}>
            {status.all_certs.map(cert => (
                <div key={cert.cert_id} style={{ padding: 20, borderRadius: 8, border: '1px solid var(--border)', background: 'var(--card-bg)', marginBottom: 16 }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
                        <LevelBadge level={cert.level} />
                        <span style={{ fontSize: 22, fontWeight: 900, color: 'var(--amber)' }}>
                            {cert.score_pct}%
                        </span>
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text-dim)', marginBottom: 4 }}>
                        <code>{cert.cert_id}</code>
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--text-dim)' }}>
                        Issued: {cert.issued_at.split('T')[0]}
                        {isExpiredCert((status.all_certs.find(c => c.cert_id === cert.cert_id) as any)?.expires_at || '') && (
                            <span style={{ marginLeft: 8, color: 'var(--red)' }}>[EXPIRED]</span>
                        )}
                    </div>
                </div>
            ))}
        </div>
    );
}

// ── DIRECTORY TAB ─────────────────────────────────────────────────────────────

function DirectoryTab() {
    const [entries, setEntries] = useState<DirectoryEntry[]>([]);
    const [total, setTotal] = useState(0);
    const [offset, setOffset] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    const load = useCallback(async (off: number) => {
        setLoading(true);
        try {
            const r = await apiClient.get(`/api/v1/aqoe-certified/directory?offset=${off}&limit=${PAGE_SIZE}`);
            setEntries(r.data.certified_partners);
            setTotal(r.data.total);
            setOffset(off);
        } catch (e: any) {
            setError(e.response?.data?.detail?.message || 'Failed to load directory');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => { load(0); }, [load]);

    const canPrev = offset > 0;
    const canNext = offset + PAGE_SIZE < total;

    if (loading) return <div style={{ color: 'var(--text-dim)', fontSize: 13 }}><Loader2 size={14} style={{ marginRight: 6 }} />Loading…</div>;
    if (error) return <ErrorBanner msg={error} />;
    if (!entries.length) return (
        <div style={{ color: 'var(--text-dim)', fontSize: 13, padding: 20, textAlign: 'center' }}>
            No certified developers yet. Be the first!
        </div>
    );

    return (
        <div style={{ maxWidth: 760 }}>
            <div style={{ fontSize: 12, color: 'var(--text-dim)', marginBottom: 12 }}>
                {total} certified developer{total !== 1 ? 's' : ''} worldwide
            </div>

            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                <thead>
                    <tr style={{ color: 'var(--text-dim)', borderBottom: '1px solid var(--border)' }}>
                        <th style={{ textAlign: 'left', padding: '6px 8px' }}>Developer</th>
                        <th style={{ textAlign: 'left', padding: '6px 8px' }}>Level</th>
                        <th style={{ textAlign: 'left', padding: '6px 8px' }}>Score</th>
                        <th style={{ textAlign: 'left', padding: '6px 8px' }}>Issued</th>
                        <th style={{ textAlign: 'left', padding: '6px 8px' }}>Expires</th>
                    </tr>
                </thead>
                <tbody>
                    {entries.map(e => (
                        <tr key={e.cert_id} style={{ borderBottom: '1px solid var(--border)' }}>
                            <td style={{ padding: '8px' }}>{e.partner_name}</td>
                            <td style={{ padding: '8px' }}><LevelBadge level={e.level} /></td>
                            <td style={{ padding: '8px', fontWeight: 700 }}>{e.score_pct}%</td>
                            <td style={{ padding: '8px', color: 'var(--text-dim)' }}>{e.issued_at.split('T')[0]}</td>
                            <td style={{ padding: '8px', color: isExpiredCert(e.expires_at) ? 'var(--red)' : 'var(--text-dim)' }}>
                                {e.expires_at.split('T')[0]}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>

            {/* Pagination */}
            {(canPrev || canNext) && (
                <div style={{ display: 'flex', gap: 8, marginTop: 16, alignItems: 'center', fontSize: 12, color: 'var(--text-dim)' }}>
                    <button onClick={() => load(offset - PAGE_SIZE)} disabled={!canPrev}
                        style={{ padding: '4px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'none', cursor: canPrev ? 'pointer' : 'not-allowed', color: 'var(--text)' }}>
                        <ChevronLeft size={12} />
                    </button>
                    <span>{offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}</span>
                    <button onClick={() => load(offset + PAGE_SIZE)} disabled={!canNext}
                        style={{ padding: '4px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'none', cursor: canNext ? 'pointer' : 'not-allowed', color: 'var(--text)' }}>
                        <ChevronRight size={12} />
                    </button>
                </div>
            )}
        </div>
    );
}
