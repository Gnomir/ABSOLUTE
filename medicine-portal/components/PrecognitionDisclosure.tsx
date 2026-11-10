/**
 * ISS-040 (10.11.2026): Precognition √N-вибірка — це покриття, а не пошук.
 * Бекенд віддає `precognition_disclosure` (core/precognition_sampling.py::
 * coverage_disclosure) лише коли вибірка реально скоротила вхід; тут —
 * той самий факт українською, без жодних порівнянь із Гровером.
 */
export interface PrecognitionDisclosureData {
  evaluated_fraction: number;
  unevaluated_count: number;
  note: string;
}

export function PrecognitionDisclosure({ disclosure }: { disclosure?: PrecognitionDisclosureData | null }) {
  if (!disclosure) return null;
  const pct = (disclosure.evaluated_fraction * 100).toFixed(2);
  return (
    <div
      title={disclosure.note}
      style={{ fontFamily: 'var(--font-mono)', fontSize: '0.58rem', color: 'var(--amber)', lineHeight: 1.6, padding: '0.5rem 0.6rem', background: 'var(--bg-void)', border: '1px solid var(--border-dim)' }}
    >
      ⚠ Precognition — вибірка для покриття, не пошук: оцінено {pct}% бібліотеки,
      ще {disclosure.unevaluated_count.toLocaleString()} сполук не оцінювались зовсім.
      Очікувано знайдено лише ≈{pct}% справжніх активних; найкраща сполука може бути
      серед неоцінених. Для вичерпного скринінгу вимкніть вибірку.
    </div>
  );
}
