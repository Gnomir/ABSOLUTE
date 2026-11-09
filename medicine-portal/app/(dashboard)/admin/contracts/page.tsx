'use client';

import { useCallback, useEffect, useState } from 'react';
import {
    AlertTriangle, Check, FileText, Loader2, Lock, PlusCircle, Save, Search, ShieldAlert, Unlock, Users,
} from 'lucide-react';
import { useAuth } from '@/lib/context/auth-context';
import apiClient, { extractApiError } from '@/lib/api-client';

// K-245 (06.09.2026, партнерське прохання): "Контрактні пакети не
// відображаються на сайті та не доступні для самостійного оформлення
// користувачами. Вони створюються і налаштовуються виключно
// адміністратором через адмінпанель на підставі офіційного договору."
// Бекенд: api/routes/admin_contracts.py. Форма дзеркалить ту саму
// структуру полів, що й стандартні тарифи (api/utils/license_v2.py::
// _TIER_DEFAULTS_V2), але всі поля порожні до заповнення адміністратором.

const ALL_TOOLS = ['screening', 'admet', 'chemistry', 'genomics', 'compliance'] as const;
const TOOL_LABEL: Record<string, string> = {
    screening: 'СКРИНІНГ',
    admet: 'ADMET',
    chemistry: 'ХІМІЯ / VQE',
    genomics: 'ГЕНОМІКА',
    compliance: 'КОМПЛАЄНС (EU AI Act)',
};

interface ContractState {
    license_key: string;
    user_id: string;
    tier: string;
    status: string;
    expires_at: string | null;
    max_qubits: number | null;
    calls_per_day: number | null;
    requests_per_minute: number | null;
    search_credits: number | null;
    verify_credits: number | null;
    cert_credits: number | null;
    chip_slots: number | null;
    allowed_tools: string[] | null;
    coalition_tier: string | null;
    sovereign_mode: boolean | null;
    is_configured: boolean;
    missing_fields: string[];
    // K-306 (19.09.2026): the contract's own paper trail -- separate
    // from the numeric access limits above, modeled on a real pharma
    // software license agreement's Term/Confidentiality/Notices
    // sections (see api/routes/admin_contracts.py for the source).
    contract_number: string | null;
    signed_date: string | null;
    governing_law: string | null;
    confidentiality_survives: boolean | null;
    permitted_use_scope: string | null;
    signatory_contact: string | null;
    notes: string | null;
}

interface ContractListItem {
    user_id: string;
    license_key: string;
    status: string;
    created_at: string | null;
    expires_at: string | null;
    is_configured: boolean;
    contract_number: string | null;
}

const inputStyle: React.CSSProperties = {
    background: 'var(--bg-input, var(--bg-panel))', border: '1px solid var(--border)',
    color: 'var(--text-primary)', padding: '0.5rem 0.6rem', fontFamily: 'var(--font-mono)',
    fontSize: '0.72rem', width: '100%',
};
const labelStyle: React.CSSProperties = {
    fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)',
    letterSpacing: '0.05em', marginBottom: '0.3rem', display: 'block', textTransform: 'uppercase',
};
const panelStyle: React.CSSProperties = {
    background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1rem',
};

export default function AdminContractsPage() {
    const { user, isLoading: authLoading } = useAuth();

    const [userId, setUserId] = useState('');
    const [notes, setNotes] = useState('');
    const [contract, setContract] = useState<ContractState | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [info, setInfo] = useState<string | null>(null);

    // Draft values for the PATCH form -- empty strings, not 0/false, so a
    // field an admin hasn't touched is never mistaken for "set to zero".
    const [draft, setDraft] = useState<Record<string, string>>({
        max_qubits: '', calls_per_day: '', requests_per_minute: '',
        search_credits: '', verify_credits: '', cert_credits: '',
        chip_slots: '', coalition_tier: '',
        // K-306: contract paper trail, separate from numeric limits above.
        expires_at: '', contract_number: '', signed_date: '',
        governing_law: '', permitted_use_scope: '', signatory_contact: '',
        notes: '',
    });
    const [draftTools, setDraftTools] = useState<Set<string>>(new Set());
    const [draftConfidentialitySurvives, setDraftConfidentialitySurvives] = useState(true);
    const [saving, setSaving] = useState(false);

    const [allContracts, setAllContracts] = useState<ContractListItem[] | null>(null);
    const [listLoading, setListLoading] = useState(false);
    const [listError, setListError] = useState<string | null>(null);

    const loadAllContracts = useCallback(async () => {
        setListLoading(true);
        setListError(null);
        try {
            const r = await apiClient.get<{ contracts: ContractListItem[] }>('/admin/contracts');
            setAllContracts(r.data.contracts);
        } catch (err: unknown) {
            setListError(extractApiError(err, 'Не вдалося завантажити список контрактників'));
        } finally {
            setListLoading(false);
        }
    }, []);

    useEffect(() => { loadAllContracts(); }, [loadAllContracts]);

    const syncDraftFromContract = useCallback((c: ContractState) => {
        setDraft({
            max_qubits: c.max_qubits?.toString() ?? '',
            calls_per_day: c.calls_per_day?.toString() ?? '',
            requests_per_minute: c.requests_per_minute?.toString() ?? '',
            search_credits: c.search_credits?.toString() ?? '',
            verify_credits: c.verify_credits?.toString() ?? '',
            cert_credits: c.cert_credits?.toString() ?? '',
            chip_slots: c.chip_slots?.toString() ?? '',
            coalition_tier: c.coalition_tier ?? '',
            // K-306: dates come back as full ISO timestamps -- trim to
            // yyyy-mm-dd for the <input type="date"> fields below.
            expires_at: c.expires_at ? c.expires_at.slice(0, 10) : '',
            contract_number: c.contract_number ?? '',
            signed_date: c.signed_date ? c.signed_date.slice(0, 10) : '',
            governing_law: c.governing_law ?? '',
            permitted_use_scope: c.permitted_use_scope ?? '',
            signatory_contact: c.signatory_contact ?? '',
            notes: c.notes ?? '',
        });
        setDraftTools(new Set(c.allowed_tools ?? []));
        setDraftConfidentialitySurvives(c.confidentiality_survives ?? true);
    }, []);

    async function loadContract(idOverride?: string) {
        const id = (idOverride ?? userId).trim();
        if (!id) return;
        setLoading(true);
        setError(null);
        setInfo(null);
        try {
            const r = await apiClient.get<ContractState>(`/admin/contracts/${encodeURIComponent(id)}`);
            setContract(r.data);
            syncDraftFromContract(r.data);
        } catch (err: unknown) {
            setContract(null);
            setError(extractApiError(err, 'Контракт не знайдено для цього user_id'));
        } finally {
            setLoading(false);
        }
    }

    async function createContract() {
        if (!userId.trim()) return;
        setLoading(true);
        setError(null);
        setInfo(null);
        try {
            await apiClient.post('/admin/contracts', { user_id: userId.trim(), notes: notes.trim() || undefined });
            setInfo('Контрактний пакет створено — повний доступ до всіх інструментів надано одразу. Звужте ліміти нижче, якщо договір це передбачає.');
            await loadContract();
            await loadAllContracts();
        } catch (err: unknown) {
            setError(extractApiError(err, 'Не вдалося створити контрактний пакет'));
        } finally {
            setLoading(false);
        }
    }

    function toggleTool(tool: string) {
        setDraftTools(prev => {
            const next = new Set(prev);
            if (next.has(tool)) next.delete(tool); else next.add(tool);
            return next;
        });
    }

    async function saveDraft() {
        if (!contract) return;
        setSaving(true);
        setError(null);
        setInfo(null);
        try {
            const body: Record<string, unknown> = {
                allowed_tools: Array.from(draftTools),
                confidentiality_survives: draftConfidentialitySurvives,
            };
            const numeric: [string, keyof typeof draft][] = [
                ['max_qubits', 'max_qubits'], ['calls_per_day', 'calls_per_day'],
                ['requests_per_minute', 'requests_per_minute'], ['search_credits', 'search_credits'],
                ['verify_credits', 'verify_credits'], ['cert_credits', 'cert_credits'],
                ['chip_slots', 'chip_slots'],
            ];
            for (const [field, draftKey] of numeric) {
                const v = draft[draftKey];
                if (v.trim() !== '') body[field] = Number(v);
            }
            if (draft.coalition_tier.trim() !== '') body.coalition_tier = draft.coalition_tier.trim();

            // K-306: contract paper trail -- text fields sent as-is, dates
            // (yyyy-mm-dd from <input type="date">) sent as full ISO
            // datetimes so the backend's Optional[datetime] parses cleanly.
            const text: [string, keyof typeof draft][] = [
                ['contract_number', 'contract_number'],
                ['governing_law', 'governing_law'],
                ['permitted_use_scope', 'permitted_use_scope'],
                ['signatory_contact', 'signatory_contact'],
                ['notes', 'notes'],
            ];
            for (const [field, draftKey] of text) {
                const v = draft[draftKey];
                if (v.trim() !== '') body[field] = v.trim();
            }
            if (draft.expires_at.trim() !== '') body.expires_at = `${draft.expires_at}T00:00:00Z`;
            if (draft.signed_date.trim() !== '') body.signed_date = `${draft.signed_date}T00:00:00Z`;

            const r = await apiClient.patch<ContractState>(
                `/admin/contracts/${encodeURIComponent(contract.user_id)}`, body
            );
            setContract(r.data);
            syncDraftFromContract(r.data);
            setInfo(r.data.is_configured
                ? 'Збережено. Пакет повністю налаштовано — доступ до інструментів розблоковано.'
                : 'Збережено частково. Ще не заповнено: ' + r.data.missing_fields.join(', '));
        } catch (err: unknown) {
            setError(extractApiError(err, 'Не вдалося зберегти зміни'));
        } finally {
            setSaving(false);
        }
    }

    if (authLoading) {
        return (
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4rem' }}>
                <Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
            </div>
        );
    }

    if (user?.role !== 'admin') {
        return (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', minHeight: '50vh', gap: '0.75rem' }}>
                <ShieldAlert size={48} style={{ color: 'var(--red)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)' }}>
                    ПОТРІБЕН ДОСТУП АДМІНІСТРАТОРА
                </span>
            </div>
        );
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', maxWidth: '760px' }}>
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)', borderLeft: '3px solid var(--cyan)', padding: '0.875rem 1.125rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <FileText size={14} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', fontWeight: 700, letterSpacing: '0.08em', color: 'var(--text-primary)', textTransform: 'uppercase', margin: 0 }}>
                        КОНТРАКТНІ ПАКЕТИ
                    </h1>
                </div>
                <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>
                    Індивідуальні умови для фармкомпаній, клінік, університетів, держустанов — на підставі офіційного договору. Не відображається на /billing, не оформлюється самостійно.
                </p>
            </div>

            <div style={panelStyle}>
                <label style={labelStyle}>USER_ID (EMAIL ПРЕДСТАВНИКА ОРГАНІЗАЦІЇ)</label>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <input style={inputStyle} value={userId} onChange={e => setUserId(e.target.value)}
                        placeholder="contact@university.edu" />
                    <button onClick={() => loadContract()} disabled={loading || !userId.trim()}
                        style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', color: 'var(--text-primary)', padding: '0.5rem 0.8rem', display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', cursor: 'pointer' }}>
                        <Search size={12} /> ЗНАЙТИ
                    </button>
                    <button onClick={createContract} disabled={loading || !userId.trim()}
                        style={{ background: 'var(--cyan)', border: 'none', color: 'var(--bg-void)', padding: '0.5rem 0.8rem', display: 'flex', alignItems: 'center', gap: '0.3rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer' }}>
                        <PlusCircle size={12} /> СТВОРИТИ / ПЕРЕВЕСТИ У КОНТРАКТ
                    </button>
                </div>
                <input style={{ ...inputStyle, marginTop: '0.5rem' }} value={notes} onChange={e => setNotes(e.target.value)}
                    placeholder="Примітка: № договору, дата, обсяг (лише для створення)" />
            </div>

            <div style={panelStyle}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                    <Users size={13} style={{ color: 'var(--cyan)' }} />
                    <label style={{ ...labelStyle, margin: 0 }}>
                        КОНТРАКТНІ КОРИСТУВАЧІ{allContracts ? ` (${allContracts.length})` : ''}
                    </label>
                    {listLoading && <Loader2 size={12} style={{ color: 'var(--text-dim)', animation: 'spin 1s linear infinite', marginLeft: 'auto' }} />}
                </div>

                {listError && (
                    <div style={{ display: 'flex', gap: '0.4rem', alignItems: 'flex-start', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--red)' }}>
                        <AlertTriangle size={13} style={{ flexShrink: 0, marginTop: '0.1rem' }} /> {listError}
                    </div>
                )}

                {!listError && allContracts && allContracts.length === 0 && (
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>
                        Ще немає жодного контрактного користувача.
                    </span>
                )}

                {!listError && allContracts && allContracts.length > 0 && (
                    <div style={{ overflowX: 'auto' }}>
                        <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.65rem' }}>
                            <thead>
                                <tr style={{ borderBottom: '1px solid var(--border)', textAlign: 'left', color: 'var(--text-dim)' }}>
                                    <th style={{ padding: '0.4rem 0.5rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>USER_ID</th>
                                    <th style={{ padding: '0.4rem 0.5rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>ДОДАНО В ГРУПУ</th>
                                    <th style={{ padding: '0.4rem 0.5rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>СТАТУС</th>
                                    <th style={{ padding: '0.4rem 0.5rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>№ ДОГОВОРУ</th>
                                    <th style={{ padding: '0.4rem 0.5rem' }} />
                                </tr>
                            </thead>
                            <tbody>
                                {allContracts.map(c => (
                                    <tr key={c.license_key} style={{ borderBottom: '1px solid var(--border)' }}>
                                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-primary)' }}>{c.user_id}</td>
                                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>
                                            {c.created_at ? new Date(c.created_at).toLocaleDateString('uk-UA') : '—'}
                                        </td>
                                        <td style={{ padding: '0.4rem 0.5rem' }}>
                                            <span style={{ color: c.is_configured ? 'var(--mint)' : 'var(--red)', fontWeight: 700 }}>
                                                {c.is_configured ? 'НАЛАШТОВАНО' : 'НЕ НАЛАШТОВАНО'}
                                            </span>
                                        </td>
                                        <td style={{ padding: '0.4rem 0.5rem', color: 'var(--text-dim)' }}>{c.contract_number ?? '—'}</td>
                                        <td style={{ padding: '0.4rem 0.5rem', textAlign: 'right' }}>
                                            <button
                                                onClick={() => { setUserId(c.user_id); loadContract(c.user_id); }}
                                                style={{ background: 'none', border: '1px solid var(--border)', color: 'var(--cyan)', padding: '0.25rem 0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', cursor: 'pointer' }}
                                            >
                                                ВІДКРИТИ
                                            </button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </div>

            {error && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--red)', color: 'var(--red)', padding: '0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                    <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} /> {error}
                </div>
            )}
            {info && (
                <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--mint)', color: 'var(--mint)', padding: '0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                    <Check size={14} style={{ flexShrink: 0, marginTop: '0.1rem' }} /> {info}
                </div>
            )}

            {contract && (
                <>
                    <div style={{
                        background: 'var(--bg-panel)', padding: '0.7rem 1rem', display: 'flex', alignItems: 'center', gap: '0.5rem',
                        border: `1px solid ${contract.is_configured ? 'var(--mint)' : 'var(--red)'}`,
                    }}>
                        {contract.is_configured
                            ? <Unlock size={14} style={{ color: 'var(--mint)' }} />
                            : <Lock size={14} style={{ color: 'var(--red)' }} />}
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: contract.is_configured ? 'var(--mint)' : 'var(--red)' }}>
                            {contract.is_configured
                                ? 'НАЛАШТОВАНО — доступ до інструментів розблоковано'
                                : `НЕ НАЛАШТОВАНО — доступ заблоковано (бракує: ${contract.missing_fields.join(', ') || '—'})`}
                        </span>
                        <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                            {contract.license_key}
                        </span>
                    </div>

                    {/* K-306: expires_at was fetched from the API but never
                        shown anywhere in this UI -- an admin had no way to
                        see when a contract actually expires. */}
                    {contract.expires_at && (
                        <div style={{
                            background: 'var(--bg-panel)', padding: '0.5rem 1rem',
                            fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)',
                        }}>
                            ДІЄ ДО: <span style={{ color: 'var(--text-primary)', fontWeight: 700 }}>
                                {new Date(contract.expires_at).toLocaleDateString('uk-UA')}
                            </span>
                            {new Date(contract.expires_at) < new Date() && (
                                <span style={{ color: 'var(--red)', marginLeft: '0.5rem', fontWeight: 700 }}>
                                    ПРОТЕРМІНОВАНО
                                </span>
                            )}
                        </div>
                    )}

                    <div style={panelStyle}>
                        <label style={labelStyle}>ДОСТУПНІ ІНСТРУМЕНТИ</label>
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem' }}>
                            {ALL_TOOLS.map(tool => (
                                <label key={tool} style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', cursor: 'pointer' }}>
                                    <input type="checkbox" checked={draftTools.has(tool)} onChange={() => toggleTool(tool)} />
                                    {TOOL_LABEL[tool]}
                                </label>
                            ))}
                        </div>
                    </div>

                    <div style={{ ...panelStyle, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                        {([
                            ['max_qubits', 'MAX QUBITS (на виклик)'],
                            ['requests_per_minute', 'ЗАПИТІВ/ХВИЛИНУ'],
                            ['calls_per_day', 'ВИКЛИКІВ/ДЕНЬ'],
                            ['search_credits', 'SEARCH CREDITS/МІС'],
                            ['verify_credits', 'VERIFY CREDITS/МІС'],
                            ['cert_credits', 'CERT CREDITS/МІС'],
                            ['chip_slots', 'CHIP SLOTS'],
                            ['coalition_tier', 'COALITION TIER'],
                        ] as [keyof typeof draft, string][]).map(([field, label]) => (
                            <div key={field}>
                                <label style={labelStyle}>{label}</label>
                                <input
                                    style={inputStyle}
                                    value={draft[field]}
                                    onChange={e => setDraft(prev => ({ ...prev, [field]: e.target.value }))}
                                    placeholder="не встановлено"
                                    type={field === 'coalition_tier' ? 'text' : 'number'}
                                />
                            </div>
                        ))}
                    </div>

                    {/* K-306 (19.09.2026): умови самого договору/NDA --
                        свідомо ОКРЕМА панель від числових лімітів вище
                        (партнерське прохання: "умови, які повинні бути в
                        окремому від общого запису"). Структура за реальним,
                        публічно поданим договором ліцензування ПЗ (J&J/
                        Diversinet, SEC EDGAR exhibit 4.3, 2012) -- Term,
                        Confidentiality/Survival, Notices, permitted-use scope. */}
                    <div style={panelStyle}>
                        <label style={{ ...labelStyle, color: 'var(--text-primary)', fontSize: '0.68rem', marginBottom: '0.6rem' }}>
                            УМОВИ ДОГОВОРУ / NDA
                        </label>
                        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                            <div>
                                <label style={labelStyle}>ДІЄ ДО (EXPIRES_AT)</label>
                                <input style={inputStyle} type="date" value={draft.expires_at}
                                    onChange={e => setDraft(prev => ({ ...prev, expires_at: e.target.value }))} />
                            </div>
                            <div>
                                <label style={labelStyle}>№ ДОГОВОРУ</label>
                                <input style={inputStyle} value={draft.contract_number}
                                    onChange={e => setDraft(prev => ({ ...prev, contract_number: e.target.value }))}
                                    placeholder="не встановлено" />
                            </div>
                            <div>
                                <label style={labelStyle}>ДАТА ПІДПИСАННЯ</label>
                                <input style={inputStyle} type="date" value={draft.signed_date}
                                    onChange={e => setDraft(prev => ({ ...prev, signed_date: e.target.value }))} />
                            </div>
                            <div>
                                <label style={labelStyle}>ЮРИСДИКЦІЯ (GOVERNING LAW)</label>
                                <input style={inputStyle} value={draft.governing_law}
                                    onChange={e => setDraft(prev => ({ ...prev, governing_law: e.target.value }))}
                                    placeholder="напр. Україна" />
                            </div>
                            <div>
                                <label style={labelStyle}>КОНТАКТ ПІДПИСАНТА</label>
                                <input style={inputStyle} value={draft.signatory_contact}
                                    onChange={e => setDraft(prev => ({ ...prev, signatory_contact: e.target.value }))}
                                    placeholder="ім'я, посада, email" />
                            </div>
                            <div style={{ display: 'flex', alignItems: 'flex-end' }}>
                                <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-primary)', cursor: 'pointer' }}>
                                    <input type="checkbox" checked={draftConfidentialitySurvives}
                                        onChange={e => setDraftConfidentialitySurvives(e.target.checked)} />
                                    NDA ДІЄ ПІСЛЯ ЗАВЕРШЕННЯ ДОГОВОРУ
                                </label>
                            </div>
                        </div>
                        <div style={{ marginTop: '0.75rem' }}>
                            <label style={labelStyle}>ДОЗВОЛЕНЕ ВИКОРИСТАННЯ (PERMITTED USE SCOPE)</label>
                            <textarea style={{ ...inputStyle, minHeight: '3rem', resize: 'vertical' }}
                                value={draft.permitted_use_scope}
                                onChange={e => setDraft(prev => ({ ...prev, permitted_use_scope: e.target.value }))}
                                placeholder="напр. скринінг сполук для внутрішніх R&D-проєктів організації, без сублічензування" />
                        </div>
                        <div style={{ marginTop: '0.75rem' }}>
                            <label style={labelStyle}>ПРИМІТКИ</label>
                            <textarea style={{ ...inputStyle, minHeight: '3rem', resize: 'vertical' }}
                                value={draft.notes}
                                onChange={e => setDraft(prev => ({ ...prev, notes: e.target.value }))}
                                placeholder="вільний текст" />
                        </div>
                    </div>

                    <button onClick={saveDraft} disabled={saving}
                        style={{ background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', padding: '0.6rem 1rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, cursor: 'pointer', width: 'fit-content' }}>
                        {saving ? <Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} /> : <Save size={13} />}
                        ЗБЕРЕГТИ ЗМІНИ
                    </button>
                </>
            )}
        </div>
    );
}
