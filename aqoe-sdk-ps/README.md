# aqoe-sdk-ps

Official PowerShell SDK for the [AQOE Developer API](https://app.realityforge.io/developer).  
O(1) Analytical Amplitude Amplification — no quantum hardware required.  
Zero external dependencies — pure PowerShell 7, uses only `Invoke-WebRequest`.

## Integration

Copy `AqoeSDK.psm1` into your project and import it:

```powershell
Import-Module .\AqoeSDK.psm1
```

Or dot-source as a standard `.ps1` by renaming the file. Requires **PowerShell 7.0+**.

## Quick start

```powershell
Import-Module .\AqoeSDK.psm1

$client = New-AqoeClient -ApiKey 'aqoe_test_your_key'

# Core compute
$r = Invoke-AqoeCompute -Client $client -Qubits 1024 -Target 0.5
Write-Host "P = $($r.Probability)  engine = $($r.Engine)"
Write-Host (Get-AqoeResultCitation -Result $r)

# Drug screening
$hits = Invoke-AqoeScreen -Client $client -Compounds @('CCO', 'CC(=O)O', 'c1ccccc1') -TargetProtein 'ACE2'

# ADMET
$admet = Invoke-AqoeAdmet -Client $client -Smiles 'CC(=O)Nc1ccc(O)cc1'

# Industry optimization
$route  = Invoke-AqoeOptimize -Client $client -ProblemJson '{"items":500}' -Module 'logistics'
$energy = Invoke-AqoeOptimize -Client $client -ProblemJson '{"grid":10000}' -Module 'energy'

# Health check (no auth)
$health = Get-AqoeHealth -Client $client
```

## Authentication

Keys starting with `aqoe_` send `Authorization: Bearer <key>`.  
All other keys (enterprise/OEM) send `X-License-Key: <key>`.

```powershell
# Bearer (standard developer key)
$c = New-AqoeClient -ApiKey 'aqoe_live_abc123'

# X-License-Key (enterprise key)
$c = New-AqoeClient -ApiKey 'ENTERPRISE-XYZ-789'
```

## Custom HTTP / testing

Inject a scriptblock to replace the default `Invoke-WebRequest`:

```powershell
$mockHttp = {
    param($Method, $Url, $Headers, $Body)
    return @{ Status = 200; Body = '{"probability":0.99,"engine":"rust"}'; RetryAfter = 0 }
}

$c = New-AqoeClient -ApiKey 'test' -BaseUrl 'http://localhost:8080' -HttpHandler $mockHttp
```

The scriptblock receives `($Method, $Url, $Headers, $Body)` and must return a hashtable with keys `Status` (int), `Body` (string), `RetryAfter` (int). Return `Status = 0` to signal a connection error.

## Error handling

All errors derive from `AqoeError` (itself a `System.Exception`):

```powershell
try {
    $r = Invoke-AqoeCompute -Client $client -Qubits 4096
} catch {
    switch ($_.Exception.GetType().Name) {
        'AqoeRateLimitError' {
            Write-Host "Retry in $($_.Exception.RetryAfter)s"
        }
        'AqoeAuthError'       { Write-Host '401 bad key' }
        'AqoeQuotaError'      { Write-Host '402 quota exceeded' }
        'AqoeConnectionError' { Write-Host 'network error' }
        'AqoeInputError'      { Write-Host "bad input: $($_.Exception.Message)" }
        default               { Write-Host "HTTP error: $($_.Exception.Message)" }
    }
}
```

## Developer key management

```powershell
# Create a new key
$key = New-AqoeDeveloperKey -Client $c -Name 'my-app' -Tier 'free' -Environment 'test'
# full_key in $key.RawJson — parse and store immediately

$list  = Get-AqoeDeveloperKeys  -Client $c
$usage = Get-AqoeKeyUsage       -Client $c -KeyId 'k_abc123'
        Remove-AqoeDeveloperKey -Client $c -KeyId 'k_abc123'

$tiers  = Get-AqoeTiers         -Client $c
$stats  = Get-AqoeWebhookStats  -Client $c
$events = Get-AqoeWebhookEvents -Client $c -Limit 20
```

## Modules: `Invoke-AqoeOptimize`

| `-Module` | Endpoint |
|---|---|
| `logistics` (default) | `/api/v1/logistics/route` |
| `finance` | `/api/v1/finance/portfolio` |
| `government` | `/api/v1/government/budget` |
| `energy` | `/api/v1/energy/optimize` |

## Running the tests

```powershell
pwsh -File tests/Test-AqoeSDK.ps1
# 33 passed, 0 failed — 20 tests
```

The test suite uses a mock `$HttpHandler` scriptblock — no real network required.

## Requirements

- PowerShell 7.0+ (`pwsh`)
- No external dependencies

## License

MIT — Author: Mironov Mykhailo Viktorovych  
60 % of all revenue → Come Back Alive Foundation (Ukrainian Armed Forces)
