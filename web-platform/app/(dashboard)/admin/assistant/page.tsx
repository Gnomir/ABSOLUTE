'use client';

import apiClient from '@/lib/api-client';
import {
    AlertCircle, Bot, CheckCircle, ChevronDown, ChevronRight,
    Loader2, Send, Sparkles, Terminal, Wrench
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

// ── Types ────────────────────────────────────────────────────────────────────

interface ToolCall {
    name: string;
    input: Record<string, unknown>;
    result?: string;
}

interface Message {
    role: 'user' | 'assistant';
    content: string;
    tool_calls?: ToolCall[];
    timestamp: Date;
    error?: string;
}

interface AssistantResponse {
    response: string;
    tools_used: Array<{ name: string; input: Record<string, unknown>; result: string }>;
    model: string;
}

// ── Styles ───────────────────────────────────────────────────────────────────

const panel = {
    background: 'var(--bg-panel)',
    border: '1px solid var(--border)',
    borderRadius: '0.75rem',
    padding: '1.25rem',
} as React.CSSProperties;

const elevated = {
    background: 'var(--bg-elevated)',
    borderRadius: '0.5rem',
    padding: '0.75rem 1rem',
} as React.CSSProperties;

// ── Quick actions ─────────────────────────────────────────────────────────────

const QUICK_ACTIONS = [
    { label: 'Show all packages', msg: 'Show me all subscription packages with their current prices' },
    { label: 'List feature flags', msg: 'List all feature flags and their current status' },
    { label: 'Platform overview', msg: 'Give me a full overview of the platform: users, licenses, credits, and active features' },
    { label: 'Enable registration', msg: 'Enable user registration (set registration_open to true)' },
    { label: 'Maintenance mode ON', msg: 'Enable maintenance mode' },
    { label: 'Starter price change', msg: 'Update the starter package price to $49 per month' },
    { label: 'Credit balance check', msg: 'How much total credits do users have in their accounts?' },
    { label: 'Disable debug mode', msg: 'Turn off debug mode' },
];

// ── Tool call display ─────────────────────────────────────────────────────────

function ToolCallDisplay({ tool }: { tool: ToolCall }) {
    const [open, setOpen] = useState(false);

    let resultText = tool.result ?? '';
    let resultObj: unknown = null;
    try { resultObj = JSON.parse(resultText); } catch { /* noop */ }

    return (
        <div style={{
            background: 'rgba(6,182,212,0.04)',
            border: '1px solid rgba(6,182,212,0.2)',
            borderRadius: '0.4rem',
            overflow: 'hidden',
            marginTop: '0.4rem',
        }}>
            <button
                onClick={() => setOpen(o => !o)}
                style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.45rem',
                    padding: '0.4rem 0.65rem',
                    background: 'none',
                    border: 'none',
                    cursor: 'pointer',
                    width: '100%',
                    color: 'var(--cyan)',
                    fontFamily: 'var(--font-mono)',
                    fontSize: '0.68rem',
                }}
            >
                <Wrench size={11} />
                <span style={{ fontWeight: 700 }}>{tool.name}</span>
                <span style={{ color: 'var(--text-dim)', fontSize: '0.62rem', flex: 1, textAlign: 'left' }}>
                    ({Object.keys(tool.input).join(', ')})
                </span>
                {open ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
            </button>

            {open && (
                <div style={{ padding: '0 0.65rem 0.5rem', borderTop: '1px solid rgba(6,182,212,0.1)' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', color: 'var(--text-dim)', marginBottom: '0.3rem', marginTop: '0.35rem' }}>INPUT</div>
                    <pre style={{
                        fontFamily: 'var(--font-mono)',
                        fontSize: '0.65rem',
                        color: 'var(--text-dim)',
                        background: 'var(--bg-page)',
                        borderRadius: '0.3rem',
                        padding: '0.4rem 0.5rem',
                        margin: '0 0 0.4rem',
                        overflowX: 'auto',
                        whiteSpace: 'pre-wrap',
                    }}>
                        {JSON.stringify(tool.input, null, 2)}
                    </pre>
                    {resultText && (
                        <>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.63rem', color: 'var(--text-dim)', marginBottom: '0.3rem' }}>RESULT</div>
                            <pre style={{
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.65rem',
                                color: 'var(--cyan)',
                                background: 'var(--bg-page)',
                                borderRadius: '0.3rem',
                                padding: '0.4rem 0.5rem',
                                margin: 0,
                                overflowX: 'auto',
                                whiteSpace: 'pre-wrap',
                            }}>
                                {resultObj ? JSON.stringify(resultObj, null, 2) : resultText}
                            </pre>
                        </>
                    )}
                </div>
            )}
        </div>
    );
}

// ── Message bubble ────────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: Message }) {
    const isUser = msg.role === 'user';

    return (
        <div style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: isUser ? 'flex-end' : 'flex-start',
            marginBottom: '1rem',
        }}>
            {/* Role indicator */}
            <div style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.35rem',
                marginBottom: '0.3rem',
                color: 'var(--text-dim)',
                fontFamily: 'var(--font-mono)',
                fontSize: '0.62rem',
                letterSpacing: '0.08em',
            }}>
                {!isUser && <Bot size={11} style={{ color: 'var(--cyan)' }} />}
                <span>{isUser ? 'YOU' : 'AQOE ADMIN ASSISTANT'}</span>
                <span style={{ color: 'var(--border)' }}>
                    {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
            </div>

            {/* Bubble */}
            <div style={{
                maxWidth: '82%',
                background: isUser ? 'rgba(6,182,212,0.1)' : 'var(--bg-elevated)',
                border: `1px solid ${isUser ? 'rgba(6,182,212,0.25)' : 'var(--border)'}`,
                borderRadius: isUser ? '0.75rem 0.75rem 0.1rem 0.75rem' : '0.1rem 0.75rem 0.75rem 0.75rem',
                padding: '0.7rem 1rem',
            }}>
                {msg.error ? (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: 'var(--red)' }}>
                        <AlertCircle size={13} />
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem' }}>{msg.error}</span>
                    </div>
                ) : (
                    <div style={{
                        fontSize: '0.82rem',
                        lineHeight: 1.6,
                        color: 'var(--text)',
                        whiteSpace: 'pre-wrap',
                        fontFamily: msg.content.includes('```') ? 'var(--font-mono)' : undefined,
                    }}>
                        {msg.content}
                    </div>
                )}

                {/* Tool calls */}
                {(msg.tool_calls || []).length > 0 && (
                    <div style={{ marginTop: '0.5rem' }}>
                        {msg.tool_calls!.map((tc, i) => (
                            <ToolCallDisplay key={i} tool={tc} />
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
}

// ── Capabilities panel ────────────────────────────────────────────────────────

function CapabilitiesPanel() {
    const tools = [
        { name: 'read_config', desc: 'Read any system configuration value' },
        { name: 'write_config', desc: 'Update system configuration key/value' },
        { name: 'list_packages', desc: 'List all subscription packages with pricing' },
        { name: 'update_package', desc: 'Update subscription package (price, features, limits)' },
        { name: 'list_credit_packages', desc: 'List all Quantum Credit packages' },
        { name: 'update_credit_package', desc: 'Update credit package pricing or credits amount' },
        { name: 'list_feature_flags', desc: 'List all feature flags and their state' },
        { name: 'set_feature_flag', desc: 'Enable or disable any feature flag' },
        { name: 'list_users', desc: 'List users with tier, usage, and status' },
        { name: 'view_analytics', desc: 'View platform analytics: users, licenses, credits, revenue' },
    ];

    return (
        <div style={panel}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.75rem' }}>
                <Terminal size={13} style={{ color: 'var(--cyan)' }} />
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.08em' }}>AVAILABLE TOOLS</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0' }}>
                {tools.map((t, i) => (
                    <div key={t.name} style={{
                        display: 'flex',
                        gap: '0.6rem',
                        padding: '0.45rem 0',
                        borderBottom: i < tools.length - 1 ? '1px solid var(--border)' : 'none',
                    }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--cyan)', flexShrink: 0, minWidth: '160px' }}>{t.name}</span>
                        <span style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>{t.desc}</span>
                    </div>
                ))}
            </div>
        </div>
    );
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function AssistantPage() {
    const [messages, setMessages] = useState<Message[]>([
        {
            role: 'assistant',
            content: 'Hello! I\'m the A.B.S.O.L.U.T.E. Admin Assistant. I can help you manage your platform — change pricing, toggle features, view analytics, and more. What would you like to do?',
            timestamp: new Date(),
        }
    ]);
    const [input, setInput] = useState('');
    const [loading, setLoading] = useState(false);
    const [showCapabilities, setShowCapabilities] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);

    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages]);

    const send = async (text: string = input) => {
        const msg = text.trim();
        if (!msg || loading) return;

        const userMsg: Message = { role: 'user', content: msg, timestamp: new Date() };
        setMessages(prev => [...prev, userMsg]);
        setInput('');
        setLoading(true);

        try {
            const resp = await apiClient.post<AssistantResponse>('/admin/assistant/chat', {
                message: msg,
                history: messages.filter(m => !m.error).slice(-10).map(m => ({
                    role: m.role,
                    content: m.content,
                })),
            });

            const data = resp.data;
            const assistantMsg: Message = {
                role: 'assistant',
                content: data.response,
                tool_calls: (data.tools_used || []).map(tu => ({
                    name: tu.name,
                    input: tu.input,
                    result: tu.result,
                })),
                timestamp: new Date(),
            };
            setMessages(prev => [...prev, assistantMsg]);
        } catch (e: unknown) {
            const err = e as { response?: { data?: { detail?: string } } };
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: '',
                error: err.response?.data?.detail || 'Request failed. Please try again.',
                timestamp: new Date(),
            }]);
        } finally {
            setLoading(false);
            inputRef.current?.focus();
        }
    };

    const handleKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            send();
        }
    };

    const clearHistory = () => {
        setMessages([{
            role: 'assistant',
            content: 'Conversation cleared. How can I help you?',
            timestamp: new Date(),
        }]);
    };

    return (
        <div style={{ padding: '1.5rem 2rem', maxWidth: '1200px', height: 'calc(100vh - 4rem)', display: 'flex', flexDirection: 'column' }}>
            {/* Header */}
            <div style={{ marginBottom: '1rem', flexShrink: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.35rem' }}>
                    <Bot size={20} style={{ color: 'var(--cyan)' }} />
                    <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '1.2rem', fontWeight: 700, margin: 0, letterSpacing: '0.06em' }}>
                        AI ADMIN ASSISTANT
                    </h1>
                    <span style={{ background: 'rgba(6,182,212,0.12)', border: '1px solid var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, letterSpacing: '0.1em', padding: '0.15rem 0.5rem', borderRadius: '0.25rem' }}>
                        CLAUDE-POWERED
                    </span>
                    <div style={{ marginLeft: 'auto', display: 'flex', gap: '0.5rem' }}>
                        <button
                            onClick={() => setShowCapabilities(s => !s)}
                            style={{
                                background: 'transparent',
                                border: '1px solid var(--border)',
                                borderRadius: '0.4rem',
                                color: showCapabilities ? 'var(--cyan)' : 'var(--text-dim)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.68rem',
                                padding: '0.35rem 0.75rem',
                                cursor: 'pointer',
                                display: 'flex',
                                alignItems: 'center',
                                gap: '0.35rem',
                            }}
                        >
                            <Terminal size={11} /> Tools
                        </button>
                        <button
                            onClick={clearHistory}
                            style={{
                                background: 'transparent',
                                border: '1px solid var(--border)',
                                borderRadius: '0.4rem',
                                color: 'var(--text-dim)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.68rem',
                                padding: '0.35rem 0.75rem',
                                cursor: 'pointer',
                            }}
                        >
                            Clear
                        </button>
                    </div>
                </div>
                <p style={{ color: 'var(--text-dim)', fontSize: '0.75rem', margin: 0, fontFamily: 'var(--font-mono)' }}>
                    Natural language interface to platform management — pricing, features, analytics
                </p>
            </div>

            <div style={{ display: 'flex', gap: '1rem', flex: 1, minHeight: 0 }}>
                {/* Chat area */}
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
                    {/* Messages */}
                    <div style={{
                        ...panel,
                        flex: 1,
                        overflowY: 'auto',
                        marginBottom: '0.75rem',
                        padding: '1rem',
                    }}>
                        {messages.map((m, i) => (
                            <MessageBubble key={i} msg={m} />
                        ))}
                        {loading && (
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '0.75rem', marginBottom: '0.5rem' }}>
                                <Loader2 size={13} style={{ animation: 'spin 1s linear infinite' }} />
                                <span>Assistant is thinking…</span>
                            </div>
                        )}
                        <div ref={messagesEndRef} />
                    </div>

                    {/* Input */}
                    <div style={{ ...elevated, display: 'flex', gap: '0.5rem', alignItems: 'flex-end', flexShrink: 0 }}>
                        <textarea
                            ref={inputRef}
                            value={input}
                            onChange={e => setInput(e.target.value)}
                            onKeyDown={handleKey}
                            placeholder="Ask anything — change prices, toggle features, view analytics… (Enter to send)"
                            rows={2}
                            disabled={loading}
                            style={{
                                flex: 1,
                                background: 'var(--bg-page)',
                                border: '1px solid var(--border)',
                                borderRadius: '0.4rem',
                                color: 'var(--text)',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.78rem',
                                padding: '0.5rem 0.75rem',
                                resize: 'none',
                                outline: 'none',
                                lineHeight: 1.5,
                                opacity: loading ? 0.6 : 1,
                            }}
                        />
                        <button
                            onClick={() => send()}
                            disabled={loading || !input.trim()}
                            style={{
                                background: input.trim() && !loading ? 'var(--cyan)' : 'var(--bg-page)',
                                color: input.trim() && !loading ? '#000' : 'var(--text-dim)',
                                border: '1px solid var(--border)',
                                borderRadius: '0.4rem',
                                cursor: input.trim() && !loading ? 'pointer' : 'not-allowed',
                                padding: '0.55rem 0.85rem',
                                display: 'flex',
                                alignItems: 'center',
                                gap: '0.3rem',
                                fontFamily: 'var(--font-mono)',
                                fontSize: '0.72rem',
                                fontWeight: 700,
                                transition: 'background 0.12s, color 0.12s',
                                flexShrink: 0,
                            }}
                        >
                            {loading ? <Loader2 size={14} style={{ animation: 'spin 1s linear infinite' }} /> : <Send size={14} />}
                            Send
                        </button>
                    </div>
                </div>

                {/* Side panel */}
                <div style={{ width: '280px', flexShrink: 0, display: 'flex', flexDirection: 'column', gap: '0.75rem', overflowY: 'auto' }}>
                    {/* Capabilities */}
                    {showCapabilities && <CapabilitiesPanel />}

                    {/* Quick actions */}
                    <div style={panel}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.7rem' }}>
                            <Sparkles size={12} style={{ color: 'var(--cyan)' }} />
                            <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.68rem', fontWeight: 700, letterSpacing: '0.1em', color: 'var(--text-dim)' }}>QUICK ACTIONS</span>
                        </div>
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem' }}>
                            {QUICK_ACTIONS.map((qa, i) => (
                                <button
                                    key={i}
                                    onClick={() => send(qa.msg)}
                                    disabled={loading}
                                    style={{
                                        background: 'var(--bg-elevated)',
                                        border: '1px solid var(--border)',
                                        borderRadius: '0.35rem',
                                        color: 'var(--text)',
                                        fontFamily: 'var(--font-mono)',
                                        fontSize: '0.7rem',
                                        padding: '0.45rem 0.65rem',
                                        cursor: loading ? 'not-allowed' : 'pointer',
                                        textAlign: 'left',
                                        opacity: loading ? 0.5 : 1,
                                        transition: 'border-color 0.12s, color 0.12s',
                                    }}
                                    onMouseEnter={e => { if (!loading) { e.currentTarget.style.borderColor = 'var(--cyan)'; e.currentTarget.style.color = 'var(--cyan)'; }}}
                                    onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text)'; }}
                                >
                                    {qa.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* Usage note */}
                    <div style={{ ...elevated, fontSize: '0.68rem', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', lineHeight: 1.5 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', marginBottom: '0.4rem', color: 'var(--cyan)' }}>
                            <CheckCircle size={11} />
                            <span>All changes are applied in real-time to the live platform.</span>
                        </div>
                        <div>Powered by Claude claude-sonnet-4-6 with 10 admin tools. Actions are logged for audit.</div>
                    </div>
                </div>
            </div>

            <style>{`
                @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
            `}</style>
        </div>
    );
}
