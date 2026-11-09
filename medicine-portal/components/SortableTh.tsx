'use client';
import type { CSSProperties } from 'react';
import type { SortDirection } from '@/hooks/useTableSort';

interface SortableThProps {
  label: string;
  sortKey: string;
  activeKey: string | null;
  dir: SortDirection;
  onSort: (key: string) => void;
  style?: CSSProperties;
}

/**
 * A clickable <th> with a sort-direction arrow -- the one shared header
 * cell every results table on /discover, /screen, /unified, /library,
 * /prefilter, /genomics etc. now renders instead of a plain <th>{label}</th>.
 * See hooks/useTableSort.ts for the sort-state/comparison logic this pairs with.
 */
export default function SortableTh({ label, sortKey, activeKey, dir, onSort, style }: SortableThProps) {
  const active = activeKey === sortKey;
  return (
    <th
      onClick={() => onSort(sortKey)}
      title="Клік для сортування"
      style={{
        ...style,
        cursor: 'pointer',
        userSelect: 'none',
        whiteSpace: 'nowrap',
        color: active ? 'var(--text-primary)' : style?.color,
      }}
    >
      {label}
      <span style={{ marginLeft: '0.3rem', opacity: active ? 1 : 0.25, fontSize: '0.65em' }}>
        {active ? (dir === 'asc' ? '▲' : '▼') : '▲▼'}
      </span>
    </th>
  );
}
