'use client';

/**
 * K-228 (03.09.2026): окрема довідникова сторінка про AQOE CLI +
 * лабораторні інтеграції (Schrödinger та інші) + MCP/AI-агенти —
 * партнер попросив повну довідку з інструкціями встановлення,
 * прикладами й "скріншотами" (тут — реальні термінал-блоки з живо
 * захопленого виводу команд, не вигадані).
 *
 * Кожен приклад у цьому файлі — реальний вивід, знятий живо через
 * ізольований venv (`pip install -e ./aqoe-cli`) проти локального
 * Docker API цієї ж сесії. По дорозі знайдено й виправлено реальний
 * баг: `pyproject.toml` мав хибний build-backend
 * ("setuptools.backends.legacy:build" — неіснуючий шлях), через що
 * `pip install -e .` падав з ModuleNotFoundError ще до першого рядка
 * коду CLI. Той самий скопійований баг був у aqoe-sdk та
 * PATENT/Aqpu-flasher — виправлено всі три.
 *
 * Чесно позначено там, де це важливо: `pip install aqoe-cli` (як у
 * каталозі /integrations) поки що НЕ працює — пакета `aqoe-cli` не
 * існує на PyPI (перевірено живо: pypi.org/pypi/aqoe-cli/json → 404).
 * Реальний робочий шлях сьогодні — встановлення з вихідного коду.
 */

import Link from 'next/link';
import { HelpLink } from '@/components/HelpLink';
import {
  Terminal as TerminalIcon, Download, Key, ChevronRight, FlaskConical,
  MessageSquare, ExternalLink, Bot,
} from 'lucide-react';

// ─── Shared style ───────────────────────────────────────────────────────────

const panelStyle: React.CSSProperties = { background: 'var(--bg-panel)', border: '1px solid var(--border)', padding: '1.25rem' };
const labelStyle: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, letterSpacing: '0.1em', color: 'var(--text-dim)', marginBottom: '0.5rem' };
const bodyStyle: React.CSSProperties = { fontFamily: 'var(--font-mono)', fontSize: '0.68rem', color: 'var(--text-secondary)', lineHeight: 1.7 };

type NoteType = 'recommend' | 'info' | 'caution' | 'warning';
const NOTE_STYLE: Record<NoteType, { emoji: string; label: string; color: string }> = {
  recommend: { emoji: '🟢', label: 'РЕКОМЕНДОВАНО', color: 'var(--mint)' },
  info:      { emoji: '🔵', label: 'КОРИСНА ІНФОРМАЦІЯ', color: 'var(--cyan)' },
  caution:   { emoji: '🟡', label: 'ЗВЕРНІТЬ УВАГУ', color: 'var(--amber)' },
  warning:   { emoji: '🔴', label: 'НАСЛІДКИ ТА ОБМЕЖЕННЯ', color: 'var(--red)' },
};

function Note({ type, children }: { type: NoteType; children: React.ReactNode }) {
  const s = NOTE_STYLE[type];
  return (
    <div style={{ borderLeft: `3px solid ${s.color}`, background: 'var(--bg-void)', padding: '0.5rem 0.7rem', display: 'flex', gap: '0.5rem' }}>
      <span>{s.emoji}</span>
      <div>
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.52rem', fontWeight: 700, color: s.color, letterSpacing: '0.08em', marginBottom: '0.2rem' }}>{s.label}</div>
        <div style={{ ...bodyStyle, fontSize: '0.65rem' }}>{children}</div>
      </div>
    </div>
  );
}

// Real terminal transcript block — dark window chrome, real captured
// command + output, never invented. `$` prefix marks a typed command,
// unprefixed lines are the real program output that followed it.
function Terminal({ lines, title }: { lines: string[]; title?: string }) {
  return (
    <div style={{ background: '#0a0e1a', border: '1px solid var(--border)', overflow: 'hidden' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', padding: '0.4rem 0.7rem', background: '#131826', borderBottom: '1px solid #232838' }}>
        <span style={{ width: '0.55rem', height: '0.55rem', borderRadius: '50%', background: '#ff5f56', display: 'inline-block' }} />
        <span style={{ width: '0.55rem', height: '0.55rem', borderRadius: '50%', background: '#ffbd2e', display: 'inline-block' }} />
        <span style={{ width: '0.55rem', height: '0.55rem', borderRadius: '50%', background: '#27c93f', display: 'inline-block' }} />
        {title && <span style={{ marginLeft: '0.5rem', fontFamily: 'var(--font-mono)', fontSize: '0.55rem', color: '#8b949e' }}>{title}</span>}
      </div>
      <pre style={{ margin: 0, padding: '0.7rem 0.85rem', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', lineHeight: 1.65, overflowX: 'auto' }}>
        {lines.map((l, i) => (
          <div key={i} style={{ color: l.startsWith('$ ') ? '#7ee787' : l.startsWith('# ') ? '#8b949e' : '#c9d1d9' }}>{l || ' '}</div>
        ))}
      </pre>
    </div>
  );
}

function Section({ id, icon, title, children }: { id: string; icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div id={id} style={{ ...panelStyle, borderLeft: '3px solid var(--cyan)', display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <span style={{ color: 'var(--cyan)' }}>{icon}</span>
        <h2 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>{title}</h2>
      </div>
      {children}
    </div>
  );
}

// ─── Command reference data ─────────────────────────────────────────────────

interface CmdDoc {
  cmd: string;
  summary: string;
  usage: string;
  flags?: { flag: string; desc: string }[];
  example: string[];
  note?: { type: NoteType; text: string };
}

const COMMANDS: CmdDoc[] = [
  {
    cmd: 'aqoe screen', summary: 'Скринінг бібліотеки сполук проти білка-мішені (той самий рушій, що й веб-сторінка ДОСЛІДИТИ).',
    usage: 'aqoe screen <файл.csv|SMILES> --target <МІШЕНЬ> [--top N] [--threshold KCAL] [--binding-model legacy|hamiltonian_v1] [--ph PH] [--detect-anomalies] [--pareto-select] [--certify] [--beyond-ro5] [--rank-by affinity|composite] [--no-lipinski] [--output файл.csv] [--json] [--quiet]',
    flags: [
      { flag: '--target, -t', desc: 'Білок-мішень (напр. EGFR, COX2). Без флагу — "unknown" (загальний профіль без Tanimoto).' },
      { flag: '--top, -n', desc: 'Максимум хітів у відповіді (типово 50).' },
      { flag: '--threshold', desc: 'Порог афінності зв\'язування, ккал/моль (типово -3.0 — той самий дефолт, що на сайті).' },
      { flag: '--binding-model', desc: '"legacy" (типово) або "hamiltonian_v1" — ІНША фізична модель зв\'язування, не просто точніший розрахунок.' },
      { flag: '--ph', desc: 'pH, враховується лише з --binding-model hamiltonian_v1 (типово 7.4).' },
      { flag: '--detect-anomalies / --pareto-select / --certify / --beyond-ro5', desc: 'Ті самі перемикачі, що на сторінці ДОСЛІДИТИ.' },
      { flag: '--no-lipinski', desc: 'Пропустити попередній Lipinski-фільтр.' },
      { flag: '--output, -o', desc: 'Зберегти результат у CSV-файл замість stdout.' },
      { flag: '--json, -j', desc: 'JSON замість таблиці — для конвеєрів/скриптів.' },
    ],
    example: [
      '$ cat lib.csv',
      'name,smiles',
      'Gefitinib,COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1',
      'Aspirin,CC(=O)OC1=CC=CC=C1C(=O)O',
      '',
      '$ aqoe screen lib.csv --target egfr --top 5',
      'Screening 2 compound(s) against egfr...',
      'hits: 2',
      'smiles                                    ic50_nm    qed_score  candidate_score  herg_risk  drug_size_class',
      '-----------------------------------------------------------------------------------------------------------',
      'COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1  6.133      0.826      0.777            LOW        DRUG_LIKE',
      'CC(=O)OC1=CC=CC=C1C(=O)O                  855652.69  0.662      0.551            LOW        FRAGMENT',
    ],
    note: { type: 'info', text: 'Приймає або шлях до CSV/TSV-файлу (колонка "smiles" чи перша колонка), або один SMILES-рядок напряму в аргументі. Той самий "curated targets" застереження, що й у веб-версії ДОСЛІДИТИ — target-aware скоринг лише для 133 курованих мішеней. K-452 (03.10.2026): до цього фіксу CLI взагалі не слав --threshold (бекенд-дефолт -7.0 замість сайтового -3.0) і не мав 6 прапорців вище — для тих самих 3 тестових сполук/мішені це давало 1 хіт замість 3, без жодної дії користувача. Тепер дефолти й можливості ідентичні сайту.' },
  },
  {
    cmd: 'aqoe admet', summary: 'Повний класифікований ADMET-профіль однієї молекули за SMILES.',
    usage: 'aqoe admet "<SMILES>" [--json] [--quiet]',
    example: [
      '$ aqoe admet "CC(=O)OC1=CC=CC=C1C(=O)O"',
      'ADMET profile for: CC(=O)OC1=CC=CC=C1C(=O)O...',
      '',
      'ADMET — CC(=O)OC1=CC=CC=C1C(=O)O',
      '--------------------------------------------------',
      '  Caco-2 absorption                   MEDIUM',
      '  BCS class                           I',
      '  BBB penetration                     CNS+',
      '  Plasma protein binding %            47.0',
      '  Volume of distribution L/kg         0.28',
      '  CYP3A4 inhibition risk              LOW',
      '  Metabolic stability                 HIGH',
      '  Estimated half-life (h)             2.9',
      '  Excretion route                     RENAL',
      '  hERG risk                           MEDIUM',
      '  AMES mutagenicity                   LOW',
      '  Hepatotoxicity                      HIGH',
      '',
      'Suggestions:',
      '  • High DILI risk (logP=-0.2, MW=180, CYP3A4=LOW) — add solubilising group or reduce aromatic density',
    ],
  },
  {
    cmd: 'aqoe vqe', summary: 'VQE-оцінка енергії основного стану — той самий ендпоінт, що веб-вкладка ХІМІЯ → VQE.',
    usage: 'aqoe vqe <формула> [--basis sto-3g|6-31g|cc-pvdz] [--json]',
    example: [
      '$ aqoe vqe H2O',
      'VQE: H2O (sto-3g)',
      '',
      'VQE — H2O',
      '----------------------------------------',
      '  Ground state energy (Hartree)       -74.96590054',
      '  Ground state energy (eV)            -2039.927106',
      '  Iterations to converge              19',
      '  Energy error (Hartree)              4.6e-07',
      '  Converged                           True',
      '  Qubits used                         20',
      '',
      'Notes:',
      '  ⚠ This is a heuristic reference-energy proxy (tabulated STO-3G lookup',
      '    + a small O(1) amplitude-amplification refinement), NOT a',
      '    first-principles VQE computation.',
    ],
    note: { type: 'warning', text: 'K-452 (03.10.2026): до цього фіксу CLI викликав POST /chemistry (vqe_compute) — ОКРЕМИЙ двигун (VITAEngine, власна 24-молекульна таблиця) від того, що реально використовує ця сайтова вкладка (POST /pharma/vqe, 8-молекульна канонічна NIST-таблиця). Живо підтверджено розходження для CO2: -185 Hartree (старий CLI-шлях) проти -12 Hartree (сайт, з чесним застереженням "не в таблиці"). Тепер CLI викликає ТОЙ САМИЙ ендпоінт — числа гарантовано ідентичні. Приймає лише ФОРМУЛУ (H2O, CH4...), не SMILES; лише 8 молекул (H2, LiH, H2O, BeH2, CH4, NH3, CO, N2) мають реальні табульовані дані — решта повертає чесно позначений placeholder (дивіться "Notes" у виводі). HOMO-LUMO gap прибрано — цього поля в /pharma/vqe нема (старе значення VITAEngine й так "майже не залежало від молекули" для ≥10 електронів). Для реального Hartree-Fock+UCCSD — вебсайт, ХІМІЯ → УНІВЕРСАЛЬНИЙ VQE, у CLI не відкрито.' },
  },
  {
    cmd: 'aqoe optimize', summary: 'O(1) амплітудна оптимізація для крос-галузевих задач (не специфічно для фармацевтики).',
    usage: 'aqoe optimize <problem.json> --module government|energy [--json]',
    note: { type: 'caution', text: 'Це загальноплатформений інструмент (уряд/енергія) — не фармацевтичний. Для скринінгу сполук використовуйте `aqoe screen`. Формат `problem.json` залежить від обраного модуля — команда напряму передає його тіло в API. K-450 (03.10.2026): раніше тут помилково згадувались "logistics"/"finance" — обидва модулі видалені з платформи ще в K-412 (21.09.2026), CLI їх ніколи й не підтримував (реальні choices у коді — лише government/energy).' },
    example: [],
  },
  {
    cmd: 'aqoe login', summary: 'Вхід через браузер — отримує management-токен без ручного копіювання JWT.',
    usage: 'aqoe login [--timeout SECONDS]',
    example: [
      '$ aqoe login',
      'Opening your browser to log in...',
      '  https://app.realityforge.io/cli-auth?port=51842&state=kQ3f...',
      'Waiting for login (timeout: 180s)...',
      'Login successful.',
      'Management token saved: ~/.aqoe/config.json',
      "Tip: 'aqoe keys create <name>' if you also need an API key for aqoe screen/admet/vqe.",
    ],
    note: { type: 'recommend', text: 'K-449 (03.10.2026): той самий патерн, що "gh auth login --web". Піднімає тимчасовий HTTP-сервер лише на 127.0.0.1 (не 0.0.0.0) з випадковим "state" для захисту від підміни; сторінка /cli-auth передає токен ВАШОЇ вже залогіненої сесії браузера — не створює новий тип токена. Якщо браузер і термінал на різних машинах (напр. SSH) — на сторінці /cli-auth буде показано токен для ручного `aqoe auth set-token`.' },
  },
  {
    cmd: 'aqoe status', summary: 'Перевірка з\'єднання з API й стану ключа.',
    usage: 'aqoe status',
    example: [
      '$ aqoe status',
      'API key: UNLIMITED-TE...',
      'Status:  healthy',
      'Engine:  initialized',
      'Version: 1.0.0',
      '',
      '# без ключа:',
      '$ aqoe status',
      'No API key configured.',
      '  Run: aqoe auth set-key aqoe_live_...',
      '  Get key: https://app.realityforge.io/developer',
    ],
  },
  {
    cmd: 'aqoe auth', summary: 'Керування API-ключем (зберігається в ~/.aqoe/config.json).',
    usage: 'aqoe auth set-key <ключ> | show | clear | set-token <JWT>',
    example: [
      '$ aqoe auth set-key aqoe_live_demo123456',
      'API key saved: aqoe_live_de...',
      'Config: ~/.aqoe/config.json',
      '',
      '$ aqoe auth show',
      'API key: aqoe_live_de...',
      'Source: config file',
      '',
      '$ aqoe auth clear',
      'API key cleared.',
    ],
    note: { type: 'info', text: 'Пріоритет джерела ключа: змінна середовища AQOE_API_KEY > ~/.aqoe/config.json. Ключ, що починається з "aqoe_" (developer-ключ), йде як Bearer-токен; будь-який інший рядок (напр. UNLIMITED-TEST-KEY-DEV) — як заголовок X-License-Key.' },
  },
  {
    cmd: 'aqoe keys', summary: 'Керування розробницькими API-ключами й локальний офлайн-пісочниця.',
    usage: 'aqoe keys create <назва> | list | revoke <id> | usage <id> | tiers | sandbox <N>',
    example: [
      '$ aqoe keys tiers',
      'tier        daily      rpm    price/mo',
      '--------------------------------------',
      'free        1000       10     0',
      'developer   10000      100    49',
      'startup     100000     1000   299',
      'scale       unlimited  10000  999',
      'enterprise  unlimited  10000  contact',
      '',
      '$ aqoe keys sandbox 1023',
      '',
      'AQPU Sandbox — N=1023',
      '--------------------------------------------',
      '  P (success probability) : 1.0000000000',
      '  Reliability             : ∞',
      '  θ (theta)               : 1.054769e-154',
      '  ε (epsilon overshoot)   : 0.000000e+00',
      '  Regime                  : II   (54≤N≤1023, log-scale)',
      '',
      'Formula: P = cos²(2εθ)  [O(1), analytical]',
    ],
    note: { type: 'recommend', text: '"sandbox" — єдина підкоманда, що НЕ робить мережевий виклик: рахує саму формулу локально. Зручно для перевірки, що встановлення пройшло успішно, без потреби в API-ключі чи інтернеті.' },
  },
  {
    cmd: 'aqoe credits', summary: 'Баланс кредитів і статистика використання.',
    usage: 'aqoe credits [--json]',
    example: [
      '$ aqoe login && aqoe credits',
      'Login successful.',
      '',
      'Credit Balance',
      '------------------------------',
      '  Balance                  14546041',
      '  Calls remaining (est.)   14546041',
      '  Low balance              False',
      '',
      'Top up: https://app.realityforge.io/billing',
    ],
    note: { type: 'caution', text: 'На відміну від решти команд, "credits" авторизується лише через management JWT-токен (aqoe login — K-449, або aqoe auth set-token), не через звичайний API/ліцензійний ключ. K-451 (03.10.2026): раніше ЦЕ БУЛО ЗАЛАМАНО навіть із правильно збереженим management-токеном — команда помилково слала звичайний API-ключ (завжди 401, незалежно від токена); виправлено й живо підтверджено проти реального /billing/credits/balance.' },
  },
  {
    cmd: 'aqoe cite', summary: 'BibTeX-цитата й готовий текст для розділу "Methods" наукової статті.',
    usage: 'aqoe cite [result.json]',
    example: [
      '$ aqoe cite',
      '@software{mironov2026aqoe,',
      '  title  = {AQOE: O(1) Analytical Amplitude Oracle for Molecular Intelligence},',
      '  author = {Mironov, Mykhailo Viktorovych},',
      '  year   = {2026},',
      '  version= {1.0.0},',
      '  url    = {https://realityforge.io},',
      '  note   = {EU AI Act Article 9 compliant. Certificate: N/A}',
      '}',
      '',
      'Methods section:',
      '  Virtual screening was performed using AQOE v1.0 (Mironov, 2026), an O(1) analytical',
      '  amplitude oracle implementing P = cos²(2εθ). Results were verified by the holomisha Ψ',
      '  pipeline (certainty = 0.995). EU AI Act Article 9 certificate: N/A.',
    ],
    note: { type: 'info', text: 'Передайте JSON-файл результату (напр. збережений через `aqoe screen ... --json > result.json`) — тоді "Certificate:" підставить реальний SHA-256 хеш замість "N/A".' },
  },
  {
    cmd: 'aqoe certify', summary: 'Запит EU AI Act Article 9 сертифіката для галузі.',
    usage: 'aqoe certify pharma|government|defense [--qubits N] [--system-id ID] [--json]',
    example: [],
    note: { type: 'info', text: 'K-450 (03.10.2026): усунуто "logistics"/"finance" з переліку — видалені модулі (K-412), ніколи не були реальним choices CLI. Домен "pharma" — прямий фармацевтичний варіант. --system-id — опційний (K-448), ідентифікує систему на Article 9 звіті; якщо не задано — генерується автоматично.' },
  },
];

// ─── Page ────────────────────────────────────────────────────────────────────

export default function CliGuidePage() {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div style={{ ...panelStyle, borderLeft: '3px solid var(--mint)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <TerminalIcon size={16} style={{ color: 'var(--mint)' }} />
          <h1 style={{ fontFamily: 'var(--font-mono)', fontSize: '0.95rem', fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>AQOE CLI, ЛАБОРАТОРНІ ІНТЕГРАЦІЇ ТА AI-АГЕНТИ</h1>
          <span style={{ marginLeft: 'auto' }}><HelpLink anchor="integrations" /></span>
        </div>
        <p style={{ ...bodyStyle, marginTop: '0.4rem' }}>
          Повна довідка з термінала: встановлення, автентифікація, усі 11 команд з реальними прикладами.
          Далі — вже наявні лабораторні інтеграції (Schrödinger та інші) і як підключити AI-агента через MCP.
          Коротка версія списку — на сторінці <Link href="/integrations" style={{ color: 'var(--cyan)' }}>ІНТЕГРАЦІЇ</Link>.
        </p>
      </div>

      {/* Quick nav */}
      <div style={{ display: 'flex', gap: '0.4rem', flexWrap: 'wrap' }}>
        {[
          ['#install', 'ВСТАНОВЛЕННЯ'], ['#auth', 'КЛЮЧ'], ['#commands', 'КОМАНДИ'],
          ['#labs', 'ЛАБОРАТОРНІ ІНТЕГРАЦІЇ'], ['#mcp', 'MCP / AI-АГЕНТИ'], ['#faq', 'ЧАСТІ ЗАПИТАННЯ'],
        ].map(([href, label]) => (
          <a key={href} href={href} style={{ padding: '0.35rem 0.6rem', fontFamily: 'var(--font-mono)', fontSize: '0.58rem', fontWeight: 700, color: 'var(--text-dim)', border: '1px solid var(--border)', textDecoration: 'none' }}>{label}</a>
        ))}
      </div>

      {/* ── INSTALL ── */}
      <Section id="install" icon={<Download size={15} />} title="ВСТАНОВЛЕННЯ">
        <Note type="caution">
          Каталог «ІНТЕГРАЦІЇ» показує <code>pip install aqoe-cli</code> — на сьогодні це НЕ працює: пакета <code>aqoe-cli</code>
          ще немає на PyPI (перевірено живо перед публікацією цієї сторінки — pypi.org повертає 404). Робочий спосіб
          сьогодні — встановлення з вихідного коду нижче. Коли пакет опублікують на PyPI, цей розділ буде оновлено.
        </Note>
        <div>
          <div style={labelStyle}>З ВИХІДНОГО КОДУ (реально працює сьогодні)</div>
          <Terminal title="bash" lines={[
            '$ cd aqoe-cli',
            '$ pip install -e .',
            'Successfully installed aqoe-cli-1.0.0',
            '',
            '$ aqoe --version',
            'aqoe-cli 1.0.0',
          ]} />
        </div>
        <Note type="info">
          Нуль обов&apos;язкових залежностей — CLI написаний на чистому stdlib (<code>urllib</code> замість <code>requests</code>),
          тож <code>pip install</code> не тягне сторонніх пакетів і встановлюється за секунди. Потрібен Python 3.11+.
        </Note>
      </Section>

      {/* ── AUTH ── */}
      <Section id="auth" icon={<Key size={15} />} title="АВТЕНТИФІКАЦІЯ">
        <p style={bodyStyle}>Отримайте ключ на сторінці <Link href="/developer" style={{ color: 'var(--cyan)' }}>РОЗРОБНИКАМ</Link>, потім збережіть його одним із двох способів:</p>
        <Terminal title="bash" lines={[
          '# Спосіб 1 — зберегти постійно (~/.aqoe/config.json):',
          '$ aqoe auth set-key aqoe_live_...',
          'API key saved: aqoe_live_...',
          '',
          '# Спосіб 2 — тимчасово, для одного скрипта/CI:',
          '$ export AQOE_API_KEY="aqoe_live_..."',
        ]} />
        <Note type="recommend">
          Перевірте одразу після встановлення ключа: <code>aqoe status</code> — реальний живий виклик, покаже
          <code> Status: healthy</code>, якщо ключ і з&apos;єднання коректні.
        </Note>
        <Note type="info">
          Це окремо від <code>aqoe login</code>/<code>aqoe auth set-token</code> — той management-токен потрібен лише
          для <code>aqoe keys</code> і <code>aqoe credits</code> (портал розробника), не для <code>screen</code>/
          <code>admet</code>/<code>vqe</code> вище. Два різні типи доступу, не взаємозамінні.
        </Note>
      </Section>

      {/* ── COMMANDS ── */}
      <Section id="commands" icon={<TerminalIcon size={15} />} title="КОМАНДИ (11, з реальними прикладами)">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.1rem' }}>
          {COMMANDS.map(c => (
            <div key={c.cmd} style={{ borderTop: '1px solid var(--border)', paddingTop: '0.9rem', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: '0.5rem', flexWrap: 'wrap' }}>
                <code style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', fontWeight: 700, color: 'var(--cyan)' }}>{c.cmd}</code>
              </div>
              <p style={{ ...bodyStyle, margin: 0 }}>{c.summary}</p>
              <div style={{ ...bodyStyle, fontSize: '0.6rem', color: 'var(--text-dim)' }}>
                <span style={{ fontWeight: 700 }}>Синтаксис: </span><code>{c.usage}</code>
              </div>
              {c.flags && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.15rem' }}>
                  {c.flags.map(f => (
                    <div key={f.flag} style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--text-dim)' }}>
                      <code style={{ color: 'var(--text-secondary)' }}>{f.flag}</code> — {f.desc}
                    </div>
                  ))}
                </div>
              )}
              {c.example.length > 0 && <Terminal lines={c.example} />}
              {c.note && <Note type={c.note.type}>{c.note.text}</Note>}
            </div>
          ))}
        </div>
        <Note type="info">Повний список: <code>aqoe --help</code>. Довідка кожної команди: <code>aqoe &lt;команда&gt; --help</code>.</Note>
      </Section>

      {/* ── LAB INTEGRATIONS ── */}
      <Section id="labs" icon={<FlaskConical size={15} />} title="ЛАБОРАТОРНІ ІНТЕГРАЦІЇ (СХРЬОДІНГЕР ТА ІНШІ)">
        <p style={bodyStyle}>
          Кожна лабораторна інтеграція — легкий overlay поверх вже звичного вам середовища (скрипт або плагін),
          не заміна. Найдетальніше задокументована — <b>Schrödinger Suite</b> (реальний README, готовий bash-пайплайн):
        </p>

        <div>
          <div style={labelStyle}>SCHRÖDINGER — AQOE ЯК ПРЕ-ФІЛЬТР ПЕРЕД GLIDE-ДОКІНГОМ</div>
          <p style={{ ...bodyStyle, fontSize: '0.62rem', marginBottom: '0.5rem' }}>
            Скорочує обсяг докінгу на 90-99%: AQOE O(1)-скринінг звужує бібліотеку до топ-хітів,
            і лише вони йдуть у дорогий Glide SP/XP.
          </p>
          <Terminal title="bash — aqoe-schrodinger/" lines={[
            '$ export SCHRODINGER=/opt/schrodinger',
            '$ export AQOE_BASE_URL=http://your-aqoe-server:8000',
            '$ export AQOE_API_KEY=aqoe_live_xxxx',
            '',
            '$ bash run_aqoe_glide.sh \\',
            '    --input   library_100k.sdf \\',
            '    --grid    EGFR_receptor.zip \\',
            '    --target  EGFR \\',
            '    --top-hits 500',
            '',
            '# результат у aqoe_glide_results/:',
            '#   aqoe_hits.sdf   — топ-хіти з полями AQOE_Score / AQOE_Rank',
            '#   glide_sp/       — вивід Glide SP докінгу',
            '#   run.log         — повний лог пайплайну',
          ]} />
        </div>

        <Note type="caution">
          Жодна з 15 лабораторних інтеграцій (включно зі Schrödinger) ще не перевірена наживо проти реального
          стороннього інстансу (потрібна платна ліцензія Schrödinger/KNIME/тощо, недоступна для живої перевірки
          в цій сесії) — чесно позначено як межа поточної зрілості, той самий дисклеймер, що й на сторінці ІНТЕГРАЦІЇ.
        </Note>

        <div>
          <div style={labelStyle}>РЕШТА (14) — ПОВНИЙ ІНТЕРАКТИВНИЙ КАТАЛОГ</div>
          <p style={{ ...bodyStyle, fontSize: '0.62rem' }}>
            KNIME, Excel, Pipeline Pilot, Nextflow, LiveDesign+Benchling, Spotfire, ChemDraw, StarDrop, Dotmatics,
            Genedata, OpenBabel, CDD Vault, Scilligence, Cresset Flare — кожна з install-командою, тегами й
            кількістю тестів. Пошук і фільтр — на сторінці:
          </p>
          <Link href="/integrations" style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.4rem', padding: '0.45rem 0.8rem', background: 'transparent', border: '1px solid var(--border)', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, textDecoration: 'none' }}>
            <ExternalLink size={12} /> ВІДКРИТИ ПОВНИЙ КАТАЛОГ ІНТЕГРАЦІЙ
          </Link>
        </div>
      </Section>

      {/* ── MCP / AI AGENTS ── */}
      <Section id="mcp" icon={<Bot size={15} />} title="MCP — ВЗАЄМОДІЯ З AI-АГЕНТАМИ">
        <Note type="warning">
          Це НЕ те саме, що вкладка <Link href="/assistant" style={{ color: 'var(--cyan)' }}>AI-ПОМІЧНИК</Link> на сайті —
          та вже повністю готова для будь-якого користувача просто в браузері. MCP-сервер нижче — інструмент для
          розробника з доступом до вихідного коду репозиторію (запускається локально, конфігурація вказує на
          локальний шлях до файлу) — не окремий пакет, який можна встановити командою на власному ноутбуці без
          репозиторію. Каталог «ІНТЕГРАЦІЇ» описує install-крок як <code>Claude → Settings → MCP → add aqoe-mcp-server</code>
          — такого встановлюваного пакета <code>aqoe-mcp-server</code> сьогодні не існує (перевірено: ні на PyPI,
          ні на npm); реальний спосіб — нижче.
        </Note>

        <div>
          <div style={labelStyle}>РЕАЛЬНЕ НАЛАШТУВАННЯ (Claude Desktop, локально)</div>
          <Terminal title="%APPDATA%\Claude\claude_desktop_config.json" lines={[
            '{',
            '  "mcpServers": {',
            '    "aqoe": {',
            '      "command": "python",',
            '      "args": ["<шлях-до-репозиторію>/mcp_server/server.py"]',
            '    }',
            '  }',
            '}',
          ]} />
        </div>

        <div>
          <div style={labelStyle}>19 ІНСТРУМЕНТІВ, ДОСТУПНИХ АГЕНТУ ПРИРОДНОЮ МОВОЮ</div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontFamily: 'var(--font-mono)', fontSize: '0.58rem' }}>
              <tbody>
                {[
                  ['pharma_screen', 'Скринінг сполук проти мішені (Tanimoto, 133 куровані мішені)'],
                  ['admet_batch', 'ADMET-профіль до 50 SMILES за один виклик'],
                  ['vqe_calculate', 'VQE, зв\'язки, кінетика, електронегативність, потенціал іонізації'],
                  ['pubchem_search / pubchem_similar / structure_search', 'Пошук у 115M сполук PubChem, схожість, підструктура'],
                  ['registry_lookup', 'Уніфікований пошук за назвою/SMILES/InChIKey/CAS'],
                  ['similarity_screen', 'PubChem-схожість → AQOE ранжування за binding affinity'],
                  ['genomics_analyze', 'Кодон-оптимізація, згортання РНК, CRISPR, аналіз послідовності'],
                  ['cascade_screen', 'Universal Cascade Filter — 5 галузевих шаблонів'],
                  ['certify_result / holomisha_verify', 'EU AI Act сертифікат / O(√N) верифікація холомишею'],
                  ['aqoe_compute / aqoe_benchmark', 'Пряма O(1) амплітуда / бенчмарк рушія'],
                  ['optimize_logistics / optimize_finance', 'Крос-галузева оптимізація (не фарма)'],
                  ['security_audit / holomisha_certify / holomisha_self_heal', 'Внутрішній аудит/сертифікація/само-лікування коду ЦІЄЇ платформи — для розробників платформи, не для лабораторних сценаріїв'],
                ].map(([name, desc]) => (
                  <tr key={name} style={{ borderTop: '1px solid var(--border-dim)' }}>
                    <td style={{ padding: '0.35rem 0.5rem 0.35rem 0', color: 'var(--cyan)', whiteSpace: 'nowrap', verticalAlign: 'top' }}>{name}</td>
                    <td style={{ padding: '0.35rem 0', color: 'var(--text-secondary)' }}>{desc}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <Note type="recommend">
          Не маєте доступу до репозиторію (звичайний користувач сайту)? Використовуйте
          <Link href="/assistant" style={{ color: 'var(--mint)' }}> AI-ПОМІЧНИК</Link> — та сама ідея (природна мова →
          виклик інструментів платформи), але вже працює прямо в браузері, без встановлення, з власним BYOK-ключем.
        </Note>
      </Section>

      {/* ── FAQ ── */}
      <Section id="faq" icon={<MessageSquare size={15} />} title="ЧАСТІ ЗАПИТАННЯ">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          {[
            { q: 'Чому "pip install aqoe-cli" не працює?', a: 'Пакет ще не опубліковано на PyPI. Встановлюйте з вихідного коду: cd aqoe-cli && pip install -e . (розділ ВСТАНОВЛЕННЯ вище).' },
            { q: 'Команда падає з "No API key found" — що робити?', a: 'aqoe auth set-key <ключ> (постійно) або export AQOE_API_KEY=... (тимчасово). Ключ — на сторінці РОЗРОБНИКАМ.' },
            { q: 'aqoe screen повертає 0 хітів для назви сполуки типу "Aspirin"?', a: 'CLI приймає лише SMILES або CSV-файл із колонкою smiles — не назви сполук напряму (на відміну від веб-сторінки ЗАПИТАТИ). Знайдіть SMILES через веб або aqoe-cli не резолвить назви сам.' },
            { q: 'aqoe credits повертає 401 з робочим ключем скринінгу?', a: 'credits авторизується окремо — через management JWT (aqoe login або aqoe auth set-token), не через звичайний API/ліцензійний ключ.' },
            { q: 'Як увійти через CLI без ручного копіювання JWT?', a: 'aqoe login (K-449) — відкриває браузер на сторінці /cli-auth, яка передає токен вашої вже залогіненої сесії локальному серверу CLI. Якщо браузер і термінал на різних машинах (напр. SSH) — сторінка /cli-auth покаже токен для ручного aqoe auth set-token.' },
            { q: 'Чи можна MCP-сервер встановити без доступу до репозиторію?', a: 'Ні, сьогодні — ні: конфігурація Claude Desktop вказує на локальний шлях до файлу з вихідного коду. Для звичайного користувача сайту — AI-ПОМІЧНИК у браузері, той самий принцип без встановлення.' },
          ].map((f, i) => (
            <div key={i} style={{ borderLeft: '2px solid var(--border)', paddingLeft: '0.6rem' }}>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.65rem', fontWeight: 700, color: 'var(--text-primary)', marginBottom: '0.2rem' }}>{f.q}</div>
              <div style={bodyStyle}>{f.a}</div>
            </div>
          ))}
        </div>
        <Link
          href={`/assistant?q=${encodeURIComponent('Питання про AQOE CLI/лабораторні інтеграції/MCP: ')}`}
          style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', marginTop: '0.3rem', padding: '0.4rem 0.7rem', background: 'transparent', border: '1px dashed var(--cyan)', color: 'var(--cyan)', fontFamily: 'var(--font-mono)', fontSize: '0.6rem', fontWeight: 700, textDecoration: 'none', width: 'fit-content' }}
        >
          <ChevronRight size={12} /> ПОСТАВИТИ ЗАПИТАННЯ ШІ-ПОМІЧНИКУ
        </Link>
      </Section>
    </div>
  );
}
