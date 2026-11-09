'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  Check, Copy, Eye, EyeOff, Handshake, KeyRound, Loader2, Plus, Trash2, X,
} from 'lucide-react';
import apiClient, { extractApiError } from '@/lib/api-client';
import { HelpLink } from '@/components/HelpLink';

// ─── Types (matching api/routes/developer.py exactly) ───

interface DevKey {
  key_id: string;
  key_prefix: string;
  name: string;
  environment: string;
  tier: string;
  is_active: boolean;
  rate_limit_per_min: number;
  daily_call_limit: number;
  calls_today: number;
  calls_total: number;
  last_used_at: string | null;
  expires_at: string | null;
  created_at: string;
  webhook_url: string | null;
}

interface TierInfo {
  tier: string;
  rate_limit_rpm: number;
  daily_call_limit: number | string;
  price_usd_mo: number | string;
}

interface UsageSummary {
  summary: {
    total_calls_today: number;
    total_calls_total: number;
    active_keys_count: number;
    total_keys_count: number;
    peak_calls_today_key: string | null;
  };
  by_key: Array<{ key_id: string; key_prefix: string; usage_pct: number | null }>;
}

interface PartnerApp {
  id: string;
  partner_tier: string;
  company_name: string;
  website: string;
  use_case: string;
  status: string;
  benefits: string[];
  rev_share_pct: number;
  created_at: string;
  reviewed_at: string | null;
  review_reason: string;
}

const panelStyle: React.CSSProperties = {
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  padding: '1.25rem',
};

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-panel)',
  border: '1px solid var(--border)',
  color: 'var(--text-primary)',
  fontFamily: 'var(--font-mono)',
  fontSize: '0.75rem',
  padding: '0.45rem 0.6rem',
  outline: 'none',
  boxSizing: 'border-box',
};

const PARTNER_TIERS = ['integration', 'solution', 'premier', 'oem'];

export default function DeveloperPage() {
  const [keys, setKeys] = useState<DevKey[]>([]);
  const [loadingKeys, setLoadingKeys] = useState(true);
  const [tiers, setTiers] = useState<TierInfo[]>([]);
  const [usage, setUsage] = useState<UsageSummary | null>(null);

  const [newKeyName, setNewKeyName] = useState('');
  const [newKeyEnv, setNewKeyEnv] = useState('test');
  const [newKeyTier, setNewKeyTier] = useState('free');
  const [creating, setCreating] = useState(false);
  const [freshKey, setFreshKey] = useState<string | null>(null);
  const [showFreshKey, setShowFreshKey] = useState(false);
  const [copiedKey, setCopiedKey] = useState(false);
  const [keyError, setKeyError] = useState<string | null>(null);

  const [partnerApp, setPartnerApp] = useState<PartnerApp | null>(null);
  const [partnerChecked, setPartnerChecked] = useState(false);
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [form, setForm] = useState({ partner_tier: 'integration', company_name: '', website: '', use_case: '', estimated_monthly_calls: 0 });

  const loadKeys = useCallback(async () => {
    setLoadingKeys(true);
    try {
      const r = await apiClient.get('/developer/keys');
      setKeys(r.data ?? []);
    } catch {
      setKeys([]);
    } finally {
      setLoadingKeys(false);
    }
  }, []);

  const loadTiers = useCallback(async () => {
    try {
      const r = await apiClient.get('/developer/tiers');
      setTiers(r.data?.tiers ?? []);
    } catch { setTiers([]); }
  }, []);

  const loadUsage = useCallback(async () => {
    try {
      const r = await apiClient.get('/developer/usage');
      setUsage(r.data);
    } catch { setUsage(null); }
  }, []);

  const loadPartnerStatus = useCallback(async () => {
    try {
      const r = await apiClient.get('/developer/partners/status');
      setPartnerApp(r.data);
    } catch {
      setPartnerApp(null);
    } finally {
      setPartnerChecked(true);
    }
  }, []);

  useEffect(() => { loadKeys(); loadTiers(); loadUsage(); loadPartnerStatus(); }, [loadKeys, loadTiers, loadUsage, loadPartnerStatus]);

  async function handleCreateKey() {
    setCreating(true);
    setKeyError(null);
    try {
      const r = await apiClient.post('/developer/keys', {
        name: newKeyName || 'Default Key',
        environment: newKeyEnv,
        tier: newKeyTier,
      });
      setFreshKey(r.data.full_key);
      setShowFreshKey(true);
      setNewKeyName('');
      loadKeys();
      loadUsage();
    } catch (err: unknown) {
      setKeyError(extractApiError(err, 'не вдалось створити ключ'));
    } finally {
      setCreating(false);
    }
  }

  async function handleRevoke(keyId: string) {
    try {
      await apiClient.delete(`/developer/keys/${keyId}`);
      loadKeys();
      loadUsage();
    } catch { /* ignore */ }
  }

  async function copyKey(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 1500);
    } catch { /* clipboard unavailable */ }
  }

  async function handleApply() {
    setApplying(true);
    setApplyError(null);
    try {
      const r = await apiClient.post('/developer/partners/apply', form);
      setPartnerApp(r.data);
    } catch (err: unknown) {
      setApplyError(extractApiError(err, 'не вдалось надіслати заявку'));
    } finally {
      setApplying(false);
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.4rem' }}>
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
            РОЗРОБНИКАМ
          </h1>
          <span style={{ marginLeft: 'auto' }}>
            <HelpLink anchor="developer" />
          </span>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)', lineHeight: 1.6, margin: 0 }}>
          API-ключі для інтеграції AQOE у власні скрипти й пайплайни, плюс партнерська програма
          для лабораторій/OEM, що хочуть вбудувати AQOE у свій продукт.
        </p>
      </div>

      {/* Usage summary */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '0.75rem' }}>
        {[
          { label: 'ЗАПИТІВ СЬОГОДНІ', value: usage?.summary.total_calls_today ?? '…' },
          { label: 'ЗАПИТІВ ЗАГАЛОМ', value: usage?.summary.total_calls_total ?? '…' },
          { label: 'АКТИВНИХ КЛЮЧІВ', value: usage?.summary.active_keys_count ?? '…' },
          { label: 'ВСЬОГО КЛЮЧІВ', value: usage?.summary.total_keys_count ?? '…' },
        ].map(s => (
          <div key={s.label} style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.75rem 1rem' }}>
            <div className="section-label" style={{ marginBottom: '0.3rem' }}>{s.label}</div>
            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.15rem', fontWeight: 700, color: 'var(--text-primary)' }}>{s.value}</div>
          </div>
        ))}
      </div>

      {/* Create key */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <KeyRound size={14} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">СТВОРИТИ API-КЛЮЧ</span>
        </div>

        {freshKey && (
          <div style={{ marginBottom: '0.75rem', background: 'var(--bg-void)', border: '1px solid var(--mint)', padding: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.4rem' }}>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--mint)', fontWeight: 700, letterSpacing: '0.05em' }}>
                ✓ КЛЮЧ СТВОРЕНО — ПОКАЗУЄТЬСЯ ОДИН РАЗ, ЗБЕРЕЖІТЬ ЙОГО
              </span>
              <button onClick={() => setFreshKey(null)} style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer' }}>
                <X size={14} />
              </button>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '0.5rem 0.6rem' }}>
              <code style={{ flex: 1, fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-primary)', overflowX: 'auto', whiteSpace: 'nowrap' }}>
                {showFreshKey ? freshKey : '•'.repeat(40)}
              </code>
              <button onClick={() => setShowFreshKey(s => !s)} style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', flexShrink: 0 }}>
                {showFreshKey ? <EyeOff size={13} /> : <Eye size={13} />}
              </button>
              <button onClick={() => copyKey(freshKey)} style={{ background: 'transparent', border: 'none', color: copiedKey ? 'var(--mint)' : 'var(--text-dim)', cursor: 'pointer', flexShrink: 0 }}>
                {copiedKey ? <Check size={13} /> : <Copy size={13} />}
              </button>
            </div>
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr auto', gap: '0.5rem', alignItems: 'end' }}>
          <div>
            <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>НАЗВА</label>
            <input value={newKeyName} onChange={e => setNewKeyName(e.target.value)} placeholder="Ключ за замовчуванням" style={inputStyle} />
          </div>
          <div>
            <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>СЕРЕДОВИЩЕ</label>
            <select value={newKeyEnv} onChange={e => setNewKeyEnv(e.target.value)} style={inputStyle}>
              <option value="test">test</option>
              <option value="live">live</option>
            </select>
          </div>
          <div>
            <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>ТАРИФ</label>
            <select value={newKeyTier} onChange={e => setNewKeyTier(e.target.value)} style={inputStyle}>
              {(tiers.length ? tiers.map(t => t.tier) : ['free', 'developer', 'startup']).map(t => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
          <button
            onClick={handleCreateKey}
            disabled={creating}
            style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.45rem 0.75rem', background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: creating ? 'default' : 'pointer', opacity: creating ? 0.6 : 1, whiteSpace: 'nowrap' }}
          >
            {creating ? <Loader2 size={12} /> : <Plus size={12} />}
            СТВОРИТИ
          </button>
        </div>
        {keyError && <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{keyError}</div>}

        {tiers.length > 0 && (
          <div style={{ marginTop: '0.75rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {tiers.map(t => (
              <span key={t.tier} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', border: '1px solid var(--border-dim)', padding: '0.2rem 0.5rem' }}>
                {t.tier}: {t.rate_limit_rpm} rpm · {t.daily_call_limit}/день · ${t.price_usd_mo}/міс
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Key list */}
      <div style={panelStyle}>
        <div className="section-label" style={{ marginBottom: '0.6rem' }}>ВАШІ КЛЮЧІ</div>
        {loadingKeys ? (
          <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</div>
        ) : keys.length === 0 ? (
          <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>Ще немає жодного ключа</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--border)' }}>
                  {['НАЗВА', 'ПРЕФІКС', 'СЕРЕДОВИЩЕ', 'ТАРИФ', 'СЬОГОДНІ/ЛІМІТ', 'СТАТУС', ''].map(h => (
                    <th key={h} style={{ padding: '0.45rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', letterSpacing: '0.06em', textAlign: 'left', fontWeight: 600 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {keys.map((k, i) => (
                  <tr key={k.key_id} style={{ borderBottom: '1px solid var(--border-dim)', background: i % 2 === 0 ? 'transparent' : 'var(--bg-elevated)' }}>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-primary)', fontWeight: 600 }}>{k.name}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}><code>{k.key_prefix}…</code></td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{k.environment}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{k.tier}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: 'var(--text-dim)' }}>{k.calls_today}/{k.daily_call_limit}</td>
                    <td style={{ padding: '0.4rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.62rem', color: k.is_active ? 'var(--mint)' : 'var(--red)' }}>{k.is_active ? 'активний' : 'відкликано'}</td>
                    <td style={{ padding: '0.4rem 0.6rem', textAlign: 'right' }}>
                      {k.is_active && (
                        <button onClick={() => handleRevoke(k.key_id)} title="Відкликати" style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--red)', padding: '0.25rem 0.4rem', cursor: 'pointer' }}>
                          <Trash2 size={11} />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Partner program */}
      <div style={panelStyle}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <Handshake size={14} style={{ color: 'var(--cyan)' }} />
          <span className="section-label">ПАРТНЕРСЬКА ПРОГРАМА</span>
        </div>

        {!partnerChecked ? (
          <div style={{ padding: '1rem', textAlign: 'center', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--text-dim)' }}>ЗАВАНТАЖЕННЯ…</div>
        ) : partnerApp ? (
          <div style={{ background: 'var(--bg-void)', border: '1px solid var(--border)', padding: '0.85rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
              <span style={{
                fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, padding: '0.15rem 0.5rem',
                color: partnerApp.status === 'approved' ? 'var(--mint)' : partnerApp.status === 'rejected' ? 'var(--red)' : 'var(--amber)',
                border: `1px solid ${partnerApp.status === 'approved' ? 'var(--mint)' : partnerApp.status === 'rejected' ? 'var(--red)' : 'var(--amber)'}`,
              }}>
                {partnerApp.status.toUpperCase()}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', fontWeight: 700, color: 'var(--text-primary)' }}>
                {partnerApp.company_name} · {partnerApp.partner_tier}
              </span>
              <span style={{ marginLeft: 'auto', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', color: 'var(--mint)' }}>
                {partnerApp.rev_share_pct}% rev share
              </span>
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
              {partnerApp.benefits.map(b => (
                <span key={b} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', border: '1px solid var(--border-dim)', padding: '0.15rem 0.4rem' }}>{b}</span>
              ))}
            </div>
            {partnerApp.status === 'rejected' && partnerApp.review_reason && (
              <div style={{ marginTop: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>Причина: {partnerApp.review_reason}</div>
            )}
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
              <div>
                <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>РІВЕНЬ ПАРТНЕРСТВА</label>
                <select value={form.partner_tier} onChange={e => setForm(f => ({ ...f, partner_tier: e.target.value }))} style={inputStyle}>
                  {PARTNER_TIERS.map(t => <option key={t} value={t}>{t}</option>)}
                </select>
              </div>
              <div>
                <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>НАЗВА КОМПАНІЇ</label>
                <input value={form.company_name} onChange={e => setForm(f => ({ ...f, company_name: e.target.value }))} placeholder="ТОВ Лабораторія" style={inputStyle} />
              </div>
            </div>
            <div>
              <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>ВЕБСАЙТ (https://…)</label>
              <input value={form.website} onChange={e => setForm(f => ({ ...f, website: e.target.value }))} placeholder="https://example.com" style={inputStyle} />
            </div>
            <div>
              <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>ВАРІАНТ ВИКОРИСТАННЯ (мін. 10 символів)</label>
              <textarea value={form.use_case} onChange={e => setForm(f => ({ ...f, use_case: e.target.value }))} rows={3} placeholder="Наприклад: інтеграція AQOE-скринінгу в наш LIMS для клінічних лабораторій…" style={{ ...inputStyle, resize: 'vertical' as const }} />
            </div>
            <div style={{ maxWidth: '220px' }}>
              <label style={{ display: 'block', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: 'var(--text-dim)', marginBottom: '0.25rem' }}>ОРІЄНТОВНО ЗАПИТІВ/МІС</label>
              <input type="number" min={0} value={form.estimated_monthly_calls} onChange={e => setForm(f => ({ ...f, estimated_monthly_calls: Number(e.target.value) }))} style={inputStyle} />
            </div>
            {applyError && <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6rem', color: 'var(--red)' }}>{applyError}</div>}
            <button
              onClick={handleApply}
              disabled={applying || form.company_name.length < 2 || !form.website || form.use_case.length < 10}
              style={{ alignSelf: 'flex-start', display: 'flex', alignItems: 'center', gap: '0.35rem', padding: '0.5rem 0.9rem', background: 'var(--mint)', border: 'none', color: 'var(--bg-void)', fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, cursor: 'pointer', opacity: (applying || form.company_name.length < 2 || !form.website || form.use_case.length < 10) ? 0.5 : 1 }}
            >
              {applying ? <Loader2 size={12} /> : <Handshake size={12} />}
              ПОДАТИ ЗАЯВКУ
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
