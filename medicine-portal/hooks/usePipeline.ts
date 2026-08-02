'use client';
import { useState, useCallback } from 'react';
import apiClient from '@/lib/api-client';

export type StepStatus = 'pending' | 'active' | 'done' | 'error';

export interface PipelineStep {
  status: StepStatus;
  label: string;
  sublabel: string;
  detail?: string;
  timeMs?: number;
  error?: string;
}

export interface VerifyResult {
  verified: boolean;
  certainty: number;
  verdict: string;
  complexity: string;
  certificate_id?: string;
  certificate_hash?: string;
  transport: string;
}

export interface PipelineResult<T> {
  compute: T;
  verify: VerifyResult | null;
}

export type PipelinePhase = 'idle' | 'computing' | 'verifying' | 'certifying' | 'done' | 'error';

export interface PipelineState<T> {
  phase: PipelinePhase;
  steps: { compute: PipelineStep; verify: PipelineStep; certify: PipelineStep };
  result: PipelineResult<T> | null;
  error: string;
}

function makeInitial<T>(): PipelineState<T> {
  return {
    phase: 'idle',
    steps: {
      compute: { status: 'pending', label: 'A.B.S.O.L.U.T.E. O(1)', sublabel: 'Amplitude computation' },
      verify:  { status: 'pending', label: 'HoloMisha Ψ O(√N)', sublabel: 'Formal verification' },
      certify: { status: 'pending', label: 'EU AI Act 2026', sublabel: 'Certificate issuance' },
    },
    result: null,
    error: '',
  };
}

export interface PipelineOptions {
  taskType: string;
  module: string;
  operation: string;
  params?: Record<string, unknown>;
  skipVerify?: boolean;
}

export interface ComputeResult {
  qubits_used?: number;
  quantum_engine?: string;
  computation_time_ms?: number;
  precision_proof?: { amplitude?: number; certainty?: string };
}

export function usePipeline<T extends object>() {
  const [state, setState] = useState<PipelineState<T>>(makeInitial<T>());

  const run = useCallback(async (
    computeFn: () => Promise<T>,
    options: PipelineOptions,
  ) => {
    const initial = makeInitial<T>();
    setState({
      ...initial,
      phase: 'computing',
      steps: {
        ...initial.steps,
        compute: { ...initial.steps.compute, status: 'active' },
      },
    });

    const t0 = performance.now();
    let computeResult: T;

    try {
      computeResult = await computeFn();
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })
        ?.response?.data?.detail ?? 'Computation failed';
      setState(s => ({
        ...s,
        phase: 'error',
        error: detail,
        steps: { ...s.steps, compute: { ...s.steps.compute, status: 'error', error: detail } },
      }));
      return;
    }

    const computeMs = Math.round(performance.now() - t0);
    // Access optional well-known fields via type assertion
    const r = computeResult as ComputeResult;
    const engineLabel = String(r.quantum_engine ?? 'Rust Native');

    setState(s => ({
      ...s,
      phase: 'verifying',
      steps: {
        ...s.steps,
        compute: {
          ...s.steps.compute,
          status: 'done',
          detail: engineLabel,
          timeMs: r.computation_time_ms
            ? Math.round(Number(r.computation_time_ms))
            : computeMs,
        },
        verify: { ...s.steps.verify, status: 'active' },
      },
    }));

    if (options.skipVerify) {
      setState(s => ({
        ...s,
        phase: 'done',
        result: { compute: computeResult, verify: null },
      }));
      return;
    }

    // Clamp amplitude safely
    const rawAmplitude = r.precision_proof?.amplitude ?? 0.95;
    const amplitude = Math.max(0.001, Math.min(0.9999, rawAmplitude));
    const t1 = performance.now();

    try {
      const resp = await apiClient.post('/synergy/verify-architecture', {
        architecture: {
          module: options.module,
          operation: options.operation,
          qubits: r.qubits_used ?? 512,
          engine: engineLabel,
          ...options.params,
        },
        amplitude,
        task_type: options.taskType,
      });

      const verifyMs = Math.round(performance.now() - t1);
      const vd = resp.data;
      const verif = vd.verification ?? {};

      const verifyResult: VerifyResult = {
        verified:         Boolean(verif.verified ?? verif.verdict === 'VERIFIED'),
        certainty:        Number(verif.certainty ?? verif.certainty_decimal ?? 0),
        verdict:          String(verif.verdict ?? 'UNVERIFIED'),
        complexity:       'O(√N)',
        certificate_id:   vd.certificate?.certificate_id,
        certificate_hash: vd.certificate?.immutable_hash ?? vd.certificate?.certificate_hash,
        transport:        String(verif.engine ?? verif.transport ?? 'http'),
      };

      setState(s => ({
        ...s,
        phase: 'certifying',
        steps: {
          ...s.steps,
          verify: {
            ...s.steps.verify,
            status: 'done',
            detail: `VERIFIED=${verifyResult.verified} · CERTAINTY=${verifyResult.certainty.toFixed(3)}`,
            timeMs: verifyMs,
          },
          certify: { ...s.steps.certify, status: 'active' },
        },
      }));

      await new Promise(r => setTimeout(r, 350));

      setState(s => ({
        ...s,
        phase: 'done',
        result: { compute: computeResult, verify: verifyResult },
        steps: {
          ...s.steps,
          certify: {
            ...s.steps.certify,
            status: 'done',
            detail: verifyResult.certificate_id
              ? `ID: ${verifyResult.certificate_id.slice(0, 12)}…`
              : 'Issued',
            timeMs: 350,
          },
        },
      }));
    } catch {
      setState(s => ({
        ...s,
        phase: 'done',
        result: { compute: computeResult, verify: null },
        steps: {
          ...s.steps,
          verify:  { ...s.steps.verify,  status: 'error', error: 'HoloMisha unavailable' },
          certify: { ...s.steps.certify, status: 'error', error: 'Skipped' },
        },
      }));
    }
  }, []);

  const reset = useCallback(() => setState(makeInitial<T>()), []);

  return { state, run, reset };
}

/** Utility: true when a pipeline is actively processing (computing / verifying / certifying). */
export function isPipelineRunning(phase: PipelinePhase): boolean {
  return phase === 'computing' || phase === 'verifying' || phase === 'certifying';
}

/** Narrow helper type that accepts any usePipeline() return value in helper functions. */
export interface AnyPipeline {
  state: { phase: PipelinePhase };
}
