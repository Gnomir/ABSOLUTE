/**
 * Розбір матриці QUBO з того, що вставив користувач — CSV або JSON.
 *
 * Чому окремий модуль, а не функція всередині сторінки: логіка розбору вже
 * існує двічі — у `_load_matrix` (aqoe-cli/aqoe_cli/main.py) для CLI і тут для
 * UI. Дві ручні копії одного правила, що розходяться, — це рівно той клас
 * дефекту, який розбирала сесія 246 (ISS-071). Між Python і TypeScript код не
 * спільний, але всередині портала він мусить бути один і покритий тестами, а
 * не похований у JSX, куди тестовий раннер цього пакета (`node --test
 * lib/**\/*.test.ts`) навіть не заглядає.
 *
 * Перевірка на клієнті не дублює серверну, а доповнює її: локально можна
 * назвати НОМЕР РЯДКА, якого серверний 422 назвати не може, і не витрачати
 * запит на свідомо зламаний вхід.
 */

/** Межі з api/routes/sufficiency.py — _MAX_VARS / _MAX_RESTARTS. */
export const MAX_VARS = 256;
export const MAX_RESTARTS = 2000;

export type ParseResult =
  | { matrix: number[][] }
  | { error: string };

function parseJsonMatrix(trimmed: string): ParseResult {
  let parsed: unknown;
  try {
    parsed = JSON.parse(trimmed);
  } catch {
    return { error: 'Це не валідний JSON. Перевірте дужки й коми.' };
  }

  if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
    const obj = parsed as Record<string, unknown>;
    const inner = obj.matrix ?? obj.Q;
    if (inner === undefined) {
      return { error: 'JSON-об’єкт мусить мати ключ "matrix" (або "Q").' };
    }
    parsed = inner;
  }

  if (!Array.isArray(parsed)) {
    return { error: 'Очікується список рядків: [[...], [...]].' };
  }

  const rows: number[][] = [];
  for (let i = 0; i < parsed.length; i++) {
    const row = parsed[i];
    if (!Array.isArray(row)) {
      return { error: `Рядок ${i + 1} не є списком.` };
    }
    const nums: number[] = [];
    for (const v of row) {
      // Number('') === 0 і Number(null) === 0 — порожня клітка не є нулем,
      // і приймати її як нуль означало б тихо змінити задачу користувача.
      if (v === '' || v === null || typeof v === 'boolean') {
        return { error: `Рядок ${i + 1}: порожня клітка — це не нуль.` };
      }
      const num = Number(v);
      if (!Number.isFinite(num)) {
        return { error: `Рядок ${i + 1}: «${String(v)}» не є скінченним числом.` };
      }
      nums.push(num);
    }
    rows.push(nums);
  }
  return { matrix: rows };
}

function parseCsvMatrix(trimmed: string): ParseResult {
  const lines = trimmed.split(/\r?\n/).filter(l => l.trim() !== '');
  const sep = trimmed.includes(',') ? /\s*,\s*/ : /\s+/;
  const rows: number[][] = [];

  for (let idx = 0; idx < lines.length; idx++) {
    const cells = lines[idx].trim().split(sep).filter(c => c !== '');
    const nums = cells.map(Number);
    if (nums.some(n => !Number.isFinite(n))) {
      // Перший рядок із назв колонок — не дані. Лабораторії віддають CSV
      // із заголовком частіше, ніж без нього, тож він пропускається; але
      // лише перший, і лише доки не прочитано ні одного числового рядка.
      if (idx === 0 && rows.length === 0) continue;
      return { error: `Рядок ${idx + 1}: не всі клітки — числа.` };
    }
    rows.push(nums);
  }
  return { matrix: rows };
}

/**
 * Розбирає вставлений текст у квадратну матрицю чисел.
 * Повертає або {matrix}, або {error} з повідомленням українською — ніколи
 * не кидає виняток, щоб виклик у UI не потребував try/catch.
 */
export function parseQuboMatrix(text: string): ParseResult {
  const trimmed = text.trim();
  if (!trimmed) {
    return { error: 'Вставте матрицю QUBO — CSV або JSON.' };
  }

  const looksJson = trimmed.startsWith('[') || trimmed.startsWith('{');
  const parsed = looksJson ? parseJsonMatrix(trimmed) : parseCsvMatrix(trimmed);
  if ('error' in parsed) return parsed;

  const rows = parsed.matrix;
  if (rows.length === 0) {
    return { error: 'У матриці немає числових рядків.' };
  }
  if (rows.length > MAX_VARS) {
    return {
      error: `Матриця завелика: ${rows.length} рядків, максимум ${MAX_VARS}.`,
    };
  }

  const n = rows.length;
  for (let i = 0; i < n; i++) {
    if (rows[i].length !== n) {
      return {
        error: `Матриця мусить бути квадратною: ${n} рядків, `
             + `а рядок ${i + 1} має ${rows[i].length} колонок.`,
      };
    }
  }
  return { matrix: rows };
}

/**
 * Приклад для кнопки «ПРИКЛАД» — щоб користувач дійшов до результату, не
 * знаючи ні API, ні формату. Діагональ +2, позадіагональ −1 при n=6: оптимум
 * x = [1,1,1,1,1,1] дає 2·6 − 6·5 = −18, і більшість спусків його досягає,
 * тож приклад показує саме зелену зону.
 */
export const EXAMPLE_EASY_QUBO = [
  '2,-1,-1,-1,-1,-1',
  '-1,2,-1,-1,-1,-1',
  '-1,-1,2,-1,-1,-1',
  '-1,-1,-1,2,-1,-1',
  '-1,-1,-1,-1,2,-1',
  '-1,-1,-1,-1,-1,2',
].join('\n');

/** Очікуваний оптимум прикладу — пін, щоб приклад не «поплив» непомітно. */
export const EXAMPLE_EASY_OPTIMUM = -18;
