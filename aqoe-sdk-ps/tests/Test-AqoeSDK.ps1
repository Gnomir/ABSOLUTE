#Requires -Version 7.0
# Test-AqoeSDK.ps1 — AQOE PowerShell SDK test suite
# Run: pwsh -File tests/Test-AqoeSDK.ps1

# Import-Module exports all functions; class type checks use .GetType().Name strings
Import-Module "$PSScriptRoot\..\AqoeSDK.psm1" -Force

# ── Mock infrastructure ───────────────────────────────────────────────────

function New-MockHandler {
    $queue = [System.Collections.Generic.Queue[hashtable]]::new()
    $last  = [hashtable]::Synchronized(@{})

    $handler = {
        param($Method, $Url, $Headers, $Body)
        $last['Method']     = $Method
        $last['Url']        = $Url
        $last['Body']       = $Body
        $last['AuthHdr']    = ''
        $last['LicenseHdr'] = ''
        foreach ($k in $Headers.Keys) {
            if ($k -eq 'Authorization')  { $last['AuthHdr']    = $Headers[$k] }
            if ($k -eq 'X-License-Key') { $last['LicenseHdr'] = $Headers[$k] }
        }
        if ($queue.Count -gt 0) { return $queue.Dequeue() }
        return @{ Status = 200; Body = '{}'; RetryAfter = 0 }
    }.GetNewClosure()

    return [PSCustomObject]@{ Handler = $handler; Queue = $queue; Last = $last }
}

function New-TestClient {
    param([string]$ApiKey, $Mock)
    New-AqoeClient -ApiKey $ApiKey -BaseUrl 'http://mock' -HttpHandler $Mock.Handler
}

function Push-MockResponse {
    param($Mock, [int]$Status, [string]$Body, [int]$RetryAfter = 0)
    $Mock.Queue.Enqueue(@{ Status = $Status; Body = $Body; RetryAfter = $RetryAfter })
}

# ── Test framework ────────────────────────────────────────────────────────

$script:PassCount = 0
$script:FailCount = 0

function Assert-True {
    param([bool]$Cond, [string]$Label)
    if ($Cond) {
        $script:PassCount++
        Write-Host "  OK  $Label"
    } else {
        $script:FailCount++
        Write-Host "  FAIL $Label  [line $((Get-PSCallStack)[1].ScriptLineNumber)]"
    }
}

function Assert-Eq {
    param($A, $B, [string]$Label = "$A == $B")
    if ($A -eq $B) {
        $script:PassCount++
        Write-Host "  OK  $Label"
    } else {
        $script:FailCount++
        Write-Host "  FAIL '$A' != '$B'  [line $((Get-PSCallStack)[1].ScriptLineNumber)]"
    }
}

function Assert-Throws {
    param([string]$TypeName, [scriptblock]$Action)
    try {
        & $Action
        $script:FailCount++
        Write-Host "  FAIL did not throw $TypeName"
    } catch {
        if ($_.Exception.GetType().Name -eq $TypeName) {
            $script:PassCount++
            Write-Host "  OK  throws $TypeName"
        } else {
            $script:FailCount++
            Write-Host "  FAIL wrong type: $($_.Exception.GetType().Name) [expected $TypeName]"
        }
    }
}

# ── Tests ─────────────────────────────────────────────────────────────────

function Test-ComputeReturnsOk {
    Write-Host '[compute_returns_ok]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"probability":0.9,"engine":"rust","computation_ms":1}'
    $c = New-TestClient 'aqoe_test' $m
    $r = Invoke-AqoeCompute -Client $c -Qubits 4 -Target 0.0
    Assert-True ([math]::Abs($r.Probability - 0.9) -lt 1e-9) 'probability ≈ 0.9'
    Assert-Eq    $r.Engine        'rust'  'engine'
    Assert-Eq    $r.ComputationMs  1      'computation_ms'
}

function Test-ComputeUrlPath {
    Write-Host '[compute_url_path]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeCompute -Client $c -Qubits 2 -Target 0.8 | Out-Null
    Assert-True ($m.Last.Url -like '*/api/v1/optimize*') 'URL has /api/v1/optimize'
    Assert-Eq    $m.Last.Method 'POST'                    'method is POST'
}

function Test-ComputeBearerForAqoeKey {
    Write-Host '[compute_bearer_for_aqoe_key]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'aqoe_live_abc' $m
    Invoke-AqoeCompute -Client $c -Qubits 1 | Out-Null
    Assert-Eq   $m.Last.AuthHdr    'Bearer aqoe_live_abc' 'Authorization header'
    Assert-True ($m.Last.LicenseHdr -eq '')               'no X-License-Key'
}

function Test-ComputeXLicenseKey {
    Write-Host '[compute_x_license_key]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'ENTERPRISE-KEY-123' $m
    Invoke-AqoeCompute -Client $c -Qubits 1 | Out-Null
    Assert-Eq   $m.Last.LicenseHdr 'ENTERPRISE-KEY-123'  'X-License-Key header'
    Assert-True ($m.Last.AuthHdr -eq '')                  'no Authorization'
}

function Test-ComputeError401 {
    Write-Host '[compute_error_401]'
    $m = New-MockHandler
    Push-MockResponse $m 401 '{"detail":"bad key"}'
    $c = New-TestClient 'bad' $m
    Assert-Throws 'AqoeAuthError' { Invoke-AqoeCompute -Client $c -Qubits 1 }
}

function Test-ComputeError429 {
    Write-Host '[compute_error_429]'
    $m = New-MockHandler
    Push-MockResponse $m 429 '{"detail":"slow down"}' -RetryAfter 30
    $c = New-TestClient 'key' $m
    $caught = $false
    try {
        Invoke-AqoeCompute -Client $c -Qubits 1
    } catch {
        if ($_.Exception.GetType().Name -eq 'AqoeRateLimitError') {
            $caught = $true
            $script:PassCount++
            Write-Host '  OK  throws AqoeRateLimitError'
            Assert-Eq $_.Exception.RetryAfter 30 'retry_after=30'
        }
    }
    if (-not $caught) {
        $script:FailCount++
        Write-Host '  FAIL did not throw AqoeRateLimitError'
    }
}

function Test-ComputeError402 {
    Write-Host '[compute_error_402]'
    $m = New-MockHandler
    Push-MockResponse $m 402 '{"detail":"quota"}'
    $c = New-TestClient 'key' $m
    Assert-Throws 'AqoeQuotaError' { Invoke-AqoeCompute -Client $c -Qubits 1 }
}

function Test-ComputeConnectionError {
    Write-Host '[compute_connection_error]'
    $m = New-MockHandler
    Push-MockResponse $m 0 'connection refused'
    $c = New-TestClient 'key' $m
    Assert-Throws 'AqoeConnectionError' { Invoke-AqoeCompute -Client $c -Qubits 1 }
}

function Test-ScreenReturnsOk {
    Write-Host '[screen_returns_ok]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"hits":[],"engine":"wasm"}'
    $c = New-TestClient 'key' $m
    $r = Invoke-AqoeScreen -Client $c -Compounds @('CCO','CC(=O)O')
    Assert-Eq   $r.Endpoint 'pharma/screen'                              'endpoint'
    Assert-True ($m.Last.Url -like '*/pharma/screen-smiles*') 'URL has /pharma/screen-smiles'
}

function Test-ScreenEmptyArrayThrows {
    Write-Host '[screen_empty_array_throws]'
    $m = New-MockHandler
    $c = New-TestClient 'key' $m
    Assert-Throws 'AqoeInputError' { Invoke-AqoeScreen -Client $c -Compounds @() }
}

function Test-AdmetReturnsOk {
    Write-Host '[admet_returns_ok]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"logP":1.2}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeAdmet -Client $c -Smiles 'CCO' | Out-Null
    Assert-True ($m.Last.Url -like '*/pharma/admet-smiles*') 'URL has /pharma/admet-smiles'
}

function Test-AdmetBlankSmilsThrows {
    Write-Host '[admet_blank_smiles_throws]'
    $m = New-MockHandler
    $c = New-TestClient 'key' $m
    Assert-Throws 'AqoeInputError' { Invoke-AqoeAdmet -Client $c -Smiles '   ' }
}

function Test-OptimizeRoutesLogistics {
    Write-Host '[optimize_routes_logistics]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeOptimize -Client $c -ProblemJson '{"items":5}' | Out-Null
    Assert-True ($m.Last.Url -like '*/logistics/route*') 'URL has /logistics/route'
}

function Test-OptimizeRoutesEnergy {
    Write-Host '[optimize_routes_energy]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeOptimize -Client $c -ProblemJson '{"grid":100}' -Module 'energy' | Out-Null
    Assert-True ($m.Last.Url -like '*/energy/optimize*') 'URL has /energy/optimize'
}

function Test-HealthUsesDirectPath {
    Write-Host '[health_uses_direct_path]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"status":"ok"}'
    $c = New-TestClient 'key' $m
    $r = Get-AqoeHealth -Client $c
    Assert-True ($m.Last.Url -notlike '*/api/v1*') 'URL has no /api/v1'
    Assert-True ($m.Last.Url -like '*/health*')    'URL has /health'
}

function Test-DeveloperCreateKeyOk {
    Write-Host '[developer_create_key_ok]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"key_id":"k1","full_key":"aqoe_t_abc"}'
    $c = New-TestClient 'aqoe_mgmt' $m
    New-AqoeDeveloperKey -Client $c -Name 'my-key' | Out-Null
    Assert-True ($m.Last.Body -like '*"tier":"free"*')        'body has tier:free'
    Assert-True ($m.Last.Body -like '*"environment":"test"*') 'body has environment:test'
}

function Test-DeveloperCreateKeyInvalidTier {
    Write-Host '[developer_create_key_invalid_tier]'
    $m = New-MockHandler
    $c = New-TestClient 'key' $m
    $caught = $false
    try {
        New-AqoeDeveloperKey -Client $c -Name 'x' -Tier 'gold'
    } catch {
        if ($_.Exception.GetType().Name -eq 'AqoeInputError') {
            $caught = $true
            $script:PassCount++
            Write-Host '  OK  throws AqoeInputError'
            Assert-True ($_.Exception.Message -like '*tier must be one of*') 'error message correct'
        }
    }
    if (-not $caught) {
        $script:FailCount++
        Write-Host '  FAIL did not throw AqoeInputError'
    }
}

function Test-DeveloperListKeysOk {
    Write-Host '[developer_list_keys_ok]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '[{"key_id":"k1"},{"key_id":"k2"}]'
    $c = New-TestClient 'key' $m
    $r = Get-AqoeDeveloperKeys -Client $c
    Assert-True ($r.RawJson -like '*k1*') 'raw JSON has k1'
}

function Test-DeveloperRevokeSendsDelete {
    Write-Host '[developer_revoke_sends_delete]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{}'
    $c = New-TestClient 'key' $m
    Remove-AqoeDeveloperKey -Client $c -KeyId 'key-123' | Out-Null
    Assert-Eq   $m.Last.Method 'DELETE'                                   'method is DELETE'
    Assert-True ($m.Last.Url -like '*/developer/keys/key-123*') 'URL has key-123'
}

function Test-ResultCitation {
    Write-Host '[result_citation]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"probability":0.99,"engine":"rust"}'
    $c = New-TestClient 'key' $m
    $r    = Invoke-AqoeCompute -Client $c -Qubits 4
    $cite = Get-AqoeResultCitation -Result $r
    Assert-True ($cite -like '*AQOE*')     'cite has AQOE'
    Assert-True ($cite -like '*Mironov*')  'cite has Mironov'
    Assert-True ($cite -like '*optimize*') 'cite has endpoint'
}

function Test-ComplianceAssessSendsSystemIdAndDomain {
    Write-Host '[compliance_assess_sends_system_id_and_domain]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"assessment_id":"a-1"}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeComplianceAssess -Client $c -SystemId 'sys-1' -Domain 'pharma' | Out-Null
    Assert-True ($m.Last.Url -like '*/compliance/article9/assess*') 'URL correct'
    Assert-True ($m.Last.Body -like '*"system_id":"sys-1"*')        'body has system_id'
    Assert-True ($m.Last.Body -like '*"domain":"pharma"*')          'body has domain'
    Assert-True ($m.Last.Body -notlike '*description*')             'body omits unset description'
}

function Test-ComplianceReportAndGapAnalysisUseAssessmentId {
    Write-Host '[compliance_report_and_gap_analysis_use_assessment_id]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"status":"ok"}'
    $c = New-TestClient 'key' $m
    Get-AqoeComplianceReport -Client $c -AssessmentId 'assess-1' | Out-Null
    Assert-True ($m.Last.Url -like '*/compliance/article9/report/assess-1*') 'report URL correct'
    Push-MockResponse $m 200 '{"status":"ok"}'
    Get-AqoeComplianceGapAnalysis -Client $c -AssessmentId 'assess-1' | Out-Null
    Assert-True ($m.Last.Url -like '*/compliance/article9/gap-analysis/assess-1*') 'gap-analysis URL correct'
}

function Test-ComplianceDataProvenanceCheckRequiresDomain {
    Write-Host '[compliance_data_provenance_check_requires_domain]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"status":"ok"}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeComplianceDataProvenanceCheck -Client $c -DatasetId 'ds-1' -Domain 'pharma' `
        -DesignChoices 'a real, sufficiently long design rationale' -QualityAttestation $true | Out-Null
    Assert-True ($m.Last.Body -like '*"dataset_id":"ds-1"*') 'body has dataset_id'
    Assert-True ($m.Last.Body -like '*"domain":"pharma"*')   'body has domain'
    Assert-True ($m.Last.Body -like '*"quality_attestation":true*') 'body has quality_attestation'
    Assert-True ($m.Last.Body -notlike '*collection_origin_and_purpose*') 'body omits unset field'
}

function Test-ComplianceHumanOversightCheckDefaultsBiometricFalse {
    Write-Host '[compliance_human_oversight_check_defaults_biometric_false]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"status":"ok"}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeComplianceHumanOversightCheck -Client $c -SystemId 'sys-1' -Domain 'pharma' `
        -MonitoringAndAnomalyDetection 'real-time drift monitor' | Out-Null
    Assert-True ($m.Last.Body -like '*"involves_biometric_identification":false*') 'biometric flag false'
    Assert-True ($m.Last.Body -like '*"monitoring_and_anomaly_detection":"real-time drift monitor"*') 'monitoring field present'
}

function Test-ComplianceEngineConsensusCheckSendsNQubits {
    Write-Host '[compliance_engine_consensus_check_sends_n_qubits]'
    $m = New-MockHandler
    Push-MockResponse $m 200 '{"consensus":true}'
    $c = New-TestClient 'key' $m
    Invoke-AqoeComplianceEngineConsensusCheck -Client $c -NQubits 53 | Out-Null
    Assert-True ($m.Last.Url -like '*/compliance/engine-consensus/check*') 'URL correct'
    Assert-True ($m.Last.Body -like '*"n_qubits":53*') 'body has n_qubits'
}

# ── Run all tests ─────────────────────────────────────────────────────────

Write-Host '=== AQOE PowerShell SDK Tests ===' -ForegroundColor Cyan
Write-Host ''

Test-ComputeReturnsOk
Test-ComputeUrlPath
Test-ComputeBearerForAqoeKey
Test-ComputeXLicenseKey
Test-ComputeError401
Test-ComputeError429
Test-ComputeError402
Test-ComputeConnectionError
Test-ScreenReturnsOk
Test-ScreenEmptyArrayThrows
Test-AdmetReturnsOk
Test-AdmetBlankSmilsThrows
Test-OptimizeRoutesLogistics
Test-OptimizeRoutesEnergy
Test-HealthUsesDirectPath
Test-DeveloperCreateKeyOk
Test-DeveloperCreateKeyInvalidTier
Test-DeveloperListKeysOk
Test-DeveloperRevokeSendsDelete
Test-ResultCitation
Test-ComplianceAssessSendsSystemIdAndDomain
Test-ComplianceReportAndGapAnalysisUseAssessmentId
Test-ComplianceDataProvenanceCheckRequiresDomain
Test-ComplianceHumanOversightCheckDefaultsBiometricFalse
Test-ComplianceEngineConsensusCheckSendsNQubits

Write-Host ''
if ($script:FailCount -eq 0) {
    Write-Host "=== $($script:PassCount) passed, 0 failed ===" -ForegroundColor Green
} else {
    Write-Host "=== $($script:PassCount) passed, $($script:FailCount) failed ===" -ForegroundColor Red
}
exit $script:FailCount
