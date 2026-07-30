export class AqoeResult {
    private readonly _data: Record<string, unknown>;
    readonly endpoint: string;

    constructor(data: Record<string, unknown>, endpoint: string) {
        this._data = data;
        this.endpoint = endpoint;
    }

    get probability(): number {
        return (this._data.probability ?? this._data.amplitude ?? 0) as number;
    }

    get engine(): string {
        return (this._data.engine ?? 'unknown') as string;
    }

    get computationMs(): number {
        return (this._data.computation_ms ?? 0) as number;
    }

    get raw(): Record<string, unknown> {
        return { ...this._data };
    }

    get<T = unknown>(key: string): T {
        return this._data[key] as T;
    }

    toString(): string {
        return `AqoeResult(endpoint=${this.endpoint}, P=${this.probability.toFixed(6)}, engine=${this.engine})`;
    }

    cite(): string {
        return (
            `A.B.S.O.L.U.T.E. AQOE Platform — O(1) Analytical Amplitude Amplification. ` +
            `Mironov M.V. (2026). AQOE Developer API, endpoint: ${this.endpoint}. ` +
            `https://api.realityforge.io`
        );
    }
}
