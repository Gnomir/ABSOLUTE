'use client';
import { useState, useMemo, useCallback } from 'react';

export type SortDirection = 'asc' | 'desc';

export type SortAccessor<T> = (row: T) => number | string | boolean | null | undefined;

function compareValues(a: unknown, b: unknown): number {
  if (a == null && b == null) return 0;
  if (a == null) return 1; // nulls/undefined always sort last, regardless of direction
  if (b == null) return -1;
  if (typeof a === 'boolean' && typeof b === 'boolean') {
    if (a === b) return 0;
    return a ? -1 : 1; // true before false
  }
  if (typeof a === 'string' && typeof b === 'string') return a.localeCompare(b);
  return (a as number) - (b as number);
}

/**
 * Click-to-sort for a results table. Partner, 23.09.2026 (screenshot on
 * /discover, "не тільки на одній сторінці це на багатьох" -- 12 pages in
 * app/(dashboard) build a <table> the same way: a plain string[] of
 * headers mapped to <th>, rows rendered from an unsorted array, no click
 * handler anywhere). This hook is the one shared piece of sort logic for
 * all of them, so each page wires it the same way instead of 12
 * independent, drifting implementations.
 *
 * `accessors` maps a column key (the same string used in the header
 * label/SortableTh) to a function pulling the comparable value out of a
 * row -- needed because several columns are computed (e.g. ADMET is
 * `c.admet.overall`, not a flat field) rather than a 1:1 field name.
 */
export function useTableSort<T>(rows: T[], accessors: Record<string, SortAccessor<T>>) {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<SortDirection>('desc');

  const toggleSort = useCallback((key: string) => {
    setSortKey(prevKey => {
      if (prevKey === key) {
        setSortDir(prevDir => (prevDir === 'asc' ? 'desc' : 'asc'));
        return key;
      }
      setSortDir('desc'); // new column: start with "most interesting first" (desc)
      return key;
    });
  }, []);

  const sorted = useMemo(() => {
    if (!sortKey) return rows;
    const accessor = accessors[sortKey];
    if (!accessor) return rows;
    const withValues = rows.map(row => ({ row, value: accessor(row) }));
    withValues.sort((a, b) => compareValues(a.value, b.value));
    if (sortDir === 'desc') withValues.reverse();
    return withValues.map(x => x.row);
  }, [rows, accessors, sortKey, sortDir]);

  return { sorted, sortKey, sortDir, toggleSort };
}
