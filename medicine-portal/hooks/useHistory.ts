'use client';
import { useState, useCallback, useEffect } from 'react';
import apiClient from '@/lib/api-client';

export interface HistoryItem {
  id: string;
  module: string;
  operation: string;
  label: string | null;
  amplitude: number | null;
  certainty: number | null;
  engine: string | null;
  qubits: number | null;
  compute_ms: number | null;
  verified: boolean;
  cert_id: string | null;
  starred: boolean;
  created_at: string;
  result_summary: Record<string, unknown>;
}

export interface ModuleSummary {
  module: string;
  total: number;
  verified: number;
  starred: number;
  last_computed_at: string | null;
}

export interface SaveHistoryPayload {
  operation: string;
  label?: string;
  params?: Record<string, unknown>;
  result?: Record<string, unknown>;
  amplitude?: number;
  certainty?: number;
  engine?: string;
  qubits?: number;
  compute_ms?: number;
  verified?: boolean;
  cert_id?: string;
}

export function useHistory(module: string, operations?: string[]) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState<ModuleSummary | null>(null);
  // K-313: real evidence links -- when set, the dashboard's per-tool usage
  // widget can deep-link a scientist to exactly the records behind a
  // displayed count instead of an unfiltered module-wide list.
  const operationsKey = operations && operations.length > 0 ? operations.join(',') : undefined;

  const fetchHistory = useCallback(async (starredOnly = false) => {
    setLoading(true);
    try {
      // BUG FIX (сесія 238): GET /history/{module} has response_model=List[HistoryItem]
      // — FastAPI serializes that as a bare JSON array, not {"items": [...]}. Reading
      // res.data.items on an array is always undefined, so this silently returned []
      // regardless of real data — the КАБІНЕТ activity widget and any History page
      // built on this hook never showed anything, with no visible error.
      const res = await apiClient.get(`/history/${module}`, {
        params: { limit: 30, starred_only: starredOnly, operations: operationsKey },
      });
      setItems((res.data as HistoryItem[]) ?? []);
    } catch {
      // silently fail — history is optional
    } finally {
      setLoading(false);
    }
  }, [module, operationsKey]);

  const fetchSummary = useCallback(async () => {
    try {
      // Same bug as above: GET /history/summary → response_model=List[ModuleSummary],
      // a bare array — not {"modules": [...]}.
      const res = await apiClient.get('/history/summary');
      const all: ModuleSummary[] = (res.data as ModuleSummary[]) ?? [];
      setSummary(all.find(m => m.module === module) ?? null);
    } catch { /* optional */ }
  }, [module]);

  const save = useCallback(async (payload: SaveHistoryPayload): Promise<string | null> => {
    try {
      const res = await apiClient.post(`/history/${module}`, payload);
      const id = res.data.id as string;
      const newItem: HistoryItem = {
        id,
        module,
        operation: payload.operation,
        label: payload.label ?? null,
        amplitude: payload.amplitude ?? null,
        certainty: payload.certainty ?? null,
        engine: payload.engine ?? null,
        qubits: payload.qubits ?? null,
        compute_ms: payload.compute_ms ?? null,
        verified: payload.verified ?? false,
        cert_id: payload.cert_id ?? null,
        starred: false,
        created_at: new Date().toISOString(),
        result_summary: {},
      };
      setItems(prev => [newItem, ...prev.slice(0, 29)]);
      setSummary(prev =>
        prev
          ? { ...prev, total: prev.total + 1, last_computed_at: newItem.created_at }
          : null
      );
      return id;
    } catch {
      return null;
    }
  }, [module]);

  const remove = useCallback(async (id: string) => {
    try {
      await apiClient.delete(`/history/item/${id}`);
      setItems(prev => prev.filter(i => i.id !== id));
      setSummary(prev =>
        prev && prev.total > 0 ? { ...prev, total: prev.total - 1 } : prev
      );
    } catch { /* */ }
  }, []);

  const toggleStar = useCallback(async (id: string) => {
    try {
      const res = await apiClient.patch(`/history/item/${id}/star`);
      const starred = res.data.starred as boolean;
      setItems(prev => prev.map(i => (i.id === id ? { ...i, starred } : i)));
    } catch { /* */ }
  }, []);

  useEffect(() => {
    fetchHistory();
    fetchSummary();
  }, [fetchHistory, fetchSummary]);

  return { items, loading, summary, fetchHistory, save, remove, toggleStar };
}
