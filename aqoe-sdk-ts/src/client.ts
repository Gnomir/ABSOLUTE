import { HttpTransport, FetchFn } from './http.js';
import { AqoeResult } from './result.js';
import { DeveloperKeysModule } from './developer.js';
import { ComplianceModule } from './compliance.js';
import { InvalidInputError } from './errors.js';

const DEFAULT_BASE_URL = 'https://api.realityforge.io';

export interface AqoeClientOptions {
    apiKey?: string | null;
    baseUrl?: string;
    timeoutMs?: number;
    fetch?: FetchFn;
}

export class AqoeClient {
    private readonly _http: HttpTransport;
    readonly developer: DeveloperKeysModule;
    readonly compliance: ComplianceModule;

    constructor(opts: AqoeClientOptions = {}) {
        const apiKey = opts.apiKey ?? process.env['AQOE_API_KEY'] ?? null;

        this._http = new HttpTransport({
            apiKey,
            baseUrl:   opts.baseUrl   ?? DEFAULT_BASE_URL,
            timeoutMs: opts.timeoutMs,
            fetch:     opts.fetch,
        });

        this.developer = new DeveloperKeysModule(this._http);
        this.compliance = new ComplianceModule(this._http);
    }

    // ── Core compute ───────────────────────────────────────────────────────────

    async compute(params: {
        qubits: number;
        target?: number;
        module?: string;
    }): Promise<AqoeResult> {
        const body = {
            qubits: params.qubits,
            target: params.target ?? 0.5,
        };
        const data = await this._http.post('/optimize', body);
        return new AqoeResult(data, 'optimize');
    }

    // ── Pharma ─────────────────────────────────────────────────────────────────

    async screen(
        compounds: string[],
        opts: { target?: string; top?: number; lipinski?: boolean } = {},
    ): Promise<AqoeResult> {
        if (!Array.isArray(compounds) || compounds.length === 0) {
            throw new InvalidInputError('compounds must be a non-empty array of SMILES strings');
        }
        const body = {
            compounds,
            target_protein:       opts.target   ?? 'unknown',
            top_hits:             opts.top       ?? 50,
            apply_lipinski_filter: opts.lipinski ?? true,
        };
        const data = await this._http.post('/pharma/screen-smiles', body);
        return new AqoeResult(data, 'pharma/screen');
    }

    async admet(smiles: string): Promise<AqoeResult> {
        if (!smiles?.trim()) {
            throw new InvalidInputError('smiles must be a non-empty string');
        }
        const data = await this._http.post('/pharma/admet-smiles', {
            smiles: smiles.trim(),
            name: 'compound',
        });
        return new AqoeResult(data, 'pharma/admet');
    }

    // ── Optimization ───────────────────────────────────────────────────────────

    async optimize(
        problem: Record<string, unknown>,
        opts: { module?: 'logistics' | 'finance' | 'government' | 'energy' } = {},
    ): Promise<AqoeResult> {
        const pathMap: Record<string, string> = {
            logistics:  '/logistics/route',
            finance:    '/finance/portfolio',
            government: '/government/budget',
            energy:     '/energy/optimize',
        };
        const module = opts.module ?? 'logistics';
        const path = pathMap[module];
        if (!path) throw new InvalidInputError(`Unknown module: ${module}`);
        const data = await this._http.post(path, problem);
        return new AqoeResult(data, `${module}/optimize`);
    }

    // ── EU AI Act certification (INT-06 / D-01) ────────────────────────────────

    async certify(params: {
        paramBudget: number;
        taskType?: 'nlp' | 'vision' | 'multimodal' | 'rl' | 'tabular';
        target?: 'accuracy' | 'efficiency' | 'balanced';
        euAiActCompliance?: boolean;
        latencyMs?: number;
        memoryGb?: number;
        nGpusClassicalRef?: number;
    }): Promise<AqoeResult> {
        if (params.paramBudget < 1_000) {
            throw new InvalidInputError('paramBudget must be ≥ 1000');
        }
        const body: Record<string, unknown> = {
            task_type:            params.taskType          ?? 'nlp',
            param_budget:         params.paramBudget,
            target:               params.target            ?? 'balanced',
            eu_ai_act_compliance: params.euAiActCompliance ?? true,
        };
        if (params.latencyMs != null)         body['latency_ms']           = params.latencyMs;
        if (params.memoryGb != null)          body['memory_gb']            = params.memoryGb;
        if (params.nGpusClassicalRef != null) body['n_gpus_classical_ref'] = params.nGpusClassicalRef;

        const data = await this._http.post('/synergy/certified-nas', body);
        return new AqoeResult(data, 'synergy/certify');
    }

    // ── Dialogue Engine ───────────────────────────────────────────────────────

    async dialogueMessage(tokens: number[]): Promise<Record<string, unknown>> {
        if (!tokens || tokens.length === 0) {
            throw new Error('Tokens array cannot be empty');
        }
        return this._http.post('/dialogue/message', { tokens });
    }

    async dialogueReply(maxNewTokens: number = 50): Promise<Record<string, unknown>> {
        return this._http.post('/dialogue/reply', { max_new_tokens: maxNewTokens });
    }

    // ── System ────────────────────────────────────────────────────────────────

    async health(): Promise<{ status: string; engine: string; version: string; latencyMs: number }> {
        const t0 = Date.now();
        const raw = await this._http.getDirect('/health');
        return {
            status:    (raw.status    ?? 'ok')      as string,
            engine:    (raw.engine    ?? 'unknown')  as string,
            version:   (raw.version   ?? '1.0.0')    as string,
            latencyMs: Date.now() - t0,
        };
    }

    async credits(): Promise<Record<string, unknown>> {
        return this._http.get('/billing/credits/balance');
    }

    async benchmark(): Promise<AqoeResult> {
        const data = await this._http.get('/benchmark/quick');
        return new AqoeResult(data, 'benchmark');
    }
}
