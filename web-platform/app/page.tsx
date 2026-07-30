import Link from 'next/link';
import {
    ArrowRight,
    CheckCircle,
    ChevronRight,
    Cpu,
    Globe,
    Heart,
    Lock,
    Server,
    Shield,
    Zap,
} from 'lucide-react';
import LandingNavBar from '@/components/LandingNavBar';

// ─── Data ────────────────────────────────────────────────────────────────────

const FEATURES = [
    {
        icon: Cpu,
        title: 'Three-Engine Architecture',
        description:
            'Rust Native (≤1,023 qubits, 174M ops/sec), WASM Log-Tensor (≤5B qubits), and WASM Unlimited — all O(1) complexity.',
    },
    {
        icon: Server,
        title: 'On-Premise Deployment',
        description:
            'The SDK runs entirely on your own servers. Your data never leaves your infrastructure. Full control, zero vendor lock-in.',
    },
    {
        icon: Lock,
        title: 'Hardware-Bound Licensing',
        description:
            'Each license is cryptographically bound to your server. No unauthorized redistribution. Blockchain verification on Polygon.',
    },
    {
        icon: Shield,
        title: 'Enterprise-Grade Security',
        description:
            'JWT + bcrypt/SHA3-512, CSRF protection, rate limiting, IP binding, audit logs and compliance scoring built-in.',
    },
    {
        icon: Globe,
        title: 'Industry Modules',
        description:
            'Purpose-built modules for Logistics, Finance, Defense, Pharma, and Government — each with domain-specific quantum algorithms.',
    },
    {
        icon: Zap,
        title: 'Real-Time Dashboard',
        description:
            'Live metrics, operation history, usage analytics, and engine performance — all visible in your personal dashboard.',
    },
];

const PLANS = [
    {
        name: 'Starter',
        price: '$1,000',
        cycle: '/month',
        qubit: '1,023',
        sessions: '1 server',
        highlight: false,
        features: [
            'Rust Native Engine',
            'Up to 1,023 qubits',
            '1 server binding',
            '1 industry module',
            'Dashboard access',
            'Email support',
        ],
    },
    {
        name: 'Professional',
        price: '$5,000',
        cycle: '/month',
        qubit: '5 Billion',
        sessions: '3 servers',
        highlight: true,
        features: [
            'All engines (Rust + WASM)',
            'Up to 5 Billion qubits',
            '3 server bindings',
            '2 industry modules',
            'Priority support',
            'Compliance dashboard',
        ],
    },
    {
        name: 'Enterprise',
        price: '$25,000',
        cycle: '/month',
        qubit: '5 Billion',
        sessions: '10 servers',
        highlight: false,
        features: [
            'All engines + unlimited modules',
            'Up to 5 Billion qubits',
            '10 server bindings',
            'All industry modules',
            'SLA 99.9%',
            'Dedicated support',
        ],
    },
    {
        name: 'Unlimited',
        price: '$100,000',
        cycle: '/month',
        qubit: '∞',
        sessions: 'Unlimited',
        highlight: false,
        features: [
            'Unlimited qubits',
            'Unlimited servers',
            'All industry modules',
            'White-label rights',
            'Custom SLA',
            '24/7 hotline',
        ],
    },
];

const INDUSTRIES = [
    { name: 'Logistics', desc: 'Route optimization, fleet management, demand forecasting' },
    { name: 'Finance', desc: 'Fraud detection, portfolio optimization, risk quantization' },
    { name: 'Defense', desc: 'Threat assessment, intelligence analysis, cryptographic evaluation' },
    { name: 'Pharma', desc: 'Drug screening, protein folding, VQE simulation, ADMET analysis' },
    { name: 'Government', desc: 'Budget allocation, urban planning, emergency dispatch, audit automation' },
];

// ─── Components ───────────────────────────────────────────────────────────────


function Hero() {
    return (
        <section className="relative overflow-hidden bg-gradient-to-b from-zinc-950 to-zinc-900 py-28 text-white">
            <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_0%,rgba(59,130,246,0.15),transparent_70%)]" />
            <div className="relative mx-auto max-w-4xl px-6 text-center">
                <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-4 py-1.5 text-sm text-blue-300">
                    <Cpu className="h-4 w-4" /> O(1) Quantum Amplitude Computation
                </div>
                <h1 className="mb-6 text-5xl font-black leading-tight tracking-tight sm:text-6xl">
                    Quantum computation
                    <br />
                    <span className="bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
                        on your own servers
                    </span>
                </h1>
                <p className="mb-10 text-lg text-zinc-400 max-w-2xl mx-auto leading-relaxed">
                    A.B.S.O.L.U.T.E. is an on-premise SDK that brings three-engine quantum amplitude
                    computation to your infrastructure. 174 million operations per second. Your data never leaves your servers.
                </p>
                <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
                    <Link
                        href="/register"
                        className="flex items-center gap-2 rounded-xl bg-blue-600 px-8 py-4 text-base font-semibold hover:bg-blue-700 transition"
                    >
                        Start Free Trial <ArrowRight className="h-5 w-5" />
                    </Link>
                    <a
                        href="#features"
                        className="flex items-center gap-2 rounded-xl border border-zinc-700 px-8 py-4 text-base font-semibold text-zinc-300 hover:border-zinc-500 hover:text-white transition"
                    >
                        Learn More <ChevronRight className="h-5 w-5" />
                    </a>
                </div>
                <div className="mt-14 grid grid-cols-3 gap-6 border-t border-zinc-800 pt-10 text-center">
                    <div>
                        <p className="text-3xl font-black text-white">174M</p>
                        <p className="text-sm text-zinc-500">ops/sec peak</p>
                    </div>
                    <div>
                        <p className="text-3xl font-black text-white">O(1)</p>
                        <p className="text-sm text-zinc-500">complexity</p>
                    </div>
                    <div>
                        <p className="text-3xl font-black text-white">5B+</p>
                        <p className="text-sm text-zinc-500">qubit support</p>
                    </div>
                </div>
            </div>
        </section>
    );
}

function Features() {
    return (
        <section id="features" className="bg-white dark:bg-zinc-900 py-24">
            <div className="mx-auto max-w-7xl px-6">
                <div className="mb-14 text-center">
                    <h2 className="text-4xl font-black text-zinc-900 dark:text-white">
                        Built for production
                    </h2>
                    <p className="mt-3 text-zinc-500 dark:text-zinc-400 max-w-xl mx-auto">
                        Every component designed for enterprise deployment — security, performance, and compliance first.
                    </p>
                </div>
                <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
                    {FEATURES.map((f) => (
                        <div
                            key={f.title}
                            className="rounded-2xl border border-zinc-100 dark:border-zinc-800 p-6 hover:border-blue-200 dark:hover:border-blue-900 transition"
                        >
                            <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 dark:bg-blue-900/30">
                                <f.icon className="h-5 w-5 text-blue-600 dark:text-blue-400" />
                            </div>
                            <h3 className="mb-2 font-semibold text-zinc-900 dark:text-white">{f.title}</h3>
                            <p className="text-sm text-zinc-500 dark:text-zinc-400 leading-relaxed">{f.description}</p>
                        </div>
                    ))}
                </div>
            </div>
        </section>
    );
}

function Industries() {
    return (
        <section id="industries" className="bg-zinc-50 dark:bg-zinc-950 py-24">
            <div className="mx-auto max-w-7xl px-6">
                <div className="mb-14 text-center">
                    <h2 className="text-4xl font-black text-zinc-900 dark:text-white">Industry Modules</h2>
                    <p className="mt-3 text-zinc-500 dark:text-zinc-400">
                        Domain-specific quantum algorithms for the sectors that matter most.
                    </p>
                </div>
                <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {INDUSTRIES.map((ind) => (
                        <div
                            key={ind.name}
                            className="flex items-start gap-4 rounded-xl bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 p-5"
                        >
                            <CheckCircle className="h-5 w-5 mt-0.5 text-green-500 flex-shrink-0" />
                            <div>
                                <p className="font-semibold text-zinc-900 dark:text-white">{ind.name}</p>
                                <p className="mt-0.5 text-sm text-zinc-500 dark:text-zinc-400">{ind.desc}</p>
                            </div>
                        </div>
                    ))}
                    <div className="flex items-center justify-center rounded-xl border border-dashed border-zinc-300 dark:border-zinc-700 p-5 text-sm text-zinc-400">
                        Custom modules available on Enterprise+
                    </div>
                </div>
            </div>
        </section>
    );
}

function Pricing() {
    return (
        <section id="pricing" className="bg-white dark:bg-zinc-900 py-24">
            <div className="mx-auto max-w-7xl px-6">
                <div className="mb-14 text-center">
                    <h2 className="text-4xl font-black text-zinc-900 dark:text-white">Simple, transparent pricing</h2>
                    <p className="mt-3 text-zinc-500 dark:text-zinc-400">
                        Annual plans save 20%. All plans include a 14-day free trial.
                    </p>
                </div>
                <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
                    {PLANS.map((plan) => (
                        <div
                            key={plan.name}
                            className={`relative flex flex-col rounded-2xl border p-6 ${plan.highlight
                                ? 'border-blue-500 bg-blue-600 text-white shadow-xl shadow-blue-900/30'
                                : 'border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800/50'
                                }`}
                        >
                            {plan.highlight && (
                                <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-white px-3 py-0.5 text-xs font-bold text-blue-600">
                                    Most Popular
                                </span>
                            )}
                            <p className={`text-sm font-semibold ${plan.highlight ? 'text-blue-200' : 'text-zinc-500 dark:text-zinc-400'}`}>
                                {plan.name}
                            </p>
                            <p className="mt-2 text-3xl font-black">
                                {plan.price}
                                <span className={`text-sm font-normal ${plan.highlight ? 'text-blue-200' : 'text-zinc-400'}`}>
                                    {plan.cycle}
                                </span>
                            </p>
                            <div className={`mt-4 space-y-2 text-sm ${plan.highlight ? 'text-blue-100' : 'text-zinc-600 dark:text-zinc-400'}`}>
                                {plan.features.map((f) => (
                                    <div key={f} className="flex items-center gap-2">
                                        <CheckCircle className="h-4 w-4 flex-shrink-0" />
                                        {f}
                                    </div>
                                ))}
                            </div>
                            <Link
                                href="/register"
                                className={`mt-6 block rounded-lg px-4 py-2.5 text-center text-sm font-semibold transition ${plan.highlight
                                    ? 'bg-white text-blue-600 hover:bg-blue-50'
                                    : 'bg-blue-600 text-white hover:bg-blue-700'
                                    }`}
                            >
                                Get Started
                            </Link>
                        </div>
                    ))}
                </div>
            </div>
        </section>
    );
}

function Mission() {
    return (
        <section id="mission" className="bg-zinc-950 py-24 text-white">
            <div className="mx-auto max-w-3xl px-6 text-center">
                <div className="mb-6 inline-flex h-14 w-14 items-center justify-center rounded-full bg-red-500/20">
                    <Heart className="h-7 w-7 text-red-400" />
                </div>
                <h2 className="text-4xl font-black">
                    60% of all revenue goes to
                    <br />
                    <span className="text-red-400">"Come Back Alive" Foundation</span>
                </h2>
                <p className="mt-6 text-lg text-zinc-400 leading-relaxed">
                    A.B.S.O.L.U.T.E. was created by Inventor Mironov Mykhailo Viktorovych with a mission:
                    revolutionary technology that directly supports the Ukrainian Armed Forces.
                    Every subscription you purchase contributes directly to this cause.
                </p>
                <p className="mt-4 text-sm text-zinc-500">
                    Charitable allocation is transparently tracked in our admin dashboard.
                    Available for audit on request.
                </p>
                <a
                    href="https://savelife.in.ua"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-8 inline-flex items-center gap-2 rounded-xl border border-red-500/40 px-6 py-3 text-sm font-semibold text-red-300 hover:border-red-400 hover:text-red-200 transition"
                >
                    Come Back Alive Foundation <ArrowRight className="h-4 w-4" />
                </a>
            </div>
        </section>
    );
}

function Footer() {
    return (
        <footer className="bg-zinc-950 border-t border-zinc-800 py-12 text-zinc-500">
            <div className="mx-auto max-w-7xl px-6 flex flex-col md:flex-row items-center justify-between gap-6">
                <div>
                    <p className="text-white font-black">A.B.S.O.L.U.T.E.</p>
                    <p className="text-sm mt-1">
                        Analytical Binary System for Optimized Log-Tensor Unified Transcendental Execution
                    </p>
                    <p className="text-sm mt-1">Author: Mironov Mykhailo Viktorovych</p>
                </div>
                <div className="flex gap-8 text-sm">
                    <Link href="/login" className="hover:text-white transition">Sign in</Link>
                    <Link href="/register" className="hover:text-white transition">Register</Link>
                    <a href="#pricing" className="hover:text-white transition">Pricing</a>
                    <a href="#mission" className="hover:text-white transition">Mission</a>
                </div>
            </div>
        </footer>
    );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function LandingPage() {
    return (
        <>
            <LandingNavBar />
            <main>
                <Hero />
                <Features />
                <Industries />
                <Pricing />
                <Mission />
            </main>
            <Footer />
        </>
    );
}
