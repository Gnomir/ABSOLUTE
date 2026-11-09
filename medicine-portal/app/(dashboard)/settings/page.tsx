'use client';

import SettingsLayout from '@/components/SettingsLayout';
import TabNavigation from '@/components/TabNavigation';
import apiClient, { extractApiError } from '@/lib/api-client';
import { Bell, Cpu, Database, Key, Loader2, Moon, Plus, Shield, Trash2, Users, Zap } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { OrgService, OrgSummary, OrgDetail } from '@/lib/services/org-service';

interface Profile { email: string; full_name: string; phone: string; company: string; }

const tabs = [
    { id: 'profile',         label: 'Профіль',            description: 'Особисті дані' },
    { id: 'preferences',     label: 'Налаштування',       description: 'Інтерфейс і сповіщення' },
    { id: 'api',             label: 'API і ключі',        description: 'Ліцензія та токени' },
    { id: 'security',        label: 'Безпека',             description: 'Пароль і 2FA' },
    { id: 'compute-engine',  label: 'Обчислювальне ядро', description: 'Вибір рушія' },
    { id: 'team',            label: 'Команда',             description: 'Спільний обліковий запис' },
];

const inputStyle: React.CSSProperties = {
    width: '100%', padding: '0.5rem 0.75rem', background: 'var(--bg-void)',
    border: '1px solid var(--border)', color: 'var(--text-primary)',
    fontFamily: 'var(--font-mono)', fontSize: '0.65rem', letterSpacing: '0.02em',
    outline: 'none', boxSizing: 'border-box',
};
const labelStyle: React.CSSProperties = {
    display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', fontWeight: 700,
    color: 'var(--text-dim)', letterSpacing: '0.08em', textTransform: 'uppercase', marginBottom: '0.3rem',
};
const btnPrimary: React.CSSProperties = {
    display: 'inline-flex', alignItems: 'center', gap: '0.35rem',
    padding: '0.5rem 1rem', background: 'var(--mint)', border: '1px solid var(--mint)',
    color: '#fff', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700,
    letterSpacing: '0.06em', cursor: 'pointer',
};
const btnSecondary: React.CSSProperties = {
    ...btnPrimary, background: 'transparent', borderColor: 'var(--border)', color: 'var(--text-secondary)',
};

export default function UserSettingsPage() {
    const searchParams = useSearchParams();
    const activeTab = searchParams.get('tab') || 'profile';

    return (
        <SettingsLayout title="Налаштування облікового запису" description="Керуйте профілем, налаштуваннями та безпекою">
            <div style={{ background: 'var(--bg-panel)', border: '1px solid var(--border)' }}>
                <TabNavigation tabs={tabs} basePath="/settings" />
                <div style={{ padding: '1rem' }}>
                    {activeTab === 'profile'        && <ProfileTab />}
                    {activeTab === 'preferences'    && <PreferencesTab />}
                    {activeTab === 'api'            && <ApiTab />}
                    {activeTab === 'security'       && <SecurityTab />}
                    {activeTab === 'compute-engine' && <ComputeEngineTab />}
                    {activeTab === 'team'           && <TeamTab />}
                </div>
            </div>
        </SettingsLayout>
    );
}

// ── Profile ──────────────────────────────────────────────────────────────────

function ProfileTab() {
    const [profile, setProfile] = useState<Profile>({ email: '', full_name: '', phone: '', company: '' });
    const [loading, setLoading]   = useState(true);
    const [saving, setSaving]     = useState(false);
    const [msg, setMsg]           = useState('');

    useEffect(() => {
        apiClient.get('/auth/me').then(({ data }) => {
            setProfile({ email: data.email || '', full_name: data.full_name || '', phone: data.phone || '', company: data.company || '' });
        }).catch(() => {}).finally(() => setLoading(false));
    }, []);

    async function handleSave(e: React.FormEvent) {
        e.preventDefault(); setSaving(true); setMsg('');
        try {
            await apiClient.put('/auth/me', { full_name: profile.full_name, phone: profile.phone, company: profile.company });
            setMsg('✓ ПРОФІЛЬ ЗБЕРЕЖЕНО');
        } catch (err) {
            setMsg(`✗ ${extractApiError(err, 'НЕ ВДАЛОСЯ ЗБЕРЕГТИ')}`);
        } finally { setSaving(false); setTimeout(() => setMsg(''), 4000); }
    }

    if (loading) return <div style={{ textAlign: 'center', padding: '2rem' }}><Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} /></div>;

    const initials = (profile.full_name || profile.email || 'U').charAt(0).toUpperCase();
    return (
        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', paddingBottom: '0.875rem', borderBottom: '1px solid var(--border)' }}>
                <div style={{ width: '48px', height: '48px', background: 'var(--cyan)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--bg-void)', flexShrink: 0 }}>{initials}</div>
                <div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>{profile.email || '—'}</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.15rem', letterSpacing: '0.05em' }}>EMAIL ДЛЯ ВХОДУ — НЕ МОЖНА ЗМІНИТИ</div>
                </div>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }} className="lg-two-col">
                <div>
                    <label style={labelStyle}>ПОВНЕ ІМ'Я</label>
                    <input style={inputStyle} type="text" value={profile.full_name} onChange={e => setProfile(p => ({ ...p, full_name: e.target.value }))} placeholder="Ваше повне ім'я" />
                </div>
                <div>
                    <label style={labelStyle}>НОМЕР ТЕЛЕФОНУ</label>
                    <input style={inputStyle} type="tel" value={profile.phone} onChange={e => setProfile(p => ({ ...p, phone: e.target.value }))} placeholder="+380XXXXXXXXX" />
                </div>
                <div style={{ gridColumn: 'span 2' }}>
                    <label style={labelStyle}>КОМПАНІЯ / ОРГАНІЗАЦІЯ</label>
                    <input style={inputStyle} type="text" value={profile.company} onChange={e => setProfile(p => ({ ...p, company: e.target.value }))} placeholder="Ваша компанія чи організація" />
                </div>
            </div>
            {msg && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: msg.startsWith('✓') ? 'var(--mint)' : 'var(--red)', letterSpacing: '0.06em' }}>{msg}</div>}
            <div style={{ display: 'flex', justifyContent: 'flex-end', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                <button type="submit" disabled={saving} style={{ ...btnPrimary, opacity: saving ? 0.5 : 1 }}>
                    {saving && <Loader2 size={10} style={{ animation: 'spin 1s linear infinite' }} />}
                    ЗБЕРЕГТИ ЗМІНИ
                </button>
            </div>
        </form>
    );
}

// ── Preferences ───────────────────────────────────────────────────────────────

const PREFS_DEFAULTS = { theme: 'system', language: 'en', emailNotifications: true, jobCompletionAlerts: true, securityAlerts: true, billingNotifications: true };

function applyTheme(theme: string) {
    const root = document.documentElement;
    if (theme === 'dark') root.classList.add('dark');
    else if (theme === 'light') root.classList.remove('dark');
    else root.classList.toggle('dark', window.matchMedia('(prefers-color-scheme: dark)').matches);
}

function ToggleRow({ label, desc, checked, onChange }: { label: string; desc: string; checked: boolean; onChange: (v: boolean) => void }) {
    return (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0.5rem 0.75rem', background: 'var(--bg-void)', border: '1px solid var(--border)' }}>
            <div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>{label}</div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>{desc}</div>
            </div>
            <button
                onClick={() => onChange(!checked)} type="button"
                style={{ width: '36px', height: '18px', background: checked ? 'var(--cyan)' : 'var(--border)', border: 'none', position: 'relative', cursor: 'pointer', flexShrink: 0, transition: 'background 0.15s' }}
            >
                <span style={{ position: 'absolute', top: '2px', left: checked ? '20px' : '2px', width: '14px', height: '14px', background: checked ? 'var(--bg-void)' : 'var(--text-dim)', transition: 'left 0.15s' }} />
            </button>
        </div>
    );
}

function PreferencesTab() {
    // 2026-08-11: this used to be localStorage-only (never called the server)
    // — a real, working GET/PUT /preferences backend (api/routes/preferences.py,
    // user_preferences table) has existed since 2026-08-09 but was never wired
    // up here. Symptom this caused: preferences "saved" successfully in one
    // browser, silently absent when the same account is opened in another
    // browser/device, because nothing ever left localStorage. localStorage is
    // now kept only as a fast-paint cache while the real GET /preferences
    // response loads, not as the source of truth.
    const [prefs, setPrefs] = useState<typeof PREFS_DEFAULTS>(() => {
        if (typeof window !== 'undefined') {
            try { const s = localStorage.getItem('user_preferences'); if (s) return { ...PREFS_DEFAULTS, ...JSON.parse(s) }; } catch {}
        }
        return PREFS_DEFAULTS;
    });
    const [saving, setSaving] = useState(false);
    const [msg, setMsg] = useState('');
    useEffect(() => { applyTheme(prefs.theme); }, [prefs.theme]);

    useEffect(() => {
        apiClient.get('/preferences').then(({ data }) => {
            const server = {
                theme: data.theme,
                language: data.language,
                emailNotifications: data.email_notifications,
                jobCompletionAlerts: data.job_completion_alerts,
                securityAlerts: data.security_alerts,
                billingNotifications: data.billing_notifications,
            };
            setPrefs(server);
            localStorage.setItem('user_preferences', JSON.stringify(server));
        }).catch(() => {
            // Offline or not yet reachable — keep whatever was in localStorage
            // (or defaults) rather than blanking the form.
        });
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, []);

    async function handleSave() {
        setSaving(true);
        try {
            await apiClient.put('/preferences', {
                theme: prefs.theme,
                language: prefs.language,
                email_notifications: prefs.emailNotifications,
                job_completion_alerts: prefs.jobCompletionAlerts,
                security_alerts: prefs.securityAlerts,
                billing_notifications: prefs.billingNotifications,
            });
            localStorage.setItem('user_preferences', JSON.stringify(prefs));
            applyTheme(prefs.theme);
            setMsg('✓ НАЛАШТУВАННЯ ЗБЕРЕЖЕНО');
        } catch (err) {
            setMsg(`✗ ${extractApiError(err, 'НЕ ВДАЛОСЯ ЗБЕРЕГТИ — ЗМІНИ ЛИШЕНІ ЛИШЕ ЛОКАЛЬНО')}`);
        } finally {
            setSaving(false);
            setTimeout(() => setMsg(''), 3000);
        }
    }

    const selectStyle: React.CSSProperties = { ...inputStyle, appearance: 'none' as const };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Moon size={11} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">ВИГЛЯД</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }} className="lg-two-col">
                    <div>
                        <label style={labelStyle}>ТЕМА</label>
                        <select style={selectStyle} value={prefs.theme} onChange={e => setPrefs(p => ({ ...p, theme: e.target.value }))}>
                            <option value="system">Системна</option>
                            <option value="light">Світла</option>
                            <option value="dark">Темна</option>
                        </select>
                    </div>
                    <div>
                        <label style={labelStyle}>МОВА</label>
                        <select style={selectStyle} value={prefs.language} onChange={e => setPrefs(p => ({ ...p, language: e.target.value }))}>
                            <option value="en">English</option>
                            <option value="uk">Українська</option>
                        </select>
                    </div>
                </div>
            </div>
            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Bell size={11} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">СПОВІЩЕННЯ</span>
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {[
                        { key: 'emailNotifications',   label: 'Email-сповіщення',      desc: 'Отримувати важливі оновлення на email' },
                        { key: 'jobCompletionAlerts',   label: 'Сповіщення про завершення', desc: 'Сповіщати, коли обчислення завершено' },
                        { key: 'securityAlerts',        label: 'Сповіщення безпеки',    desc: 'Негайні сповіщення про події безпеки' },
                        { key: 'billingNotifications',  label: 'Сповіщення про оплату', desc: 'Рахунки й нагадування про оплату' },
                    ].map(({ key, label, desc }) => (
                        <ToggleRow key={key} label={label} desc={desc}
                            checked={prefs[key as keyof typeof prefs] as boolean}
                            onChange={v => setPrefs(p => ({ ...p, [key]: v }))} />
                    ))}
                </div>
            </div>
            {msg && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', letterSpacing: '0.06em' }}>{msg}</div>}
            <div style={{ display: 'flex', justifyContent: 'flex-end', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                <button onClick={handleSave} disabled={saving} style={{ ...btnPrimary, opacity: saving ? 0.5 : 1 }}>ЗБЕРЕГТИ НАЛАШТУВАННЯ</button>
            </div>
        </div>
    );
}

// ── API & Keys ────────────────────────────────────────────────────────────────

function ApiTab() {
    const [licenseKey, setLicenseKey] = useState(() => typeof window !== 'undefined' ? localStorage.getItem('license_key') || '' : '');
    const [msg, setMsg] = useState('');

    function handleSaveLicense() {
        localStorage.setItem('license_key', licenseKey.trim());
        setMsg('✓ ЛІЦЕНЗІЙНИЙ КЛЮЧ ЗБЕРЕЖЕНО — ПЕРЕЗАВАНТАЖЕННЯ…');
        setTimeout(() => window.location.reload(), 1000);
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Key size={11} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">ЛІЦЕНЗІЙНИЙ КЛЮЧ</span>
                </div>
                <div style={{ background: 'rgba(0,240,255,0.04)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem', marginBottom: '0.6rem' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                        ВАШ ЛІЦЕНЗІЙНИЙ КЛЮЧ НАДСИЛАЄТЬСЯ ЯК ЗАГОЛОВОК <code style={{ color: 'var(--cyan)' }}>X-License-Key</code> В КОЖНОМУ API-ЗАПИТІ.
                    </div>
                </div>
                <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <input
                        type="text" value={licenseKey} onChange={e => setLicenseKey(e.target.value)}
                        placeholder="ABS-PRO-2026-XXXXXXXX"
                        style={{ ...inputStyle, flex: 1 }}
                    />
                    <button onClick={handleSaveLicense} style={btnPrimary}>ЗБЕРЕГТИ</button>
                </div>
                {msg && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', letterSpacing: '0.06em', marginTop: '0.4rem' }}>{msg}</div>}
            </div>

            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Zap size={11} style={{ color: 'var(--mint)' }} />
                    <span className="section-label">ВИКОРИСТАННЯ API</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                    {[
                        { label: 'БАЗОВИЙ URL', value: '/api/v1' },
                        { label: 'ЛІМІТ ЗАПИТІВ', value: '100 запитів/хв' },
                        { label: 'МЕТОД АВТЕНТИФІКАЦІЇ', value: 'Bearer + License' },
                    ].map(({ label, value }) => (
                        <div key={label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.5rem 0.75rem' }}>
                            <div className="section-label" style={{ marginBottom: '0.2rem' }}>{label}</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
                        </div>
                    ))}
                </div>
            </div>

            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Database size={11} style={{ color: 'var(--amber)' }} />
                    <span className="section-label">ДОКУМЕНТАЦІЯ API</span>
                </div>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', marginBottom: '0.5rem' }}>
                        ПОВНИЙ ДОВІДНИК API З ІНТЕРАКТИВНИМИ ПРИКЛАДАМИ
                    </div>
                    <a href="/docs" style={{ ...btnPrimary, display: 'inline-flex', textDecoration: 'none' }}>ВІДКРИТИ ДОКУМЕНТАЦІЮ →</a>
                </div>
            </div>
        </div>
    );
}

// ── Security ──────────────────────────────────────────────────────────────────

function SecurityTab() {
    const [currentPwd, setCurrentPwd] = useState('');
    const [newPwd, setNewPwd]         = useState('');
    const [confirmPwd, setConfirmPwd] = useState('');
    const [saving, setSaving]         = useState(false);
    const [msg, setMsg]               = useState('');
    const [error, setError]           = useState('');

    async function handlePasswordChange(e: React.FormEvent) {
        e.preventDefault(); setError(''); setMsg('');
        if (newPwd !== confirmPwd) { setError('✗ НОВІ ПАРОЛІ НЕ ЗБІГАЮТЬСЯ'); return; }
        setSaving(true);
        try {
            await apiClient.post('/auth/change-password', { current_password: currentPwd, new_password: newPwd });
            setMsg('✓ ПАРОЛЬ ОНОВЛЕНО');
            setCurrentPwd(''); setNewPwd(''); setConfirmPwd('');
        } catch (err) {
            setError(`✗ ${extractApiError(err, 'НЕ ВДАЛОСЯ ЗМІНИТИ ПАРОЛЬ')}`);
        } finally { setSaving(false); setTimeout(() => setMsg(''), 4000); }
    }

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Shield size={11} style={{ color: 'var(--cyan)' }} />
                    <span className="section-label">ЗМІНА ПАРОЛЯ</span>
                </div>
                <form onSubmit={handlePasswordChange} style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {[
                        { label: 'ПОТОЧНИЙ ПАРОЛЬ', val: currentPwd, set: setCurrentPwd },
                        { label: 'НОВИЙ ПАРОЛЬ',     val: newPwd,     set: setNewPwd },
                        { label: 'ПІДТВЕРДЖЕННЯ НОВОГО', val: confirmPwd, set: setConfirmPwd },
                    ].map(({ label, val, set }) => (
                        <div key={label}>
                            <label style={labelStyle}>{label}</label>
                            <input type="password" value={val} onChange={e => set(e.target.value)} required minLength={label === 'НОВИЙ ПАРОЛЬ' ? 12 : undefined} style={inputStyle} />
                            {label === 'НОВИЙ ПАРОЛЬ' && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.2rem' }}>МІН. 12 СИМВОЛІВ — ВЕЛИКА ЛІТЕРА, ЦИФРА, СПЕЦСИМВОЛ</div>}
                        </div>
                    ))}
                    {error && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)', letterSpacing: '0.06em' }}>{error}</div>}
                    {msg   && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', letterSpacing: '0.06em' }}>{msg}</div>}
                    <button type="submit" disabled={saving} style={{ ...btnPrimary, alignSelf: 'flex-start', opacity: saving ? 0.5 : 1 }}>
                        {saving && <Loader2 size={10} style={{ animation: 'spin 1s linear infinite' }} />}
                        ОНОВИТИ ПАРОЛЬ
                    </button>
                </form>
            </div>

            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.6rem' }}>
                    <Shield size={11} style={{ color: 'var(--mint)' }} />
                    <span className="section-label">ДВОФАКТОРНА АВТЕНТИФІКАЦІЯ</span>
                </div>
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.6rem 0.875rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>СТАТУС 2FA</div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>ЗАХИСТІТЬ ОБЛІКОВИЙ ЗАПИС ДОДАТКОВИМ РІВНЕМ БЕЗПЕКИ</div>
                    </div>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--cyan)', border: '1px solid var(--cyan)', padding: '0.1rem 0.4rem', letterSpacing: '0.06em' }}>ДОСТУПНО</span>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.3rem' }}>2FA КЕРУЄТЬСЯ ЧЕРЕЗ ПРОЦЕС ВХОДУ. УВІМКНІТЬ ЙОГО ПІД ЧАС АВТЕНТИФІКАЦІЇ.</div>
            </div>

            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div className="section-label" style={{ marginBottom: '0.5rem' }}>ПОТОЧНА СЕСІЯ</div>
                <div style={{ background: 'rgba(0,255,133,0.04)', border: '1px solid var(--mint)', padding: '0.6rem 0.875rem', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: 'var(--text-primary)' }}>ЦЕЙ БРАУЗЕР</div>
                        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>АКТИВНА ЗАРАЗ</div>
                    </div>
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--mint)', letterSpacing: '0.06em' }}>● АКТИВНА</span>
                </div>
            </div>
        </div>
    );
}

// ── Compute Engine ────────────────────────────────────────────────────────────

interface EngineSettings { mode: string; preset: string | null; effective_mode: string; source: string; }
interface EnginePresetInfo { name: string; resolves_to: string; label: string; description: string; available: boolean; }
interface AvailableEnginesResponse {
    tier: string; available_modes: string[]; presets: EnginePresetInfo[];
    engines: Record<string, { label: string; description: string; throughput: string; available: boolean }>;
}

const ENGINE_MODE_LABELS: Record<string, string> = {
    auto: 'Auto (Poincaré Disk)', rust_native: 'Rust Native', wasm: 'WASM Log-Scalar', wasm_unlimited: 'WASM Unlimited (BigDecimal)',
};
// K-317/K-318 (19.09.2026, партнер): скориговано реальний технічний зміст --
// Rust Native і WASM Log-Scalar відрізняються не лише швидкістю, а й тим,
// коли варто обирати кожен. Auto (Poincaré Disk) сам маршрутизує: N≤1023
// → Rust Native (макс. швидкість), N>1023 → без регресій перемикається на
// WASM Log-Scalar. WASM, обраний вручну, диск Пуанкаре НЕ використовує —
// завжди рахує через log-scalar формулу log₂(P_fail) (core/grover_approx.py,
// core/log_scalar_regime.py), верифіковану на 0% похибки проти точного
// 100-значного Decimal-еталону (docs/ARCHITECTURE.md). WASM Unlimited
// (BigDecimal) — окремий режим для N > 5 млрд кубітів (wasm_unlimited_
// sovereign, api/routes/_engine_shared.py) — точність перевірена живо
// (benchmark_wasm_heavy.py, K-318): для N>1023 ймовірність математично
// РІВНО 1.0 (Mantissa Horizon), підтверджено незалежним 100-значним
// Decimal-еталоном для N аж до 1 трильйона. Python Fallback прибрано зі
// списку — партнер, дослівно: "Python — резервне ядро, його не потрібно
// вказувати ніде" (лишається автоматичним запасним варіантом у самому
// бекенді, просто більше не вибірковий тут). Цифри пропускної здатності
// — реальні виміряні сьогодні (benchmark_native_vs_wasm.py,
// benchmark_wasm_heavy.py), не оцінка "150-200M".
const ENGINE_MODE_DESCRIPTIONS: Record<string, string> = {
    auto:           'Маршрутизація за метрикою диска Пуанкаре R(N). N≤1023 → Rust Native; N>1023 → без регресій на WASM Log-Scalar. Оптимально для більшості задач.',
    rust_native:    '91-160M ops/sec для N=1-53 (реальне обчислення); 1.21-1.35B ops/sec для N=54-1023 (вироджений constant-fill шлях, не обчислення). Максимум 1023 кубіти.',
    wasm:           '121M ops/sec (пік 134M, виміряно). Обробляє N > 1023 (до 5 млрд). НЕ використовує диск Пуанкаре — завжди log-scalar формула, 0% похибки проти 100-значного еталону. Обирайте, коли потрібна гарантована точність без втрати значущих розрядів.',
    wasm_unlimited: '~98-125M ops/sec (виміряно, N=5-10 млрд). Для N понад 5 млрд кубітів — за межею навіть звичайного WASM Log-Scalar. Режим Mantissa Horizon: ймовірність математично РІВНО 1.0, підтверджено 100-значним Decimal-еталоном аж до N=1 трлн. Для справді масштабних наукових задач, не для щоденного скринінгу.',
};
const PRESET_ACCENT: Record<string, string> = { max_speed: 'var(--mint)', balanced: 'var(--cyan)', max_precision: 'var(--amber)' };

function ComputeEngineTab() {
    const [settings, setSettings]   = useState<EngineSettings | null>(null);
    const [available, setAvailable] = useState<AvailableEnginesResponse | null>(null);
    const [loading, setLoading]     = useState(true);
    const [saving, setSaving]       = useState(false);
    const [resetting, setResetting] = useState(false);
    const [selectedMode, setSelectedMode] = useState<string>('auto');
    const [msg, setMsg]             = useState('');
    const [msgType, setMsgType]     = useState<'success' | 'error'>('success');

    useEffect(() => {
        async function load() {
            try {
                const lk = localStorage.getItem('license_key') || '';
                const h  = lk ? { 'X-License-Key': lk } : {};
                const [sRes, aRes] = await Promise.all([
                    apiClient.get('/engine-settings', { headers: h }),
                    apiClient.get('/engine-settings/available', { headers: h }),
                ]);
                setSettings(sRes.data); setAvailable(aRes.data);
                setSelectedMode(sRes.data.effective_mode || 'auto');
            } catch { showMsg('НЕ ВДАЛОСЯ ЗАВАНТАЖИТИ НАЛАШТУВАННЯ РУШІЯ', 'error'); }
            finally { setLoading(false); }
        }
        load();
    }, []);

    function showMsg(text: string, type: 'success' | 'error' = 'success') {
        setMsg(text); setMsgType(type); setTimeout(() => setMsg(''), 4000);
    }

    async function handleApplyPreset(presetName: string) {
        setSaving(true);
        try {
            const lk = localStorage.getItem('license_key') || '';
            const res = await apiClient.put('/engine-settings', { preset: presetName }, { headers: lk ? { 'X-License-Key': lk } : {} });
            setSettings(s => s ? { ...s, mode: res.data.mode, preset: res.data.preset, effective_mode: res.data.effective_mode, source: 'redis' } : s);
            setSelectedMode(res.data.effective_mode);
            showMsg(`ПРЕСЕТ "${presetName.toUpperCase()}" ЗАСТОСОВАНО → ${(ENGINE_MODE_LABELS[res.data.effective_mode] || res.data.effective_mode).toUpperCase()}`);
        } catch (err: unknown) {
            showMsg(extractApiError(err, 'НЕ ВДАЛОСЯ ЗАСТОСУВАТИ ПРЕСЕТ'), 'error');
        } finally { setSaving(false); }
    }

    async function handleSaveMode() {
        setSaving(true);
        try {
            const lk = localStorage.getItem('license_key') || '';
            await apiClient.put('/engine-settings', { mode: selectedMode }, { headers: lk ? { 'X-License-Key': lk } : {} });
            setSettings(s => s ? { ...s, mode: selectedMode, preset: null, effective_mode: selectedMode, source: 'redis' } : s);
            showMsg(`РЕЖИМ РУШІЯ: ${(ENGINE_MODE_LABELS[selectedMode] || selectedMode).toUpperCase()}`);
        } catch (err: unknown) {
            showMsg(extractApiError(err, 'НЕ ВДАЛОСЯ ЗБЕРЕГТИ РЕЖИМ РУШІЯ'), 'error');
        } finally { setSaving(false); }
    }

    async function handleReset() {
        setResetting(true);
        try {
            const lk = localStorage.getItem('license_key') || '';
            await apiClient.post('/engine-settings/reset', {}, { headers: lk ? { 'X-License-Key': lk } : {} });
            setSelectedMode('auto');
            setSettings(s => s ? { ...s, mode: 'auto', preset: null, effective_mode: 'auto', source: 'default' } : s);
            showMsg('СКИНУТО НА AUTO — МАРШРУТИЗАЦІЮ ЧЕРЕЗ ДИСК ПУАНКАРЕ ВІДНОВЛЕНО');
        } catch { showMsg('НЕ ВДАЛОСЯ СКИНУТИ', 'error'); }
        finally { setResetting(false); }
    }

    if (loading) return (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '2rem', gap: '0.5rem' }}>
            <Loader2 size={14} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} />
            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', letterSpacing: '0.1em' }}>ЗАВАНТАЖЕННЯ НАЛАШТУВАНЬ РУШІЯ…</span>
        </div>
    );

    const effectiveMode = settings?.effective_mode || 'auto';
    const modeAccent: Record<string, string> = { rust_native: 'var(--mint)', wasm: 'var(--cyan)', wasm_unlimited: 'var(--amber)', auto: 'var(--cyan)' };

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.875rem' }}>
            {/* Status bar */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', background: 'var(--bg-void)', border: `1px solid ${modeAccent[effectiveMode] || 'var(--border)'}`, padding: '0.6rem 0.875rem' }}>
                <Cpu size={14} style={{ color: modeAccent[effectiveMode] || 'var(--cyan)', flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                    <div className="section-label" style={{ marginBottom: '0.15rem' }}>АКТИВНИЙ РУШІЙ</div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', fontWeight: 700, color: modeAccent[effectiveMode] || 'var(--cyan)' }}>
                        {(ENGINE_MODE_LABELS[effectiveMode] || effectiveMode).toUpperCase()}
                    </div>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                        {settings?.preset ? `ПРЕСЕТ: ${settings.preset.toUpperCase()}` : 'ВРУЧНУ'} · ДЖЕРЕЛО: {settings?.source?.toUpperCase()}
                    </div>
                </div>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: modeAccent[effectiveMode] || 'var(--cyan)', border: `1px solid ${modeAccent[effectiveMode] || 'var(--border)'}`, padding: '0.1rem 0.4rem', letterSpacing: '0.06em', flexShrink: 0 }}>
                    {available?.tier?.toUpperCase() || 'STARTER'}
                </span>
            </div>

            {/* Speed presets */}
            <div>
                <div className="section-label" style={{ marginBottom: '0.5rem' }}>ПРЕСЕТИ ШВИДКОСТІ</div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                    {(available?.presets || []).map(preset => {
                        const isActive = settings?.preset === preset.name;
                        const accent = PRESET_ACCENT[preset.name] || 'var(--text-dim)';
                        return (
                            <button
                                key={preset.name}
                                onClick={() => preset.available && !saving && handleApplyPreset(preset.name)}
                                disabled={saving || !preset.available}
                                style={{
                                    background: isActive ? `rgba(0,240,255,0.05)` : 'var(--bg-void)',
                                    border: `1px solid ${isActive ? accent : 'var(--border)'}`,
                                    padding: '0.6rem 0.75rem', textAlign: 'left', cursor: preset.available ? 'pointer' : 'not-allowed',
                                    opacity: preset.available ? 1 : 0.5, transition: 'border-color 0.15s',
                                }}
                            >
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: accent, letterSpacing: '0.04em' }}>{preset.label.toUpperCase()}</span>
                                    {isActive && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: accent, border: `1px solid ${accent}`, padding: '0.05rem 0.3rem' }}>АКТИВНО</span>}
                                </div>
                                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{preset.description}</div>
                                {!preset.available && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--amber)', marginTop: '0.2rem' }}>ПОТРІБЕН ТАРИФ PROFESSIONAL+</div>}
                            </button>
                        );
                    })}
                </div>
            </div>

            {/* Manual mode */}
            <div style={{ paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
                <div className="section-label" style={{ marginBottom: '0.5rem' }}>РУЧНЕ ПЕРЕВИЗНАЧЕННЯ</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                    {(available?.available_modes || ['auto']).map(mode => {
                        const isSelected = selectedMode === mode;
                        const accent2 = modeAccent[mode] || 'var(--text-dim)';
                        const engineInfo = available?.engines[mode];
                        return (
                            <label
                                key={mode}
                                style={{ display: 'flex', alignItems: 'flex-start', gap: '0.5rem', background: isSelected ? 'rgba(0,240,255,0.03)' : 'var(--bg-void)', border: `1px solid ${isSelected ? accent2 : 'var(--border)'}`, padding: '0.5rem 0.75rem', cursor: 'pointer' }}
                            >
                                <input type="radio" name="engine_mode" value={mode} checked={isSelected} onChange={() => setSelectedMode(mode)}
                                    style={{ marginTop: '0.1rem', accentColor: accent2 as string, flexShrink: 0 }} />
                                <div style={{ flex: 1, minWidth: 0 }}>
                                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.62rem', fontWeight: 700, color: isSelected ? accent2 : 'var(--text-primary)' }}>
                                            {(ENGINE_MODE_LABELS[mode] || mode).toUpperCase()}
                                        </span>
                                        {engineInfo && <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{engineInfo.throughput}</span>}
                                    </div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)', marginTop: '0.1rem' }}>
                                        {ENGINE_MODE_DESCRIPTIONS[mode] || engineInfo?.description || ''}
                                    </div>
                                </div>
                            </label>
                        );
                    })}
                </div>
                <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.6rem', flexWrap: 'wrap' }}>
                    <button onClick={handleSaveMode} disabled={saving || selectedMode === effectiveMode} style={{ ...btnPrimary, opacity: (saving || selectedMode === effectiveMode) ? 0.5 : 1 }}>
                        {saving && <Loader2 size={10} style={{ animation: 'spin 1s linear infinite' }} />}
                        ЗАСТОСУВАТИ РЕЖИМ
                    </button>
                    <button onClick={handleReset} disabled={resetting || effectiveMode === 'auto'} style={{ ...btnSecondary, opacity: (resetting || effectiveMode === 'auto') ? 0.5 : 1 }}>
                        {resetting ? 'СКИДАННЯ…' : 'СКИНУТИ НА AUTO'}
                    </button>
                </div>
            </div>

            {/* Warning */}
            <div style={{ background: 'rgba(245,158,11,0.06)', border: '1px solid var(--amber)', padding: '0.5rem 0.75rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--amber)', lineHeight: 1.5 }}>
                ПРИМІТКА: ПЕРЕВИЗНАЧЕННЯ РУШІЯ ЗАСТОСОВУЄТЬСЯ ДО ВСІХ ОБЧИСЛЮВАЛЬНИХ ЕНДПОІНТІВ. RUST NATIVE ОБМЕЖЕНИЙ 1023 КУБІТАМИ. ЗМІНИ ДІЮТЬ НЕГАЙНО (REDIS TTL: 1 ГОДИНА).
            </div>

            {msg && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: msgType === 'error' ? 'var(--red)' : 'var(--mint)', letterSpacing: '0.06em' }}>{msg}</div>}
        </div>
    );
}

// ── Team ─────────────────────────────────────────────────────────────────────
// K-227 (02.09.2026): backend (api/routes/organizations.py + org_manager.py)
// existed with 28 passing tests and zero UI in either frontend until now.
// Shared credits + shared compound library for teams (e.g. university labs)
// -- an org is just another account under the org:{id} convention, reusing
// the existing credit/library systems as-is.

function TeamTab() {
    const [orgs, setOrgs] = useState<OrgSummary[]>([]);
    const [loading, setLoading] = useState(true);
    const [selectedId, setSelectedId] = useState<string | null>(null);
    const [detail, setDetail] = useState<OrgDetail | null>(null);
    const [credits, setCredits] = useState<number | null>(null);
    const [newOrgName, setNewOrgName] = useState('');
    const [newMemberEmail, setNewMemberEmail] = useState('');
    const [busy, setBusy] = useState(false);
    const [msg, setMsg] = useState('');
    const [msgType, setMsgType] = useState<'ok' | 'error'>('ok');

    function flash(text: string, type: 'ok' | 'error' = 'ok') {
        setMsg(text); setMsgType(type); setTimeout(() => setMsg(''), 4000);
    }

    async function loadOrgs() {
        setLoading(true);
        try {
            const list = await OrgService.listMine();
            setOrgs(list);
            if (!selectedId && list.length > 0) setSelectedId(list[0].id);
        } catch (err) {
            flash(extractApiError(err, 'НЕ ВДАЛОСЯ ЗАВАНТАЖИТИ ОРГАНІЗАЦІЇ'), 'error');
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => { loadOrgs(); }, []);

    useEffect(() => {
        if (!selectedId) { setDetail(null); setCredits(null); return; }
        OrgService.getDetail(selectedId).then(setDetail).catch(() => setDetail(null));
        OrgService.getCredits(selectedId).then(setCredits).catch(() => setCredits(null));
    }, [selectedId]);

    async function handleCreate(e: React.FormEvent) {
        e.preventDefault();
        if (!newOrgName.trim()) return;
        setBusy(true);
        try {
            const org = await OrgService.create(newOrgName.trim());
            setNewOrgName('');
            await loadOrgs();
            setSelectedId(org.id);
            flash('✓ ОРГАНІЗАЦІЮ СТВОРЕНО');
        } catch (err) {
            flash(extractApiError(err, 'НЕ ВДАЛОСЯ СТВОРИТИ'), 'error');
        } finally { setBusy(false); }
    }

    async function handleAddMember(e: React.FormEvent) {
        e.preventDefault();
        if (!selectedId || !newMemberEmail.trim()) return;
        setBusy(true);
        try {
            await OrgService.addMember(selectedId, newMemberEmail.trim());
            setNewMemberEmail('');
            const d = await OrgService.getDetail(selectedId);
            setDetail(d);
            flash('✓ УЧАСНИКА ДОДАНО');
        } catch (err) {
            flash(extractApiError(err, 'НЕ ВДАЛОСЯ ДОДАТИ УЧАСНИКА'), 'error');
        } finally { setBusy(false); }
    }

    async function handleRemoveMember(email: string) {
        if (!selectedId) return;
        setBusy(true);
        try {
            await OrgService.removeMember(selectedId, email);
            const d = await OrgService.getDetail(selectedId);
            setDetail(d);
            flash('✓ УЧАСНИКА ВИДАЛЕНО');
        } catch (err) {
            flash(extractApiError(err, 'НЕ ВДАЛОСЯ ВИДАЛИТИ'), 'error');
        } finally { setBusy(false); }
    }

    if (loading) return <div style={{ textAlign: 'center', padding: '2rem' }}><Loader2 size={16} style={{ color: 'var(--cyan)', animation: 'spin 1s linear infinite' }} /></div>;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', lineHeight: 1.6 }}>
                Командний обліковий запис для лабораторії — спільний баланс кредитів і спільна бібліотека сполук
                (<code>БІБЛІОТЕКА</code>) для всіх учасників. Власник керує складом; ролі: <b>owner</b> / <b>member</b>.
            </div>

            {orgs.length === 0 ? (
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-dim)', padding: '1rem 0' }}>
                    У вас ще немає жодної організації.
                </div>
            ) : (
                <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
                    {orgs.map(o => (
                        <button
                            key={o.id}
                            onClick={() => setSelectedId(o.id)}
                            style={{
                                padding: '0.4rem 0.7rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700,
                                background: selectedId === o.id ? 'var(--bg-void)' : 'transparent',
                                border: `1px solid ${selectedId === o.id ? 'var(--cyan)' : 'var(--border)'}`,
                                color: selectedId === o.id ? 'var(--cyan)' : 'var(--text-secondary)', cursor: 'pointer',
                            }}
                        >
                            {o.name} <span style={{ color: 'var(--text-dim)' }}>· {o.role}</span>
                        </button>
                    ))}
                </div>
            )}

            {detail && (
                <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem', display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
                        <Users size={14} style={{ color: 'var(--cyan)' }} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, color: 'var(--text-primary)' }}>{detail.name}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)' }}>ВАША РОЛЬ: {detail.your_role.toUpperCase()}</span>
                        {credits !== null && (
                            <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', fontWeight: 700 }}>
                                СПІЛЬНИЙ БАЛАНС: {credits} КРЕДИТІВ
                            </span>
                        )}
                    </div>

                    <div>
                        <div style={labelStyle}>УЧАСНИКИ ({detail.members.length})</div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                            {detail.members.map(m => (
                                <div key={m.user_id} style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0.35rem 0.5rem', background: 'var(--bg-panel)', border: '1px solid var(--border)' }}>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--text-primary)', flex: 1 }}>{m.user_id}</span>
                                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', color: 'var(--text-dim)' }}>{m.role.toUpperCase()}</span>
                                    {detail.your_role === 'owner' && m.role !== 'owner' && (
                                        <button
                                            onClick={() => handleRemoveMember(m.user_id)}
                                            disabled={busy}
                                            style={{ background: 'transparent', border: 'none', color: 'var(--red)', cursor: 'pointer', padding: '0.1rem' }}
                                            aria-label="Видалити учасника"
                                        >
                                            <Trash2 size={11} />
                                        </button>
                                    )}
                                </div>
                            ))}
                        </div>
                    </div>

                    {detail.your_role === 'owner' && (
                        <form onSubmit={handleAddMember} style={{ display: 'flex', gap: '0.4rem' }}>
                            <input
                                type="email" required placeholder="email учасника"
                                value={newMemberEmail} onChange={e => setNewMemberEmail(e.target.value)}
                                style={{ ...inputStyle, flex: 1 }}
                            />
                            <button type="submit" disabled={busy} style={{ ...btnSecondary, opacity: busy ? 0.5 : 1 }}>
                                <Plus size={12} /> ДОДАТИ
                            </button>
                        </form>
                    )}
                </div>
            )}

            <form onSubmit={handleCreate} style={{ display: 'flex', gap: '0.4rem', paddingTop: '0.5rem', borderTop: '1px solid var(--border)' }}>
                <input
                    type="text" placeholder="Назва нової організації (напр. Лабораторія X)"
                    value={newOrgName} onChange={e => setNewOrgName(e.target.value)}
                    style={{ ...inputStyle, flex: 1 }}
                />
                <button type="submit" disabled={busy || !newOrgName.trim()} style={{ ...btnPrimary, opacity: (busy || !newOrgName.trim()) ? 0.5 : 1 }}>
                    <Plus size={12} /> СТВОРИТИ ОРГАНІЗАЦІЮ
                </button>
            </form>

            {msg && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: msgType === 'error' ? 'var(--red)' : 'var(--mint)', letterSpacing: '0.06em' }}>{msg}</div>}
        </div>
    );
}
