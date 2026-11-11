/**
 * Український текст для відповіді Classical Sufficiency Screen.
 *
 * ЧОМУ ЦЕ ОКРЕМИЙ МОДУЛЬ, А НЕ РЯДКИ ВСЕРЕДИНІ СТОРІНКИ
 * Сервер (`core/classical_sufficiency_screen.py`) віддає прозу англійською:
 * `confidence_basis`, кожну з `notes` і `disclaimer`. На українському UI це
 * дефект — його знайдено живим кліком у браузері на рівні 4, а не тестом.
 *
 * Перекласти це можна двома способами. Можна зіставляти англійські слова —
 * тобто повторити в клієнті ту умову, що породила речення; друга ручна копія
 * правила розходиться з першою мовчки, рівно як ISS-064/ISS-071 у сесії 246.
 * Або сервер віддає КОД поруч із реченням, і умова лишається в одному місці.
 *
 * Обрано друге. Сервер тепер віддає `confidence_code`, `note_codes[]` (пара
 * до `notes[]` за індексом), `hits` і `disclaimer_id`; тут — лише відображення
 * код → український текст, без жодної умови. Невідомий код НЕ ковтається: він
 * повертає англійський оригінал, тож новий код на сервері без перекладу
 * деградує до «показано англійською», а не до «показано не те».
 *
 * Пари код↔речення закріплені на сервері
 * (`tests/unit/test_classical_sufficiency_screen.py::TestMachineReadableCodes`,
 * перевірено мутацією), а повнота цього файлу — у `sufficiency-text.test.ts`.
 */

/** Коди з core/classical_sufficiency_screen.py — CONFIDENCE_CODES. */
export const CONFIDENCE_CODES = [
  'enumerated',
  'converged',
  'partial',
  'sparse',
] as const;

/** Коди з core/classical_sufficiency_screen.py — NOTE_CODES. */
export const NOTE_CODES = [
  'space_enumerated',
  'single_basin',
  'distinct_at_ceiling',
  'hit_once',
] as const;

/** Числа з відповіді, потрібні, щоб скласти речення українською. */
export interface TextFacts {
  n_vars: number;
  restarts: number;
  hits: number;
  distinct_local_optima: number;
}

const NBSP = ' ';

/** Український відповідник `confidence_basis` — чому саме така мітка. */
export function confidenceBasisUk(
  code: string,
  f: TextFacts,
  fallback: string,
): string {
  switch (code) {
    case 'enumerated':
      return `n=${f.n_vars}: усього ${2 ** f.n_vars} можливих наборів — `
           + `спуски перебрали простір повністю, тож це точний оптимум.`;
    case 'converged':
      return `${f.hits} з ${f.restarts} незалежних спусків зійшлися на одному `
           + `значенні, і всього ${f.distinct_local_optima} різних локальних `
           + `оптимумів на всю вибірку.`;
    case 'partial':
      return `${f.hits} з ${f.restarts} спусків дійшли до цього значення, `
           + `серед ${f.distinct_local_optima} різних локальних оптимумів.`;
    case 'sparse':
      return `лише ${f.hits} з ${f.restarts} спусків дійшли до цього значення, `
           + `серед ${f.distinct_local_optima} різних локальних оптимумів`
           + (f.distinct_local_optima >= f.restarts
               ? ' (на стелі роздільної здатності)' : '')
           + `; глибшої улоговини спуски могли просто не зачепити. `
           + `Калібрування: на задачах із доведеним за побудовою оптимумом `
           + `мітка «weak» знаходила його в 30 випадках зі 77, і всі 47 `
           + `промахів мали саме її, жоден — «strong».`;
    default:
      return fallback;
  }
}

/** Український відповідник однієї примітки з `notes`. */
export function noteUk(code: string, f: TextFacts, fallback: string): string {
  switch (code) {
    case 'space_enumerated':
      return `n=${f.n_vars}: простір пошуку має ${2 ** f.n_vars} точок, тож `
           + `спуски перебрали його весь — найкраща енергія тут є точним `
           + `оптимумом, а не найкращим зі знайденого.`;
    case 'single_basin':
      return `Кожен спуск дійшов до того самого значення: або ландшафт `
           + `одномодальний, або одна улоговина покриває майже всі випадкові `
           + `старти.`;
    case 'distinct_at_ceiling':
      return `Усі ${f.restarts} спусків закінчились у РІЗНИХ локальних `
           + `оптимумах, тож «різних локальних оптимумів» уперлося в стелю `
           + `роздільної здатності і є НИЖНЬОЮ межею: улоговин щонайменше `
           + `стільки, а найімовірніше — значно більше. На n${NBSP}≥${NBSP}40 `
           + `при α${NBSP}≤${NBSP}1 саме в цьому режимі скринінг не знаходить `
           + `доведений оптимум у 61% випадків — тому мітка тут «weak».`;
    case 'hit_once':
      return `Найкраща енергія досягнута рівно один раз, тож частка влучень `
           + `лежить на підлозі роздільної здатності цієї кількості спусків: `
           + `«очікувано спусків» і «спусків на 99%» — нижні межі, і більша `
           + `кількість спусків їх уточнить.`;
    default:
      return fallback;
  }
}

/**
 * Українські дисклеймери за `disclaimer_id`.
 *
 * Ключ — не версія UI, а ідентичність англійського тексту на сервері.
 * `DISCLAIMER_ID` там прив'язаний до контрольної суми самого тексту тестом
 * `test_disclaimer_id_is_pinned_to_the_disclaimer_text`, тож змінити межі
 * сервісу й лишити тут старий переклад — не мовчазна, а червона дія.
 */
export const UA_DISCLAIMERS: Record<string, string> = {
  'sufficiency-screen-v1':
    'Вимірює достатність випадкового локального пошуку 1-opt на поданій '
  + 'матриці. Найкраща енергія — це найкраще зі знайденого цими спусками, '
  + 'а не доведений глобальний оптимум. Це не оцінка квантової переваги і '
  + 'не міра складності для branch-and-bound чи комерційних точних солверів.',
};

/** Дисклеймер українською або англійський оригінал, якщо id незнайомий. */
export function disclaimerUk(id: string, fallback: string): string {
  return UA_DISCLAIMERS[id] ?? fallback;
}

/**
 * Український відповідник `basis` — на чому саме зроблено вимір.
 * Текст фіксований, числа — з відповіді; сервер тримає свій англійський
 * варіант у `_BASIS` (api/routes/sufficiency.py).
 */
export function basisUk(f: TextFacts, seed: number): string {
  return `Виміряно на матриці з цього запиту: ${f.n_vars} змінних, `
       + `${f.restarts} випадкових спусків 1-opt, seed ${seed}. Без архетипу, `
       + `без синтетичного замінника, без обрізання n нижче за розмір запиту.`;
}
