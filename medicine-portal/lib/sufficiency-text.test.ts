/**
 * Тести українського шару тексту (lib/sufficiency-text.ts).
 *
 * Що саме тут закріплено і чому:
 *  - ПОВНОТА: кожен код, який сервер уміє віддати, має переклад. Код без
 *    перекладу — це англійське речення посеред українського UI, тобто рівно
 *    той дефект, який цей модуль і закриває;
 *  - ДЕГРАДАЦІЯ: невідомий код повертає англійський оригінал, а не порожній
 *    рядок. Мовчазне зникнення примітки небезпечніше за непереклад — примітка
 *    попереджає, що число є НИЖНЬОЮ межею;
 *  - ЖОДНОЇ УМОВИ: тут не повторюється умова сервера (коли саме примітка
 *    з'являється) — лише відображення коду в текст. Тест на те, що числа
 *    справді потрапляють у речення, ловить зворотне: якщо хтось почне
 *    обчислювати умову тут, числа перестануть збігатися з відповіддю.
 */
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  CONFIDENCE_CODES,
  NOTE_CODES,
  UA_DISCLAIMERS,
  basisUk,
  confidenceBasisUk,
  disclaimerUk,
  noteUk,
} from './sufficiency-text';

const FACTS = { n_vars: 60, restarts: 300, hits: 3, distinct_local_optima: 300 };
const EN = 'ENGLISH FALLBACK';

/** Кирилиця присутня — дешева, але дієва перевірка «це не англійська». */
function isUkrainian(s: string): boolean {
  return /[а-яїієґ]/i.test(s);
}

// ─── Повнота ────────────────────────────────────────────────────────────────

test('кожен NOTE_CODE має український переклад', () => {
  for (const code of NOTE_CODES) {
    const t = noteUk(code, FACTS, EN);
    assert.notEqual(t, EN, `код ${code} не перекладено`);
    assert.ok(isUkrainian(t), `код ${code} дав не український текст: ${t}`);
  }
});

test('кожен CONFIDENCE_CODE має український переклад', () => {
  for (const code of CONFIDENCE_CODES) {
    const t = confidenceBasisUk(code, FACTS, EN);
    assert.notEqual(t, EN, `код ${code} не перекладено`);
    assert.ok(isUkrainian(t), `код ${code} дав не український текст: ${t}`);
  }
});

test('набори кодів збігаються з core/classical_sufficiency_screen.py', () => {
  // NOTE_CODES / CONFIDENCE_CODES там; розходження означає або переклад, що
  // ніколи не рендериться, або код, що рендериться англійською.
  assert.deepEqual([...NOTE_CODES], [
    'space_enumerated', 'exact_enumerated', 'local_search_missed_exact',
    'exact_route_treewidth', 'single_basin', 'distinct_at_ceiling', 'hit_once',
  ]);
  assert.deepEqual([...CONFIDENCE_CODES], [
    'enumerated', 'exact_enumerated', 'converged', 'partial', 'sparse',
  ]);
});

// ─── Деградація ─────────────────────────────────────────────────────────────

test('невідомий код примітки повертає англійський оригінал, не порожнечу', () => {
  assert.equal(noteUk('brand_new_code_from_the_server', FACTS, EN), EN);
});

test('невідомий код довіри повертає англійський оригінал', () => {
  assert.equal(confidenceBasisUk('something_else', FACTS, EN), EN);
});

test('невідомий disclaimer_id повертає англійський оригінал', () => {
  assert.equal(disclaimerUk('sufficiency-screen-v2', EN), EN);
});

// ─── Числа беруться з відповіді, а не вигадуються ───────────────────────────

test('примітка про стелю називає кількість спусків із відповіді', () => {
  const t = noteUk('distinct_at_ceiling', { ...FACTS, restarts: 123 }, EN);
  assert.match(t, /123/);
  assert.match(t, /НИЖНЬОЮ межею/);
});

test('основа мітки «sparse» називає hits і restarts із відповіді', () => {
  const t = confidenceBasisUk('sparse', { ...FACTS, hits: 7, restarts: 500 }, EN);
  assert.match(t, /лише 7 з 500/);
});

test('«sparse» додає «на стелі», лише коли distinct досяг restarts', () => {
  const at = confidenceBasisUk('sparse',
    { n_vars: 60, restarts: 300, hits: 3, distinct_local_optima: 300 }, EN);
  const below = confidenceBasisUk('sparse',
    { n_vars: 60, restarts: 300, hits: 3, distinct_local_optima: 120 }, EN);
  assert.match(at, /стелі роздільної здатності/);
  assert.ok(!/стелі роздільної здатності/.test(below));
});

test('перебір простору називає 2^n точок', () => {
  const t = noteUk('space_enumerated',
    { n_vars: 2, restarts: 20, hits: 20, distinct_local_optima: 1 }, EN);
  assert.match(t, /4 точок/);
});

test('basisUk несе n, кількість спусків і seed', () => {
  const t = basisUk({ ...FACTS, n_vars: 6, restarts: 300 }, 42);
  assert.match(t, /6 змінних/);
  assert.match(t, /300 випадкових спусків/);
  assert.match(t, /seed 42/);
});

// ─── Дисклеймер ─────────────────────────────────────────────────────────────

test('український дисклеймер покриває всі три заперечення оригіналу', () => {
  // Той самий зміст, що DISCLAIMER у core/classical_sufficiency_screen.py:
  // (1) не доведений оптимум, (2) не квантова перевага, (3) не міра
  // складності для точних солверів. Контрольна сума англійського тексту
  // прибита на сервері — зміна там валить тест і приводить сюди.
  const ua = UA_DISCLAIMERS['sufficiency-screen-v1'];
  assert.ok(ua, 'немає перекладу для поточного DISCLAIMER_ID');
  assert.match(ua, /не доведений глобальний оптимум/);
  assert.match(ua, /не оцінка квантової переваги/);
  assert.match(ua, /branch-and-bound/);
});

test('точний маршрут має свій дисклеймер і він не заперечує доведення', () => {
  // ISS-101: сторінка показувала «ДОВЕДЕНИЙ ОПТИМУМ −18.000000» і рядком
  // нижче «а не доведений глобальний оптимум» — обидва рядки з однієї
  // відповіді. Переклад для нового id мусить існувати і мусить казати
  // протилежне до старого саме в цьому місці.
  const uk = disclaimerUk('sufficiency-screen-exact-v1', EN);
  assert.notEqual(uk, EN, 'немає українського тексту для точного маршруту');
  assert.ok(isUkrainian(uk));
  assert.ok(uk.includes('доведений глобальний оптимум'), uk);
  assert.ok(!uk.includes('а не доведений'), uk);
  // і три заперечення оригіналу лишаються на місці
  assert.ok(uk.includes('квантової переваги'), uk);
  assert.ok(uk.includes('branch-and-bound'), uk);
});

test('disclaimerUk віддає український текст для поточного id', () => {
  const t = disclaimerUk('sufficiency-screen-v1', EN);
  assert.notEqual(t, EN);
  assert.ok(isUkrainian(t));
});
