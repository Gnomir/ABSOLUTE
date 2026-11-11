/**
 * Тести розбору матриці QUBO (lib/qubo-matrix.ts).
 *
 * Раннер пакета — вбудований у Node: `node --import tsx --test lib/**\/*.test.ts`.
 *
 * Що саме тут закріплено і чому:
 *  - помилки українською з НОМЕРОМ РЯДКА — серверний 422 такого сказати не
 *    може, і це єдина причина мати перевірку на клієнті взагалі;
 *  - порожня клітка НЕ є нулем: `Number('')` у JavaScript дає 0, тож без
 *    явної перевірки зламаний CSV тихо перетворився б на іншу, валідну
 *    задачу — і користувач отримав би правильний результат не для своєї
 *    матриці. Це найнебезпечніший із можливих тут дефектів, бо він не
 *    падає;
 *  - приклад із кнопки «ПРИКЛАД» має свій пін на оптимум, щоб він не
 *    «поплив» непомітно разом із правками форматування.
 */
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  EXAMPLE_EASY_OPTIMUM,
  EXAMPLE_EASY_QUBO,
  MAX_RESTARTS,
  MAX_VARS,
  parseQuboMatrix,
} from './qubo-matrix';

function ok(text: string): number[][] {
  const r = parseQuboMatrix(text);
  assert.ok(!('error' in r), `очікувався успіх, отримано: ${JSON.stringify(r)}`);
  return (r as { matrix: number[][] }).matrix;
}

function err(text: string): string {
  const r = parseQuboMatrix(text);
  assert.ok('error' in r, `очікувалась помилка, отримано: ${JSON.stringify(r)}`);
  return (r as { error: string }).error;
}

// ─── CSV ────────────────────────────────────────────────────────────────────

test('CSV без заголовка', () => {
  assert.deepEqual(ok('2,-1\n-1,2'), [[2, -1], [-1, 2]]);
});

test('CSV із рядком назв колонок — заголовок не є даними', () => {
  assert.deepEqual(ok('v1,v2\n2,-1\n-1,2'), [[2, -1], [-1, 2]]);
});

test('CSV через пробіли', () => {
  assert.deepEqual(ok('2 -1\n-1 2'), [[2, -1], [-1, 2]]);
});

test('порожні рядки пропускаються', () => {
  assert.deepEqual(ok('2,-1\n\n-1,2\n\n'), [[2, -1], [-1, 2]]);
});

test('пробіли навколо чисел не ламають розбір', () => {
  assert.deepEqual(ok(' 2 , -1 \n -1 , 2 '), [[2, -1], [-1, 2]]);
});

test('дробові й експоненційні числа', () => {
  assert.deepEqual(ok('0.5,-1e-3\n-1e-3,0.5'), [[0.5, -0.001], [-0.001, 0.5]]);
});

test('нечисловий рядок у СЕРЕДИНІ називає свій номер', () => {
  const m = err('2,-1\nабв,-1\n-1,2');
  assert.match(m, /Рядок 2/);
});

test('лише перший рядок може бути заголовком', () => {
  // другий текстовий рядок — це вже дані, і він мусить впасти
  const m = err('v1,v2\n2,-1\nx,y');
  assert.match(m, /Рядок 3/);
});

// ─── JSON ───────────────────────────────────────────────────────────────────

test('голий масив', () => {
  assert.deepEqual(ok('[[2,-1],[-1,2]]'), [[2, -1], [-1, 2]]);
});

test('обєкт із ключем matrix, сторонні ключі ігноруються', () => {
  assert.deepEqual(ok('{"matrix": [[1,0],[0,1]], "note": "x"}'),
                   [[1, 0], [0, 1]]);
});

test('обєкт із ключем Q', () => {
  assert.deepEqual(ok('{"Q": [[3]]}'), [[3]]);
});

test('зламаний JSON', () => {
  assert.match(err('{not json'), /не валідний JSON/);
});

test('JSON-обєкт без matrix/Q', () => {
  assert.match(err('{"restarts": 300}'), /matrix/);
});

test('JSON, де рядок не є списком', () => {
  assert.match(err('[[1,2], 3]'), /Рядок 2/);
});

test('JSON із рядковим числом приймається', () => {
  assert.deepEqual(ok('[["2","-1"],["-1","2"]]'), [[2, -1], [-1, 2]]);
});

test('JSON із нечисловим текстом називає рядок', () => {
  assert.match(err('[[1,"abc"],[0,1]]'), /Рядок 1/);
});

// ─── Найнебезпечніший випадок: тихе перетворення ─────────────────────────────

test('порожня клітка в JSON НЕ стає нулем', () => {
  // Number('') === 0 у JavaScript. Без явної перевірки це дало б валідну,
  // але ІНШУ задачу — і правильний результат не для матриці користувача.
  assert.match(err('[[1,""],[0,1]]'), /не нуль/);
});

test('null у JSON НЕ стає нулем', () => {
  assert.match(err('[[1,null],[0,1]]'), /не нуль/);
});

test('true/false НЕ стають 1/0', () => {
  assert.match(err('[[1,true],[0,1]]'), /не нуль/);
});

test('NaN та Infinity відхиляються', () => {
  assert.match(err('[["NaN","1"],["1","1"]]'), /скінченним/);
  assert.match(err('[["Infinity","1"],["1","1"]]'), /скінченним/);
});

// ─── Форма ──────────────────────────────────────────────────────────────────

test('неквадратна матриця називає і розмір, і рядок', () => {
  const m = err('1,2,3\n4,5,6');
  assert.match(m, /квадратною/);
  assert.match(m, /2 рядк/);
});

test('рядок іншої довжини в середині', () => {
  const m = err('1,2,3\n4,5\n7,8,9');
  assert.match(m, /рядок 2/);
});

test('порожній вхід', () => {
  assert.match(err(''), /Вставте матрицю/);
  assert.match(err('   \n  '), /Вставте матрицю/);
});

test('матриця більша за межу сервера відхиляється локально', () => {
  const n = MAX_VARS + 1;
  const row = new Array(n).fill('0').join(',');
  const text = new Array(n).fill(row).join('\n');
  assert.match(err(text), new RegExp(String(MAX_VARS)));
});

test('матриця рівно на межі приймається', () => {
  const row = new Array(MAX_VARS).fill('0').join(',');
  const text = new Array(MAX_VARS).fill(row).join('\n');
  assert.equal(ok(text).length, MAX_VARS);
});

test('матриця 1x1 приймається', () => {
  assert.deepEqual(ok('5'), [[5]]);
});

// ─── Приклад із кнопки ──────────────────────────────────────────────────────

test('приклад розбирається і є квадратним 6x6', () => {
  const m = ok(EXAMPLE_EASY_QUBO);
  assert.equal(m.length, 6);
  m.forEach(r => assert.equal(r.length, 6));
});

test('оптимум прикладу справді -18 — перевірено перебором 2^6', () => {
  // Пін проти тихого «пливу» прикладу: якщо хтось змінить матрицю для
  // краси, це впаде, а не просто покаже інше число в UI.
  const Q = ok(EXAMPLE_EASY_QUBO);
  const n = Q.length;
  let best = Infinity;
  for (let mask = 0; mask < (1 << n); mask++) {
    const x = Array.from({ length: n }, (_, i) => (mask >> i) & 1);
    let e = 0;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) e += Q[i][j] * x[i] * x[j];
    }
    if (e < best) best = e;
  }
  assert.equal(best, EXAMPLE_EASY_OPTIMUM);
});

test('межі збігаються з серверними', () => {
  // api/routes/sufficiency.py: _MAX_VARS = 256, _MAX_RESTARTS = 2_000.
  // Розходження тут означало б або відхилення валідного вводу локально,
  // або марний запит, що гарантовано отримає 422.
  assert.equal(MAX_VARS, 256);
  assert.equal(MAX_RESTARTS, 2000);
});
