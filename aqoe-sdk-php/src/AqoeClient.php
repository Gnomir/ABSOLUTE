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

/**
 * 2026-08-22 fix: hits used to be a bare int via getInt($resp, 'hits') --
 * the real API's "hits" field is a JSON array of compound objects, not a
 * count, so the digit-only regex never matched and every real call
 * silently returned hits=0. This SDK deliberately has no JSON library
 * dependency for response parsing, so rather than hand-roll a fragile
 * per-field object parser, hitCount is computed correctly (top-level
 * object count, not confused by nested fields like pains_alert) and the
 * raw JSON array text is exposed for callers who want individual fields.
 */
readonly class ScreenResult
{
    public function __construct(public int $hitCount, public string $hitsJson) {}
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

    /** Extracts the raw JSON array text for a "key":[...] field, correctly
     *  bracket-matched (handles nested objects/arrays inside each element,
     *  e.g. a hit's own pains_alert sub-object) -- unlike a naive regex,
     *  which cannot safely bound a nested structure. */
    private function getArrayRaw(string $json, string $key): string
    {
        $needle = "\"{$key}\":[";
        $start = strpos($json, $needle);
        if ($start === false) {
            return '[]';
        }
        $arrStart = $start + strlen($needle) - 1;
        $depth = 0;
        $len = strlen($json);
        for ($i = $arrStart; $i < $len; $i++) {
            $c = $json[$i];
            if ($c === '[' || $c === '{') {
                $depth++;
            } elseif ($c === ']' || $c === '}') {
                $depth--;
                if ($depth === 0) {
                    return substr($json, $arrStart, $i - $arrStart + 1);
                }
            }
        }
        return '[]';
    }

    /** Counts top-level objects directly inside a JSON array (depth 1),
     *  ignoring nested objects deeper than that. */
    private function countTopLevelObjects(string $arrayText): int
    {
        $depth = 0;
        $count = 0;
        $len = strlen($arrayText);
        for ($i = 0; $i < $len; $i++) {
            $c = $arrayText[$i];
            if ($c === '{') {
                if ($depth === 1) {
                    $count++;
                }
                $depth++;
            } elseif ($c === '[') {
                $depth++;
            } elseif ($c === ']' || $c === '}') {
                $depth--;
            }
        }
        return $count;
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
        // 2026-08-22 fix: this called POST /pharma/screen (through
        // API_ENDPOINT -> /api/v1/pharma/screen), which requires full
        // Compound objects (id/smiles/molecular_weight/logp/hbd/hba, with
        // molecular_weight having no default) -- sending plain SMILES
        // strings there always failed with HTTP 422 ("Input should be a
        // valid dictionary or object"), confirmed live. The SMILES-native
        // endpoint is /pharma/screen-smiles (api/routes/pharma.py) -- every
        // real call through this SDK failed before this fix, not just
        // returned wrong data.
        [$status, $resp] = $this->request('POST', '/pharma/screen-smiles', $body);
        if ($status === 0 || $status >= 400) {
            throw new AqoeException($status);
        }
        $hitsJson = $this->getArrayRaw($resp, 'hits');
        return new ScreenResult($this->countTopLevelObjects($hitsJson), $hitsJson);
    }

    public function admet(string $smiles): array
    {
        if ($smiles === '') {
            throw new \InvalidArgumentException('smiles must not be empty');
        }
        // 2026-08-22 fix: same class of bug as screen() above -- this
        // called POST /pharma/admet (requires a `compounds` list of full
        // Compound objects, confirmed live: HTTP 422 "Field required:
        // compounds") with a {"smiles": ...} body that endpoint doesn't
        // accept at all. The SMILES-native endpoint is /pharma/admet-smiles.
        [$status] = $this->request('POST', '/pharma/admet-smiles', (string) json_encode(['smiles' => $smiles]));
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
