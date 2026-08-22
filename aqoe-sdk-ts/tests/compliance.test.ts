import { ComplianceModule } from '../src/compliance.js';
import { HttpTransport } from '../src/http.js';

function makeTransport(responseBody: unknown, status = 200): { transport: HttpTransport; fetch: jest.Mock } {
    const fetch = jest.fn().mockResolvedValue({
        ok: status >= 200 && status < 300,
        status,
        headers: { get: () => null },
        text: async () => JSON.stringify(responseBody),
    });
    return { transport: new HttpTransport({ apiKey: 'aqoe_test', fetch }), fetch };
}

describe('ComplianceModule — assess', () => {
    it('posts system_id/domain to article9/assess', async () => {
        const { transport, fetch } = makeTransport({ assessment_id: 'a-1' });
        const mod = new ComplianceModule(transport);
        await mod.assess({ systemId: 'sys-1', domain: 'pharma' });
        const [url, init] = fetch.mock.calls[0] as [string, RequestInit];
        expect(url).toContain('/compliance/article9/assess');
        const body = JSON.parse(init.body as string);
        expect(body.system_id).toBe('sys-1');
        expect(body.domain).toBe('pharma');
        expect(body.description).toBeUndefined();
    });
});

describe('ComplianceModule — report/gapAnalysis', () => {
    it('GETs by assessment id', async () => {
        const { transport, fetch } = makeTransport({ status: 'ok' });
        const mod = new ComplianceModule(transport);
        await mod.report('assess-1');
        expect((fetch.mock.calls[0] as [string])[0]).toContain('/compliance/article9/report/assess-1');
        await mod.gapAnalysis('assess-1');
        expect((fetch.mock.calls[1] as [string])[0]).toContain('/compliance/article9/gap-analysis/assess-1');
    });
});

describe('ComplianceModule — dataProvenanceCheck', () => {
    it('requires domain and maps camelCase to snake_case', async () => {
        const { transport, fetch } = makeTransport({ status: 'ok' });
        const mod = new ComplianceModule(transport);
        await mod.dataProvenanceCheck({
            datasetId: 'ds-1',
            domain: 'pharma',
            designChoices: 'a real, sufficiently long design rationale',
            qualityAttestation: true,
        });
        const [, init] = fetch.mock.calls[0] as [string, RequestInit];
        const body = JSON.parse(init.body as string);
        expect(body.dataset_id).toBe('ds-1');
        expect(body.domain).toBe('pharma');
        expect(body.design_choices).toBe('a real, sufficiently long design rationale');
        expect(body.quality_attestation).toBe(true);
        expect(body.collection_origin_and_purpose).toBeUndefined();
    });
});

describe('ComplianceModule — humanOversightCheck', () => {
    it('requires domain and defaults biometric flag to false', async () => {
        const { transport, fetch } = makeTransport({ status: 'ok' });
        const mod = new ComplianceModule(transport);
        await mod.humanOversightCheck({
            systemId: 'sys-1',
            domain: 'pharma',
            monitoringAndAnomalyDetection: 'real-time drift monitor',
        });
        const [, init] = fetch.mock.calls[0] as [string, RequestInit];
        const body = JSON.parse(init.body as string);
        expect(body.system_id).toBe('sys-1');
        expect(body.domain).toBe('pharma');
        expect(body.involves_biometric_identification).toBe(false);
        expect(body.monitoring_and_anomaly_detection).toBe('real-time drift monitor');
    });
});

describe('ComplianceModule — engineConsensusCheck', () => {
    it('posts n_qubits', async () => {
        const { transport, fetch } = makeTransport({ consensus: true });
        const mod = new ComplianceModule(transport);
        await mod.engineConsensusCheck(53);
        const [url, init] = fetch.mock.calls[0] as [string, RequestInit];
        expect(url).toContain('/compliance/engine-consensus/check');
        expect(JSON.parse(init.body as string).n_qubits).toBe(53);
    });
});
