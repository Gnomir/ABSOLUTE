# AqoeSDK.psm1 — AQOE PowerShell SDK v1.0
# Dot-source or Import-Module. Zero external dependencies.
# SPDX-License-Identifier: MIT
# Author: Mironov Mykhailo Viktorovych

#region Error Types

class AqoeError : System.Exception {
    AqoeError([string]$message) : base($message) {}
}
class AqoeAuthError : AqoeError {
    AqoeAuthError([string]$message) : base($message) {}
}
class AqoeRateLimitError : AqoeError {
    [int]$RetryAfter
    AqoeRateLimitError([string]$message, [int]$retryAfter) : base($message) {
        $this.RetryAfter = $retryAfter
    }
}
class AqoeQuotaError : AqoeError {
    AqoeQuotaError([string]$message) : base($message) {}
}
class AqoeConnectionError : AqoeError {
    AqoeConnectionError([string]$message) : base($message) {}
}
class AqoeInputError : AqoeError {
    AqoeInputError([string]$message) : base($message) {}
}

#endregion

$script:SdkVersion     = '1.0.0'
$script:DefaultBaseUrl = 'https://api.realityforge.io'

# ── Client factory ────────────────────────────────────────────────────────

function New-AqoeClient {
    <#
    .SYNOPSIS
        Creates an AQOE API client.
    .PARAMETER ApiKey
        Your API key. aqoe_* keys use Bearer auth; others use X-License-Key.
    .PARAMETER HttpHandler
        Optional scriptblock(Method, Url, Headers, Body) → @{Status; Body; RetryAfter}.
        If omitted, Invoke-WebRequest is used.
    #>
    param(
        [Parameter(Mandatory)]
        [string]$ApiKey,
        [string]$BaseUrl = $script:DefaultBaseUrl,
        [scriptblock]$HttpHandler = $null
    )
    [PSCustomObject]@{
        ApiKey      = $ApiKey
        BaseUrl     = $BaseUrl.TrimEnd('/')
        HttpHandler = $HttpHandler
    }
}

# ── Default HTTP via Invoke-WebRequest ────────────────────────────────────

function Invoke-AqoeHttp {
    param([string]$Method, [string]$Url, [hashtable]$Headers, [string]$Body)
    try {
        $params = @{
            Uri             = $Url
            Method          = $Method
            Headers         = $Headers
            UseBasicParsing = $true
            ErrorAction     = 'Stop'
        }
        if ($Body) { $params['Body'] = $Body }
        $resp = Invoke-WebRequest @params
        $ra   = 0
        try { $ra = [int]($resp.Headers['Retry-After'] | Select-Object -First 1) } catch {}
        return @{ Status = [int]$resp.StatusCode; Body = $resp.Content; RetryAfter = $ra }
    } catch [Microsoft.PowerShell.Commands.HttpResponseException] {
        $webResp = $_.Exception.Response
        $status  = [int]$webResp.StatusCode
        $body    = $_.ErrorDetails.Message
        $ra      = 0
        try { $ra = [int]($webResp.Headers.GetValues('Retry-After') | Select-Object -First 1) } catch {}
        return @{ Status = $status; Body = $body; RetryAfter = $ra }
    } catch {
        return @{ Status = 0; Body = $_.Exception.Message; RetryAfter = 0 }
    }
}

# ── Core request dispatch ─────────────────────────────────────────────────

function Invoke-AqoeRequest {
    param(
        [PSCustomObject]$Client,
        [string]$Method,
        [string]$Path,
        [string]$Body       = '',
        [string]$Endpoint,
        [bool]  $ApiPrefix  = $true
    )

    $url = if ($ApiPrefix) { "$($Client.BaseUrl)/api/v1$Path" } else { "$($Client.BaseUrl)$Path" }

    $headers = @{
        'Content-Type' = 'application/json'
        'Accept'       = 'application/json'
        'User-Agent'   = "aqoe-sdk-ps/$script:SdkVersion"
    }
    if ($Client.ApiKey) {
        if ($Client.ApiKey.StartsWith('aqoe_')) {
            $headers['Authorization'] = "Bearer $($Client.ApiKey)"
        } else {
            $headers['X-License-Key'] = $Client.ApiKey
        }
    }

    $resp = if ($Client.HttpHandler) {
        & $Client.HttpHandler $Method $url $headers $Body
    } else {
        Invoke-AqoeHttp $Method $url $headers $Body
    }

    if ($resp.Status -eq 0) {
        $connMsg = if ($resp.Body) { $resp.Body } else { 'Connection failed' }
        throw [AqoeConnectionError]::new($connMsg)
    }

    if ($resp.Status -ge 200 -and $resp.Status -lt 300) {
        $probability   = 0.0
        $engine        = ''
        $computationMs = 0
        try {
            $parsed = $resp.Body | ConvertFrom-Json
            $names = $parsed.PSObject.Properties.Name
            if ($names -contains 'probability')    { $probability   = [double]$parsed.probability }
            elseif ($names -contains 'amplitude')  { $probability   = [double]$parsed.amplitude   }
            if ($names -contains 'engine')          { $engine        = [string]$parsed.engine        }
            if ($names -contains 'computation_ms')  { $computationMs = [long]  $parsed.computation_ms }
        } catch {}
        return [PSCustomObject]@{
            Probability   = $probability
            Engine        = $engine
            ComputationMs = $computationMs
            Endpoint      = $Endpoint
            RawJson       = $resp.Body
        }
    }

    # Extract error detail
    $detail = $resp.Body
    try {
        $parsed = $resp.Body | ConvertFrom-Json
        if ($parsed.detail)  { $detail = $parsed.detail  }
        elseif ($parsed.message) { $detail = $parsed.message }
    } catch {}

    switch ($resp.Status) {
        401 { throw [AqoeAuthError]::new($detail) }
        429 {
            $ra = if ($resp.RetryAfter -gt 0) { $resp.RetryAfter } else { 60 }
            throw [AqoeRateLimitError]::new($detail, $ra)
        }
        402 { throw [AqoeQuotaError]::new($detail) }
        default { throw [System.Exception]::new("HTTP $($resp.Status): $detail") }
    }
}

# ── Public API ────────────────────────────────────────────────────────────

function Invoke-AqoeCompute {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [long]$Qubits,
        [double]$Target = 0.5
    )
    $t    = if ($Target -ne 0.0) { $Target } else { 0.5 }
    $body = "{`"qubits`":$Qubits,`"target`":$([math]::Round($t,6))}"
    Invoke-AqoeRequest $Client 'POST' '/optimize' $body 'optimize' $true
}

function Invoke-AqoeScreen {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [string[]]$Compounds = @(),
        [string]$TargetProtein = 'unknown',
        [int]   $TopHits       = 50
    )
    if (-not $Compounds -or $Compounds.Count -eq 0) {
        throw [AqoeInputError]::new('compounds must be a non-empty array')
    }
    $items = ($Compounds | ForEach-Object { "`"$_`"" }) -join ','
    $tp    = if ($TargetProtein) { $TargetProtein } else { 'unknown' }
    $th    = if ($TopHits -gt 0) { $TopHits } else { 50 }
    $body  = "{`"compounds`":[$items],`"target_protein`":`"$tp`",`"top_hits`":$th,`"apply_lipinski_filter`":true}"
    Invoke-AqoeRequest $Client 'POST' '/pharma/screen-smiles' $body 'pharma/screen' $true
}

function Invoke-AqoeAdmet {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Smiles
    )
    $s = $Smiles.Trim()
    if (-not $s) { throw [AqoeInputError]::new('smiles must be a non-empty string') }
    $body = "{`"smiles`":`"$s`",`"name`":`"compound`"}"
    Invoke-AqoeRequest $Client 'POST' '/pharma/admet-smiles' $body 'pharma/admet' $true
}

function Invoke-AqoeOptimize {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$ProblemJson,
        [string]$Module = 'logistics'
    )
    $m    = if ($Module) { $Module } else { 'logistics' }
    $path = switch ($m) {
        'logistics'  { '/logistics/route' }
        'finance'    { '/finance/portfolio' }
        'government' { '/government/budget' }
        'energy'     { '/energy/optimize' }
        default      { throw [AqoeInputError]::new("Unknown module: $m") }
    }
    Invoke-AqoeRequest $Client 'POST' $path $ProblemJson "$m/optimize" $true
}

function Get-AqoeHealth {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/health' '' 'health' $false
}

function Get-AqoeCredits {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/billing/credits/balance' '' 'credits' $true
}

function Get-AqoeBenchmark {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/benchmark/quick' '' 'benchmark' $true
}

# ── Developer key management ──────────────────────────────────────────────

$script:ValidTiers = @('free','developer','startup','scale','enterprise')

function New-AqoeDeveloperKey {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Name,
        [string]$Tier        = 'free',
        [string]$Environment = 'test'
    )
    if ($Tier -notin $script:ValidTiers) {
        throw [AqoeInputError]::new('tier must be one of: free, developer, startup, scale, enterprise')
    }
    if ($Environment -notin @('test','live')) {
        throw [AqoeInputError]::new('environment must be one of: test, live')
    }
    $body = "{`"name`":`"$Name`",`"tier`":`"$Tier`",`"environment`":`"$Environment`"}"
    Invoke-AqoeRequest $Client 'POST' '/developer/keys' $body 'developer/keys' $true
}

function Get-AqoeDeveloperKeys {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/developer/keys' '' 'developer/keys' $true
}

function Remove-AqoeDeveloperKey {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$KeyId
    )
    Invoke-AqoeRequest $Client 'DELETE' "/developer/keys/$KeyId" '' 'developer/keys/revoke' $true
}

function Get-AqoeKeyUsage {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$KeyId
    )
    Invoke-AqoeRequest $Client 'GET' "/developer/keys/$KeyId/usage" '' 'developer/key_usage' $true
}

function Get-AqoeTiers {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/developer/tiers' '' 'developer/tiers' $true
}

function Get-AqoeWebhookStats {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/developer/webhooks/stats' '' 'developer/webhooks/stats' $true
}

function Get-AqoeWebhookEvents {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [int]$Limit = 50
    )
    Invoke-AqoeRequest $Client 'GET' "/developer/webhooks/events?limit=$Limit" '' 'developer/webhooks/events' $true
}

# ── EU AI Act certification ───────────────────────────────────────────────

function Invoke-AqoeCertify {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [int]$ParamBudget,
        [string]$TaskType = 'nlp',
        [string]$Target   = 'balanced'
    )
    if ($ParamBudget -lt 1000) {
        throw "param_budget must be >= 1000"
    }
    $body = "{`"param_budget`":$ParamBudget,`"task_type`":`"$TaskType`",`"target`":`"$Target`",`"eu_ai_act_compliance`":true}"
    Invoke-AqoeRequest $Client 'POST' '/synergy/certified-nas' $body 'synergy/certify' $true
}

# ── Compliance: EU AI Act Article 9 + Pre-Compliance Dry Run Toolkit ──────
# Mirrors api/routes/compliance.py 1:1 (added 2026-08-23 — see
# audit/findings/K.md K-87). Bodies are built via ConvertTo-Json (not
# manual string interpolation) since these free-text fields are far more
# likely than SMILES/names to contain quotes.

function Invoke-AqoeComplianceAssess {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$SystemId,
        [Parameter(Mandatory)] [string]$Domain,
        [long]$Qubits = 1023,
        [bool]$HasLogging = $true,
        [bool]$HasHumanOversight = $true,
        [double]$EnergyKwh = 0.0001,
        [string]$Description
    )
    $obj = [ordered]@{
        system_id = $SystemId; domain = $Domain; qubits = $Qubits
        has_logging = $HasLogging; has_human_oversight = $HasHumanOversight
        energy_kwh = $EnergyKwh
    }
    if ($Description) { $obj['description'] = $Description }
    $body = $obj | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/article9/assess' $body 'compliance/assess' $true
}

function Get-AqoeComplianceReport {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$AssessmentId
    )
    Invoke-AqoeRequest $Client 'GET' "/compliance/article9/report/$AssessmentId" '' 'compliance/report' $true
}

function Get-AqoeComplianceGapAnalysis {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$AssessmentId
    )
    Invoke-AqoeRequest $Client 'GET' "/compliance/article9/gap-analysis/$AssessmentId" '' 'compliance/gap-analysis' $true
}

function Invoke-AqoeComplianceCertify {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$SystemId,
        [Parameter(Mandatory)] [string]$AssessmentId,
        [bool]$IncludeEvidencePackage = $false,
        [bool]$IncludeAiComponents = $false,
        [bool]$IncludeDeclarationTemplate = $false
    )
    $body = [ordered]@{
        system_id = $SystemId; assessment_id = $AssessmentId
        include_evidence_package = $IncludeEvidencePackage
        include_ai_components = $IncludeAiComponents
        include_declaration_template = $IncludeDeclarationTemplate
    } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/article9/certify' $body 'compliance/certify' $true
}

function Invoke-AqoeComplianceFullPackage {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$SystemId,
        [Parameter(Mandatory)] [string]$Domain,
        [long]$Qubits = 1023,
        [bool]$HasLogging = $true,
        [bool]$HasHumanOversight = $true,
        [double]$EnergyKwh = 0.0001,
        [string]$Description,
        [bool]$IncludeAiComponents = $false
    )
    $obj = [ordered]@{
        system_id = $SystemId; domain = $Domain; qubits = $Qubits
        has_logging = $HasLogging; has_human_oversight = $HasHumanOversight
        energy_kwh = $EnergyKwh; include_ai_components = $IncludeAiComponents
    }
    if ($Description) { $obj['description'] = $Description }
    $body = $obj | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/article9/full-package' $body 'compliance/full-package' $true
}

function Get-AqoeComplianceStandards {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/compliance/standards' '' 'compliance/standards' $true
}

function Get-AqoeComplianceDomains {
    param([Parameter(Mandatory)] [PSCustomObject]$Client)
    Invoke-AqoeRequest $Client 'GET' '/compliance/domains' '' 'compliance/domains' $true
}

function Invoke-AqoeCompliancePipelineDriftScan {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$SourceCode,
        [string]$Filename = 'client_pipeline',
        [string[]]$HitVariableNames
    )
    $obj = [ordered]@{ source_code = $SourceCode; filename = $Filename }
    if ($HitVariableNames) { $obj['hit_variable_names'] = $HitVariableNames }
    $body = $obj | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/pipeline-drift/scan' $body 'compliance/pipeline-drift' $true
}

function Invoke-AqoeComplianceDataProvenanceCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$DatasetId,
        [Parameter(Mandatory)] [string]$Domain,
        [string]$DesignChoices,
        [string]$CollectionOriginAndPurpose,
        [string]$PreparationOperations,
        [string]$DataAssumptions,
        [string]$AvailabilityQuantitySuitability,
        [string]$BiasExamination,
        [string]$BiasMitigationMeasures,
        [string]$DataGapsAndSolutions,
        [Nullable[bool]]$QualityAttestation,
        [Nullable[bool]]$ContextCharacteristics
    )
    $obj = [ordered]@{ dataset_id = $DatasetId; domain = $Domain }
    $map = @{
        DesignChoices = 'design_choices'; CollectionOriginAndPurpose = 'collection_origin_and_purpose'
        PreparationOperations = 'preparation_operations'; DataAssumptions = 'data_assumptions'
        AvailabilityQuantitySuitability = 'availability_quantity_suitability'
        BiasExamination = 'bias_examination'; BiasMitigationMeasures = 'bias_mitigation_measures'
        DataGapsAndSolutions = 'data_gaps_and_solutions'
        QualityAttestation = 'quality_attestation'; ContextCharacteristics = 'context_characteristics'
    }
    foreach ($k in $map.Keys) {
        if ($PSBoundParameters.ContainsKey($k)) { $obj[$map[$k]] = $PSBoundParameters[$k] }
    }
    $body = $obj | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/data-provenance/check' $body 'compliance/data-provenance' $true
}

function Invoke-AqoeComplianceHumanOversightCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$SystemId,
        [Parameter(Mandatory)] [string]$Domain,
        [bool]$InvolvesBiometricIdentification = $false,
        [string]$MonitoringAndAnomalyDetection,
        [string]$AutomationBiasAwareness,
        [string]$OutputInterpretationCapability,
        [string]$OverrideMechanism,
        [string]$StopMechanism,
        [string]$TwoPersonBiometricVerification
    )
    $obj = [ordered]@{
        system_id = $SystemId; domain = $Domain
        involves_biometric_identification = $InvolvesBiometricIdentification
    }
    $map = @{
        MonitoringAndAnomalyDetection = 'monitoring_and_anomaly_detection'
        AutomationBiasAwareness = 'automation_bias_awareness'
        OutputInterpretationCapability = 'output_interpretation_capability'
        OverrideMechanism = 'override_mechanism'; StopMechanism = 'stop_mechanism'
        TwoPersonBiometricVerification = 'two_person_biometric_verification'
    }
    foreach ($k in $map.Keys) {
        if ($PSBoundParameters.ContainsKey($k)) { $obj[$map[$k]] = $PSBoundParameters[$k] }
    }
    $body = $obj | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/human-oversight/check' $body 'compliance/human-oversight' $true
}

function Invoke-AqoeComplianceDataBiasCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$DatasetId,
        [Parameter(Mandatory)] [string[]]$Smiles
    )
    $body = [ordered]@{ dataset_id = $DatasetId; smiles = $Smiles } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/data-bias/check' $body 'compliance/data-bias' $true
}

function Invoke-AqoeComplianceUncertaintyQuantificationCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Smiles,
        [Parameter(Mandatory)] [string]$Model
    )
    $body = [ordered]@{ smiles = $Smiles; model = $Model } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/uncertainty-quantification/check' $body 'compliance/uncertainty-quantification' $true
}

function Invoke-AqoeComplianceAuditTrailCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [object[]]$SampleRecords
    )
    $body = [ordered]@{ sample_records = $SampleRecords } | ConvertTo-Json -Compress -Depth 10
    Invoke-AqoeRequest $Client 'POST' '/compliance/audit-trail/check' $body 'compliance/audit-trail' $true
}

function Invoke-AqoeComplianceGenomicSanitizerCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Text
    )
    $body = [ordered]@{ text = $Text } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/genomic-sanitizer/check' $body 'compliance/genomic-sanitizer' $true
}

function Invoke-AqoeComplianceRepresentationRobustnessCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Smiles,
        [Parameter(Mandatory)] [string]$Model,
        [int]$NVariants = 10
    )
    $body = [ordered]@{ smiles = $Smiles; model = $Model; n_variants = $NVariants } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/representation-robustness/check' $body 'compliance/representation-robustness' $true
}

function Invoke-AqoeComplianceFeatureAttributionCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [string]$Smiles,
        [Parameter(Mandatory)] [string]$Model,
        [int]$TopK = 10
    )
    $body = [ordered]@{ smiles = $Smiles; model = $Model; top_k = $TopK } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/feature-attribution/check' $body 'compliance/feature-attribution' $true
}

function Invoke-AqoeComplianceEngineConsensusCheck {
    param(
        [Parameter(Mandatory)] [PSCustomObject]$Client,
        [Parameter(Mandatory)] [long]$NQubits
    )
    $body = [ordered]@{ n_qubits = $NQubits } | ConvertTo-Json -Compress
    Invoke-AqoeRequest $Client 'POST' '/compliance/engine-consensus/check' $body 'compliance/engine-consensus' $true
}

# ── Citation ──────────────────────────────────────────────────────────────

function Get-AqoeResultCitation {
    param([Parameter(Mandatory)] [PSCustomObject]$Result)
    "A.B.S.O.L.U.T.E. AQOE Platform — O(1) Analytical Amplitude Amplification. " +
    "Mironov M.V. (2026). AQOE Developer API, endpoint: $($Result.Endpoint). " +
    "https://api.realityforge.io"
}

# ── Exports ───────────────────────────────────────────────────────────────

Export-ModuleMember -Function @(
    'New-AqoeClient'
    'Invoke-AqoeCompute','Invoke-AqoeScreen','Invoke-AqoeAdmet','Invoke-AqoeOptimize'
    'Invoke-AqoeCertify'
    'Get-AqoeHealth','Get-AqoeCredits','Get-AqoeBenchmark'
    'New-AqoeDeveloperKey','Get-AqoeDeveloperKeys','Remove-AqoeDeveloperKey'
    'Get-AqoeKeyUsage','Get-AqoeTiers','Get-AqoeWebhookStats','Get-AqoeWebhookEvents'
    'Get-AqoeResultCitation'
    'Invoke-AqoeComplianceAssess','Get-AqoeComplianceReport','Get-AqoeComplianceGapAnalysis'
    'Invoke-AqoeComplianceCertify','Invoke-AqoeComplianceFullPackage'
    'Get-AqoeComplianceStandards','Get-AqoeComplianceDomains'
    'Invoke-AqoeCompliancePipelineDriftScan','Invoke-AqoeComplianceDataProvenanceCheck'
    'Invoke-AqoeComplianceHumanOversightCheck','Invoke-AqoeComplianceDataBiasCheck'
    'Invoke-AqoeComplianceUncertaintyQuantificationCheck','Invoke-AqoeComplianceAuditTrailCheck'
    'Invoke-AqoeComplianceGenomicSanitizerCheck','Invoke-AqoeComplianceRepresentationRobustnessCheck'
    'Invoke-AqoeComplianceFeatureAttributionCheck','Invoke-AqoeComplianceEngineConsensusCheck'
)
