import { HttpTransport } from './http.js';

/**
 * EU AI Act Article 9 assessment/certification (Etap 1-3) plus the
 * Pre-Compliance Dry Run Toolkit (Etap 6) — self-audit dry-run checks
 * for pharma/biotech/MedTech clients. Assistive tooling only. Mirrors
 * api/routes/compliance.py 1:1 (added 2026-08-23 — see audit/findings/K.md K-87).
 */
export class ComplianceModule {
    constructor(private readonly _http: HttpTransport) {}

    // ── Etap 1-3: Article 9 assessment/certification ───────────────────────────

    async assess(params: {
        systemId: string;
        domain: string;
        qubits?: number;
        hasLogging?: boolean;
        hasHumanOversight?: boolean;
        energyKwh?: number;
        description?: string;
    }): Promise<Record<string, unknown>> {
        const body: Record<string, unknown> = {
            system_id: params.systemId,
            domain: params.domain,
            qubits: params.qubits ?? 1023,
            has_logging: params.hasLogging ?? true,
            has_human_oversight: params.hasHumanOversight ?? true,
            energy_kwh: params.energyKwh ?? 0.0001,
        };
        if (params.description) body['description'] = params.description;
        return this._http.post('/compliance/article9/assess', body);
    }

    async report(assessmentId: string): Promise<Record<string, unknown>> {
        return this._http.get(`/compliance/article9/report/${assessmentId}`);
    }

    async gapAnalysis(assessmentId: string): Promise<Record<string, unknown>> {
        return this._http.get(`/compliance/article9/gap-analysis/${assessmentId}`);
    }

    async certify(params: {
        systemId: string;
        assessmentId: string;
        includeEvidencePackage?: boolean;
        includeAiComponents?: boolean;
        includeDeclarationTemplate?: boolean;
    }): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/article9/certify', {
            system_id: params.systemId,
            assessment_id: params.assessmentId,
            include_evidence_package: params.includeEvidencePackage ?? false,
            include_ai_components: params.includeAiComponents ?? false,
            include_declaration_template: params.includeDeclarationTemplate ?? false,
        });
    }

    async fullPackage(params: {
        systemId: string;
        domain: string;
        qubits?: number;
        hasLogging?: boolean;
        hasHumanOversight?: boolean;
        energyKwh?: number;
        description?: string;
        includeAiComponents?: boolean;
    }): Promise<Record<string, unknown>> {
        const body: Record<string, unknown> = {
            system_id: params.systemId,
            domain: params.domain,
            qubits: params.qubits ?? 1023,
            has_logging: params.hasLogging ?? true,
            has_human_oversight: params.hasHumanOversight ?? true,
            energy_kwh: params.energyKwh ?? 0.0001,
            include_ai_components: params.includeAiComponents ?? false,
        };
        if (params.description) body['description'] = params.description;
        return this._http.post('/compliance/article9/full-package', body);
    }

    async standards(): Promise<Record<string, unknown>> {
        return this._http.get('/compliance/standards');
    }

    async domains(): Promise<Record<string, unknown>> {
        return this._http.get('/compliance/domains');
    }

    // ── Etap 6: Pre-Compliance Dry Run Toolkit ──────────────────────────────────

    async pipelineDriftScan(params: {
        sourceCode: string;
        filename?: string;
        hitVariableNames?: string[];
    }): Promise<Record<string, unknown>> {
        const body: Record<string, unknown> = {
            source_code: params.sourceCode,
            filename: params.filename ?? 'client_pipeline',
        };
        if (params.hitVariableNames) body['hit_variable_names'] = params.hitVariableNames;
        return this._http.post('/compliance/pipeline-drift/scan', body);
    }

    async dataProvenanceCheck(params: {
        datasetId: string;
        domain: string;
        designChoices?: string;
        collectionOriginAndPurpose?: string;
        preparationOperations?: string;
        dataAssumptions?: string;
        availabilityQuantitySuitability?: string;
        biasExamination?: string;
        biasMitigationMeasures?: string;
        dataGapsAndSolutions?: string;
        qualityAttestation?: boolean;
        contextCharacteristics?: boolean;
    }): Promise<Record<string, unknown>> {
        const body: Record<string, unknown> = {
            dataset_id: params.datasetId,
            domain: params.domain,
        };
        const map: [keyof typeof params, string][] = [
            ['designChoices', 'design_choices'],
            ['collectionOriginAndPurpose', 'collection_origin_and_purpose'],
            ['preparationOperations', 'preparation_operations'],
            ['dataAssumptions', 'data_assumptions'],
            ['availabilityQuantitySuitability', 'availability_quantity_suitability'],
            ['biasExamination', 'bias_examination'],
            ['biasMitigationMeasures', 'bias_mitigation_measures'],
            ['dataGapsAndSolutions', 'data_gaps_and_solutions'],
            ['qualityAttestation', 'quality_attestation'],
            ['contextCharacteristics', 'context_characteristics'],
        ];
        for (const [k, snake] of map) {
            const v = params[k];
            if (v !== undefined) body[snake] = v;
        }
        return this._http.post('/compliance/data-provenance/check', body);
    }

    async humanOversightCheck(params: {
        systemId: string;
        domain: string;
        involvesBiometricIdentification?: boolean;
        monitoringAndAnomalyDetection?: string;
        automationBiasAwareness?: string;
        outputInterpretationCapability?: string;
        overrideMechanism?: string;
        stopMechanism?: string;
        twoPersonBiometricVerification?: string;
    }): Promise<Record<string, unknown>> {
        const body: Record<string, unknown> = {
            system_id: params.systemId,
            domain: params.domain,
            involves_biometric_identification: params.involvesBiometricIdentification ?? false,
        };
        const map: [keyof typeof params, string][] = [
            ['monitoringAndAnomalyDetection', 'monitoring_and_anomaly_detection'],
            ['automationBiasAwareness', 'automation_bias_awareness'],
            ['outputInterpretationCapability', 'output_interpretation_capability'],
            ['overrideMechanism', 'override_mechanism'],
            ['stopMechanism', 'stop_mechanism'],
            ['twoPersonBiometricVerification', 'two_person_biometric_verification'],
        ];
        for (const [k, snake] of map) {
            const v = params[k];
            if (v !== undefined) body[snake] = v;
        }
        return this._http.post('/compliance/human-oversight/check', body);
    }

    async dataBiasCheck(datasetId: string, smiles: string[]): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/data-bias/check', { dataset_id: datasetId, smiles });
    }

    async uncertaintyQuantificationCheck(smiles: string, model: string): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/uncertainty-quantification/check', { smiles, model });
    }

    async auditTrailCheck(sampleRecords: Record<string, unknown>[]): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/audit-trail/check', { sample_records: sampleRecords });
    }

    async genomicSanitizerCheck(text: string): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/genomic-sanitizer/check', { text });
    }

    async representationRobustnessCheck(params: {
        smiles: string;
        model: string;
        nVariants?: number;
    }): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/representation-robustness/check', {
            smiles: params.smiles,
            model: params.model,
            n_variants: params.nVariants ?? 10,
        });
    }

    async featureAttributionCheck(params: {
        smiles: string;
        model: string;
        topK?: number;
    }): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/feature-attribution/check', {
            smiles: params.smiles,
            model: params.model,
            top_k: params.topK ?? 10,
        });
    }

    async engineConsensusCheck(nQubits: number): Promise<Record<string, unknown>> {
        return this._http.post('/compliance/engine-consensus/check', { n_qubits: nQubits });
    }
}
