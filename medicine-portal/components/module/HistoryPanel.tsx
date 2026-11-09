'use client';
import React, { useState } from 'react';
import { Clock, Star, Trash2, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import { format } from 'date-fns';
import type { HistoryItem } from '@/hooks/useHistory';
import { useHistory } from '@/hooks/useHistory';

interface Props {
  module: string;
  /** tailwind color name prefix: 'emerald' | 'amber' | 'blue' | 'indigo' | 'red' | 'violet' */
  accentColor: string;
  onSelect?: (item: HistoryItem) => void;
}

// Static accent maps — avoids dynamic class generation that Tailwind purges
const ACCENT_STAR: Record<string, string> = {
  emerald: 'text-emerald-400',
  amber:   'text-amber-400',
  blue:    'text-blue-400',
  indigo:  'text-indigo-400',
  red:     'text-red-400',
  violet:  'text-violet-400',
};
const ACCENT_HOVER: Record<string, string> = {
  emerald: 'hover:bg-emerald-500/10',
  amber:   'hover:bg-amber-500/10',
  blue:    'hover:bg-blue-500/10',
  indigo:  'hover:bg-indigo-500/10',
  red:     'hover:bg-red-500/10',
  violet:  'hover:bg-violet-500/10',
};
const ACCENT_BADGE: Record<string, string> = {
  emerald: 'bg-emerald-500/20 text-emerald-300',
  amber:   'bg-amber-500/20 text-amber-300',
  blue:    'bg-blue-500/20 text-blue-300',
  indigo:  'bg-indigo-500/20 text-indigo-300',
  red:     'bg-red-500/20 text-red-300',
  violet:  'bg-violet-500/20 text-violet-300',
};
const ACCENT_TOGGLE: Record<string, string> = {
  emerald: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
  amber:   'bg-amber-500/20 text-amber-300 border-amber-500/40',
  blue:    'bg-blue-500/20 text-blue-300 border-blue-500/40',
  indigo:  'bg-indigo-500/20 text-indigo-300 border-indigo-500/40',
  red:     'bg-red-500/20 text-red-300 border-red-500/40',
  violet:  'bg-violet-500/20 text-violet-300 border-violet-500/40',
};

function SkeletonRow() {
  return (
    <div className="flex items-center gap-3 px-3 py-2.5 animate-pulse">
      <div className="w-4 h-4 rounded bg-gray-700 flex-shrink-0" />
      <div className="flex-1 space-y-1.5">
        <div className="h-3 rounded bg-gray-700 w-2/3" />
        <div className="h-2.5 rounded bg-gray-800 w-1/3" />
      </div>
      <div className="w-12 h-4 rounded bg-gray-700" />
    </div>
  );
}

export function HistoryPanel({ module, accentColor, onSelect }: Props) {
  const [open, setOpen] = useState(true);
  const [starredOnly, setStarredOnly] = useState(false);

  const { items, loading, summary, fetchHistory, remove, toggleStar } = useHistory(module);

  const starClass  = ACCENT_STAR[accentColor]  ?? 'text-gray-400';
  const hoverClass = ACCENT_HOVER[accentColor] ?? 'hover:bg-gray-700/40';
  const badgeClass = ACCENT_BADGE[accentColor] ?? 'bg-gray-700 text-gray-300';
  const toggleClass = ACCENT_TOGGLE[accentColor] ?? 'bg-gray-700 text-gray-300 border-gray-600';

  function handleStarredToggle() {
    const next = !starredOnly;
    setStarredOnly(next);
    fetchHistory(next);
  }

  function handleRefresh() {
    fetchHistory(starredOnly);
  }

  function handleDelete(e: React.MouseEvent, id: string) {
    e.stopPropagation();
    remove(id);
  }

  function handleStar(e: React.MouseEvent, id: string) {
    e.stopPropagation();
    toggleStar(id);
  }

  return (
    <div className="bg-gray-900/50 border border-gray-700 rounded-xl overflow-hidden">
      {/* Header */}
      <div className="flex items-center gap-2 px-3 py-2.5 border-b border-gray-700">
        <Clock className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
        <span className="text-xs font-semibold text-gray-300 flex-1">Історія</span>

        {summary && (
          <span className="text-[10px] text-gray-500">
            всього {summary.total} · перевірено {summary.verified}
          </span>
        )}

        {/* Starred filter toggle */}
        <button
          onClick={handleStarredToggle}
          className={`flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium border transition-colors ${
            starredOnly
              ? toggleClass
              : 'bg-transparent text-gray-500 border-gray-700 hover:text-gray-300'
          }`}
        >
          <Star className="w-3 h-3" />
          Обрані
        </button>

        {/* Refresh */}
        <button
          onClick={handleRefresh}
          className="p-1 rounded text-gray-500 hover:text-gray-300 transition-colors"
          title="Оновити історію"
        >
          <RefreshCw className="w-3.5 h-3.5" />
        </button>

        {/* Collapse toggle */}
        <button
          onClick={() => setOpen(o => !o)}
          className="p-1 rounded text-gray-500 hover:text-gray-300 transition-colors"
        >
          {open ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
      </div>

      {/* Body */}
      {open && (
        <div className="max-h-72 overflow-y-auto">
          {loading ? (
            <>
              <SkeletonRow />
              <SkeletonRow />
              <SkeletonRow />
            </>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 gap-2 text-center px-4">
              <Clock className="w-6 h-6 text-gray-600" />
              <p className="text-xs text-gray-500">Ще немає обчислень</p>
              <p className="text-[10px] text-gray-600">
                Запустіть обчислення вище — результати з'являться тут.
              </p>
            </div>
          ) : (
            <ul>
              {items.map(item => (
                <li
                  key={item.id}
                  className={`group flex items-center gap-2.5 px-3 py-2 border-b border-gray-800 last:border-0 cursor-pointer transition-colors ${hoverClass}`}
                  onClick={() => onSelect?.(item)}
                >
                  {/* Star button */}
                  <button
                    onClick={e => handleStar(e, item.id)}
                    className={`flex-shrink-0 transition-colors ${
                      item.starred ? starClass : 'text-gray-600 hover:text-gray-400'
                    }`}
                    title={item.starred ? 'Прибрати з обраних' : 'Додати в обрані'}
                  >
                    <Star
                      className="w-3.5 h-3.5"
                      fill={item.starred ? 'currentColor' : 'none'}
                    />
                  </button>

                  {/* Main content */}
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-gray-200 font-medium truncate">
                      {item.label ?? item.operation}
                    </p>
                    <div className="flex items-center gap-1.5 mt-0.5">
                      <span className="text-[10px] text-gray-500">
                        {format(new Date(item.created_at), 'dd MMM HH:mm')}
                      </span>
                      {item.verified && (
                        <span className="text-[9px] text-emerald-400 font-semibold">✓ ПЕРЕВІРЕНО</span>
                      )}
                    </div>
                  </div>

                  {/* Engine badge */}
                  {item.engine && (
                    <span className={`flex-shrink-0 text-[9px] font-mono px-1.5 py-0.5 rounded ${badgeClass}`}>
                      {item.engine.replace('OmegaNativeEngine', 'Rust').replace('WASMBridgeEngine', 'WASM')}
                    </span>
                  )}

                  {/* Amplitude */}
                  {item.amplitude !== null && (
                    <span className="flex-shrink-0 text-[10px] font-mono text-gray-400 w-10 text-right">
                      {item.amplitude.toFixed(3)}
                    </span>
                  )}

                  {/* Delete button — visible on hover */}
                  <button
                    onClick={e => handleDelete(e, item.id)}
                    className="flex-shrink-0 p-0.5 rounded text-gray-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all"
                    title="Видалити"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
