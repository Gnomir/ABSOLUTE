/**
 * Запобіжник: кожен маршрут кабінету має свій заголовок у PAGE_META.
 *
 * ЗНАЙДЕНО ЖИВИМ КЛІКОМ, НЕ ТЕСТОМ (рівень 4, ISS-095). Сторінка
 * `/sufficiency` відкрилась і працювала, але шапка над нею писала «КАБІНЕТ» —
 * бо `app/(dashboard)/layout.tsx` шукає найдовший ключ PAGE_META, що є
 * префіксом шляху, і за відсутності падає назад на `/cabinet`:
 *
 *     const pageKey = Object.keys(PAGE_META)
 *       .sort((a, b) => b.length - a.length)
 *       .find(k => pathname.startsWith(k)) ?? '/cabinet';
 *
 * Той `?? '/cabinet'` і є механізм: нова сторінка без запису не падає, не
 * попереджає й не лишає сліду — вона тихо вдягає чужий заголовок. Це клас, а
 * не випадок: так само тихо пройде наступна сторінка, і наступна.
 *
 * Тест читає реальну файлову систему й реальний layout.tsx, а не список,
 * підтриманий вручну. Живе в `lib/`, бо раннер пакета дивиться лише сюди
 * (`node --import tsx --test lib/**\/*.test.ts` у package.json).
 */
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';

const DASHBOARD = join(process.cwd(), 'app', '(dashboard)');
const LAYOUT = join(DASHBOARD, 'layout.tsx');

/**
 * Усі сторінки кабінету, включно з вкладеними (`/integrations/cli`).
 * Обхід рекурсивний навмисно: перша версія цього тесту дивилась лише на
 * верхній рівень і через те вважала чотири реальні вкладені маршрути
 * «осиротілими записами» — помилка самого запобіжника, не коду.
 */
function routeDirs(dir: string = DASHBOARD, prefix = ''): string[] {
  const out: string[] = [];
  for (const d of readdirSync(dir, { withFileTypes: true })) {
    // (group) і [param] — не статичні маршрути; @slot — паралельний.
    if (!d.isDirectory() || /^[([@_.]/.test(d.name)) continue;
    const route = `${prefix}/${d.name}`;
    const here = join(dir, d.name);
    if (['page.tsx', 'page.ts', 'page.jsx']
        .some(f => existsSync(join(here, f)))) {
      out.push(route);
    }
    out.push(...routeDirs(here, route));
  }
  return out;
}

/** Ключі PAGE_META — з тексту layout.tsx, бо сам модуль є 'use client'. */
function pageMetaKeys(): string[] {
  const src = readFileSync(LAYOUT, 'utf8');
  const block = src.match(/PAGE_META[^=]*=\s*\{([\s\S]*?)\n\};/);
  assert.ok(block, 'не знайдено об’єкт PAGE_META у layout.tsx');
  return [...block[1].matchAll(/^\s*'(\/[^']*)'\s*:/gm)].map(m => m[1]);
}

test('тест бачить і маршрути, і ключі — інакше він зелений дарма', () => {
  // Без цього обидві функції могли б повернути порожні списки, і перевірка
  // нижче проходила б, нічого не перевіряючи.
  const routes = routeDirs();
  const keys = pageMetaKeys();
  assert.ok(routes.length >= 5, `знайдено лише ${routes.length} маршрутів`);
  assert.ok(keys.length >= 5, `знайдено лише ${keys.length} ключів PAGE_META`);
  assert.ok(routes.includes('/sufficiency'), routes.join(' '));
});

test('кожна сторінка кабінету має свій заголовок у PAGE_META', () => {
  // Точно та сама умова, що в layout.tsx: підходить будь-який ключ, який є
  // префіксом шляху. Вкладеній сторінці дозволено успадкувати заголовок
  // свого розділу — не дозволено лише мовчки впасти на /cabinet.
  const keys = pageMetaKeys();
  const missing = routeDirs()
    .filter(r => r !== '/cabinet')
    .filter(r => !keys.some(k => r.startsWith(k)));
  assert.deepEqual(missing, [],
    `ці сторінки мовчки показують чужу шапку (fallback на /cabinet у `
    + `layout.tsx): ${missing.join(', ')}. Додайте їм запис у PAGE_META.`);
});

test('у PAGE_META немає ключів без жодної сторінки', () => {
  // Зворотний бік того самого: мертвий запис переживає видалену сторінку й
  // може перехопити шапку іншої, бо пошук іде за префіксом.
  const routes = routeDirs();
  const orphans = pageMetaKeys()
    .filter(k => !routes.some(r => r === k || r.startsWith(k + '/')));
  assert.deepEqual(orphans, [],
    `записи PAGE_META без відповідної сторінки: ${orphans.join(', ')}`);
});

test('fallback на /cabinet справді існує як сторінка', () => {
  assert.ok(routeDirs().includes('/cabinet'),
    'layout.tsx падає назад на /cabinet — якщо такої сторінки більше немає, '
  + 'шапка показуватиме заголовок неіснуючого маршруту');
});
