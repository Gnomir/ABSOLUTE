<?php

declare(strict_types=1);

namespace Aqoe\Sdk;

class AqoeException extends \RuntimeException
{
    public function __construct(public readonly int $status)
    {
        parent::__construct("aqoe: HTTP {$status}");
    }
}

readonly class ComputeResult
{
    public function __construct(
        public float  $probability,
        public string $engine,
        public float  $computationMs,
    ) {}
}

readonly class ScreenResult
{
    public function __construct(public int $hits) {}
}

readonly class CreditsResult
{
    public function __construct(public float $balance) {}
}

readonly class BenchmarkResult
{
    public function __construct(public float $throughputOpsSec) {}
}

readonly class DevKeyResult
{
    public function __construct(
        public string $keyId,
        public string $key,
    ) {}
}

readonly class CiteResult
{
    public function __construct(
        public string $apa,
        public string $bibtex,
    ) {}
}

class AqoeClient
{
    public const VERSION       = '1.0.0';
    private const API_ENDPOINT = '/api/v1';

    /** @var callable(string, string, array<string,string>, string): array{int, string} */
    private $httpFn;

    public function __construct(
        private readonly string $baseUrl = 'http://localhost:8000',
        private readonly string $apiKey  = '',
        ?callable $http = null,
    ) {
        $this->httpFn = $http ?? $this->defaultHttp(...);
    }

    /** @return array{int, string} */
    private function defaultHttp(string $method, string $url, array $headers, string $body): array
    {
        if (!extension_loaded('curl')) {
            return [0, ''];
        }
        $ch = curl_init($url);
        $headerList = array_map(
            static fn(string $k, string $v): string => "{$k}: {$v}",
            array_keys($headers),
            array_values($headers),
        );
        curl_setopt_array($ch, [
            CURLOPT_CUSTOMREQUEST  => $method,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HTTPHEADER     => $headerList,
            CURLOPT_TIMEOUT        => 30,
        ]);
        if ($body !== '') {
            curl_setopt($ch, CURLOPT_POSTFIELDS, $body);
        }
        $response = curl_exec($ch);
        $status   = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($response === false) {
            return [0, ''];
        }
        return [$status, (string) $response];
    }

    /** @return array<string, string> */
    private function authHeaders(): array
    {
        $headers = ['Content-Type' => 'application/json'];
        if (str_starts_with($this->apiKey, 'aqoe_')) {
            $headers['Authorization'] = "Bearer {$this->apiKey}";
        } else {
            $headers['X-License-Key'] = $this->apiKey;
        }
        return $headers;
    }

    /** @return array{int, string} */
    private function request(string $method, string $path, string $body = ''): array
    {
        try {
            return ($this->httpFn)($method, $this->baseUrl . self::API_ENDPOINT . $path, $this->authHeaders(), $body);
        } catch (\Throwable) {
            return [0, ''];
        }
    }

    private function getNum(string $json, string $key): float
    {
        $escaped = preg_quote($key, '/');
        if (preg_match("/\"{$escaped}\":\\s*([0-9.eE+\\-]+)/", $json, $m)) {
            return (float) $m[1];
        }
        return 0.0;
    }

    private function getStr(string $json, string $key): string
    {
        $escaped = preg_quote($key, '/');
        if (preg_match("/\"{$escaped}\":\\s*\"([^\"]*)\"/", $json, $m)) {
            return $m[1];
        }
        return '';
    }

    private function getInt(string $json, string $key): int
    {
        $escaped = preg_quote($key, '/');
        if (preg_match("/\"{$escaped}\":\\s*(\\d+)/", $json, $m)) {
            return (int) $m[1];
        }
        return 0;
    }

    public function compute(int $qubits, float $target = 1.0): ComputeResult
    {
        $body = (string) json_encode(['qubits' => $qubits, 'target' => $target]);
        [$status, $resp] = $this->request('POST', '/optimize', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return new ComputeResult(
            $this->getNum($resp, 'probability'),
            $this->getStr($resp, 'engine'),
            $this->getNum($resp, 'computation_ms'),
        );
    }

    /** @param string[] $compounds */
    public function screen(array $compounds, string $targetProtein, int $topHits = 10): ScreenResult
    {
        if (empty($compounds)) {
            throw new \InvalidArgumentException('compounds must not be empty');
        }
        $body = (string) json_encode([
            'compounds'      => $compounds,
            'target_protein' => $targetProtein,
            'top_hits'       => $topHits,
        ]);
        [$status, $resp] = $this->request('POST', '/pharma/screen', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return new ScreenResult($this->getInt($resp, 'hits'));
    }

    public function admet(string $smiles): array
    {
        if ($smiles === '') {
            throw new \InvalidArgumentException('smiles must not be empty');
        }
        [$status] = $this->request('POST', '/pharma/admet', (string) json_encode(['smiles' => $smiles]));
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function optimize(string $problemJson, string $module = 'logistics'): array
    {
        $body = "{\"problem\":{$problemJson},\"module\":\"{$module}\"}";
        [$status] = $this->request('POST', '/optimize', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function health(): void
    {
        try {
            [$status] = ($this->httpFn)('GET', $this->baseUrl . '/health', $this->authHeaders(), '');
        } catch (\Throwable) {
            $status = 0;
        }
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
    }

    public function credits(): CreditsResult
    {
        [$status, $resp] = $this->request('GET', '/credits');
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return new CreditsResult($this->getNum($resp, 'balance'));
    }

    public function benchmark(): BenchmarkResult
    {
        [$status, $resp] = $this->request('GET', '/benchmark');
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return new BenchmarkResult($this->getNum($resp, 'throughput_ops_sec'));
    }

    public function developerCreateKey(
        string $name,
        string $tier        = 'starter',
        string $environment = 'live',
    ): DevKeyResult {
        $body = (string) json_encode(['name' => $name, 'tier' => $tier, 'environment' => $environment]);
        [$status, $resp] = $this->request('POST', '/developer/keys', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return new DevKeyResult($this->getStr($resp, 'key_id'), $this->getStr($resp, 'key'));
    }

    public function developerListKeys(): array
    {
        [$status] = $this->request('GET', '/developer/keys');
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function developerRevokeKey(string $keyId): void
    {
        try {
            [$status] = ($this->httpFn)('DELETE', $this->baseUrl . self::API_ENDPOINT . "/developer/keys/{$keyId}", $this->authHeaders(), '');
        } catch (\Throwable) {
            $status = 0;
        }
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
    }

    public function developerKeyUsage(string $keyId): array
    {
        [$status] = $this->request('GET', "/developer/keys/{$keyId}/usage");
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function developerTiers(): array
    {
        [$status] = $this->request('GET', '/developer/tiers');
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function developerWebhookStats(): array
    {
        [$status] = $this->request('GET', '/developer/webhooks/stats');
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function developerWebhookEvents(int $limit = 50): array
    {
        [$status] = $this->request('GET', "/developer/webhooks/events?limit={$limit}");
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [];
    }

    public function certify(int $paramBudget, string $taskType = 'nlp', string $target = 'balanced'): array
    {
        if ($paramBudget < 1000) {
            throw new \InvalidArgumentException('param_budget must be >= 1000');
        }
        $body = (string) json_encode([
            'param_budget'        => $paramBudget,
            'task_type'           => $taskType,
            'target'              => $target,
            'eu_ai_act_compliance' => true,
        ]);
        [$status, $resp] = $this->request('POST', '/synergy/certified-nas', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        return [
            'status'           => $this->getStr($resp, 'status'),
            'pipeline_time_ms' => $this->getNum($resp, 'pipeline_time_ms'),
            'engine'           => $this->getStr($resp, 'engine'),
        ];
    }

    public function cite(): CiteResult
    {
        $apa    = 'Mironov, M. V. (2026). A.B.S.O.L.U.T.E.: Analytical Binary System for Optimized Log-Scalar Unified Transcendental Execution. RealityForge.';
        $bibtex = "@software{mironov2026absolute,\n  author={Mironov, Mykhailo Viktorovych},\n  title={{A.B.S.O.L.U.T.E.}},\n  year={2026}\n}";
        return new CiteResult($apa, $bibtex);
    }
}
