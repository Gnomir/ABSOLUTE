<?php

declare(strict_types=1);

namespace Aqoe\Sdk\Tests;

use Aqoe\Sdk\{AqoeClient, AqoeException};
use PHPUnit\Framework\TestCase;

class AqoeClientTest extends TestCase
{
    /** @var array<array{int, string}> */
    private array  $mockQueue  = [];
    private string $lastMethod = '';
    private string $lastUrl    = '';
    private string $lastAuth   = '';
    private string $lastBody   = '';

    /** @return array{int, string} */
    private function mockHttp(string $method, string $url, array $headers, string $body): array
    {
        $this->lastMethod = $method;
        $this->lastUrl    = $url;
        $this->lastAuth   = $headers['Authorization'] ?? $headers['X-License-Key'] ?? '';
        $this->lastBody   = $body;
        return empty($this->mockQueue) ? [200, '{}'] : array_shift($this->mockQueue);
    }

    protected function setUp(): void
    {
        $this->mockQueue  = [];
        $this->lastMethod = '';
        $this->lastUrl    = '';
        $this->lastAuth   = '';
        $this->lastBody   = '';
    }

    private function push(int $status, string $body): void
    {
        $this->mockQueue[] = [$status, $body];
    }

    private function client(string $key = 'aqoe_test_key'): AqoeClient
    {
        return new AqoeClient('http://localhost:8000', $key, $this->mockHttp(...));
    }

    public function testVersion(): void
    {
        self::assertSame('1.0.0', AqoeClient::VERSION);
    }

    public function testAuthBearer(): void
    {
        $this->push(200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.2}');
        $this->client()->compute(1000);
        self::assertSame('Bearer aqoe_test_key', $this->lastAuth);
    }

    public function testAuthXLicenseKey(): void
    {
        $this->push(200, '{"probability":0.5,"engine":"wasm","computation_ms":2.0}');
        $this->client('legacy_key')->compute(100);
        self::assertSame('legacy_key', $this->lastAuth);
    }

    public function testComputeResult(): void
    {
        $this->push(200, '{"probability":0.9375,"engine":"rust_native","computation_ms":1.5}');
        $r = $this->client()->compute(1000);
        self::assertEqualsWithDelta(0.9375, $r->probability, 1e-5);
        self::assertSame('rust_native', $r->engine);
        self::assertEqualsWithDelta(1.5, $r->computationMs, 1e-5);
    }

    public function testComputeError(): void
    {
        $this->push(402, '');
        $this->expectException(AqoeException::class);
        $this->client()->compute(100);
    }

    public function testComputeErrorStatus(): void
    {
        $this->push(402, '');
        try {
            $this->client()->compute(100);
        } catch (AqoeException $e) {
            self::assertSame(402, $e->status);
        }
    }

    public function testComputeUrl(): void
    {
        $this->push(200, '{"probability":0.5,"engine":"wasm","computation_ms":0.8}');
        $this->client()->compute(500);
        self::assertStringContainsString('/api/v1/optimize', $this->lastUrl);
        self::assertSame('POST', $this->lastMethod);
    }

    public function testScreenResult(): void
    {
        // 2026-08-22 fix: this mock used to fake "hits" as a bare integer
        // ('{"hits":5}') and never checked which URL was actually called --
        // both hid real bugs: screen() called /pharma/screen (needs full
        // Compound objects, always 422s on plain SMILES, confirmed live)
        // instead of /pharma/screen-smiles, and "hits" is really an array
        // of compound objects, not a count.
        $this->push(200, '{"hits":['
            . '{"id":"c0","smiles":"CC","candidate_score":0.58,"pains_alert":{"type":"NONE","count":0}},'
            . '{"id":"c1","smiles":"CCO","candidate_score":0.31,"pains_alert":{"type":"NONE","count":0}}'
            . ']}');
        $r = $this->client()->screen(['CC', 'CCO'], 'EGFR');
        self::assertSame(2, $r->hitCount);
        self::assertStringContainsString('"candidate_score":0.58', $r->hitsJson);
        self::assertSame('POST', $this->lastMethod);
        self::assertStringContainsString('/pharma/screen-smiles', $this->lastUrl);
    }

    public function testScreenEmptyError(): void
    {
        $this->expectException(\InvalidArgumentException::class);
        $this->client()->screen([], 'EGFR');
    }

    public function testAdmetSuccess(): void
    {
        $this->push(200, '{}');
        $this->client()->admet('CC(=O)O');
        // 2026-08-22 fix regression: admet() used to call /pharma/admet
        // (needs a `compounds` list, always 422s, confirmed live) instead
        // of /pharma/admet-smiles.
        self::assertStringContainsString('/pharma/admet-smiles', $this->lastUrl);
    }

    public function testAdmetEmptyError(): void
    {
        $this->expectException(\InvalidArgumentException::class);
        $this->client()->admet('');
    }

    public function testHealthDirectUrl(): void
    {
        $this->push(200, '{}');
        $this->client()->health();
        self::assertSame('http://localhost:8000/health', $this->lastUrl);
    }

    public function testHealthError(): void
    {
        $this->push(503, '');
        $this->expectException(AqoeException::class);
        $this->client()->health();
    }

    public function testCreditsBalance(): void
    {
        $this->push(200, '{"balance":42.5}');
        $r = $this->client()->credits();
        self::assertEqualsWithDelta(42.5, $r->balance, 1e-5);
        self::assertSame('GET', $this->lastMethod);
    }

    public function testBenchmarkThroughput(): void
    {
        $this->push(200, '{"throughput_ops_sec":1234567.0}');
        $r = $this->client()->benchmark();
        self::assertEqualsWithDelta(1234567.0, $r->throughputOpsSec, 1.0);
    }

    public function testDeveloperCreateKey(): void
    {
        $this->push(201, '{"key_id":"kid1","key":"aqoe_live_xyz"}');
        $r = $this->client()->developerCreateKey('my-app');
        self::assertSame('kid1', $r->keyId);
        self::assertSame('aqoe_live_xyz', $r->key);
        self::assertSame('POST', $this->lastMethod);
    }

    public function testDeveloperListKeys(): void
    {
        $this->push(200, '{}');
        $this->client()->developerListKeys();
        self::assertTrue(true);
    }

    public function testDeveloperRevokeKey(): void
    {
        $this->push(204, '');
        $this->client()->developerRevokeKey('kid1');
        self::assertSame('DELETE', $this->lastMethod);
        self::assertStringContainsString('kid1', $this->lastUrl);
    }

    public function testDeveloperWebhookEvents(): void
    {
        $this->push(200, '{}');
        $this->client()->developerWebhookEvents(15);
        self::assertStringContainsString('limit=15', $this->lastUrl);
    }

    public function testCiteStrings(): void
    {
        $r = $this->client()->cite();
        self::assertStringContainsString('Mironov', $r->apa);
        self::assertStringContainsString('mironov2026absolute', $r->bibtex);
    }

    public function testConnectionError(): void
    {
        $bad = new AqoeClient('http://localhost:8000', 'aqoe_key',
            static fn(string $m, string $u, array $h, string $b): array => [0, '']);
        $this->expectException(AqoeException::class);
        $bad->compute(100);
    }

    // ── Compliance ───────────────────────────────────────────────────────────

    public function testComplianceAssessSendsSystemIdAndDomain(): void
    {
        $this->push(200, '{"assessment_id":"a-1"}');
        $r = $this->client()->complianceAssess('sys-1', 'pharma');
        self::assertStringContainsString('/compliance/article9/assess', $this->lastUrl);
        self::assertStringContainsString('"system_id":"sys-1"', $this->lastBody);
        self::assertStringContainsString('"domain":"pharma"', $this->lastBody);
        self::assertStringNotContainsString('description', $this->lastBody);
        self::assertStringContainsString('a-1', $r['rawJson']);
    }

    public function testComplianceReportAndGapAnalysisUseAssessmentId(): void
    {
        $this->push(200, '{"status":"ok"}');
        $this->client()->complianceReport('assess-1');
        self::assertStringContainsString('/compliance/article9/report/assess-1', $this->lastUrl);
        $this->push(200, '{"status":"ok"}');
        $this->client()->complianceGapAnalysis('assess-1');
        self::assertStringContainsString('/compliance/article9/gap-analysis/assess-1', $this->lastUrl);
    }

    public function testComplianceDataProvenanceCheckRequiresDomain(): void
    {
        $this->push(200, '{"status":"ok"}');
        $this->client()->complianceDataProvenanceCheck('ds-1', 'pharma', [
            'design_choices' => 'a real, sufficiently long design rationale',
            'quality_attestation' => true,
        ]);
        self::assertStringContainsString('"dataset_id":"ds-1"', $this->lastBody);
        self::assertStringContainsString('"domain":"pharma"', $this->lastBody);
        self::assertStringContainsString('"quality_attestation":true', $this->lastBody);
        self::assertStringNotContainsString('collection_origin_and_purpose', $this->lastBody);
    }

    public function testComplianceHumanOversightCheckDefaultsBiometricFalse(): void
    {
        $this->push(200, '{"status":"ok"}');
        $this->client()->complianceHumanOversightCheck('sys-1', 'pharma', false, [
            'monitoring_and_anomaly_detection' => 'real-time drift monitor',
        ]);
        self::assertStringContainsString('"involves_biometric_identification":false', $this->lastBody);
        self::assertStringContainsString('"monitoring_and_anomaly_detection":"real-time drift monitor"', $this->lastBody);
    }

    public function testComplianceEngineConsensusCheckSendsNQubits(): void
    {
        $this->push(200, '{"consensus":true}');
        $this->client()->complianceEngineConsensusCheck(53);
        self::assertStringContainsString('/compliance/engine-consensus/check', $this->lastUrl);
        self::assertStringContainsString('"n_qubits":53', $this->lastBody);
    }
}
