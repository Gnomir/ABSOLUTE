###############################################################################
# A.B.S.O.L.U.T.E. Health Endpoint Monitor
# =========================================
# Purpose: Continuously monitor /health endpoint to verify Redis status
# Usage: .\monitor_health.ps1 [-Duration 10] [-Interval 5] [-Url http://localhost:8000]
#
# Author: Chief Architect AI Agent
# Date: May 7, 2026
###############################################################################

[CmdletBinding()]
param(
    [int]$Duration = 10,        # Duration in minutes
    [int]$Interval = 5,         # Check interval in seconds
    [string]$Url = "http://localhost:8000"
)

# ── Configuration ────────────────────────────────────────────────────────────

$HealthEndpoint = "$Url/health"
$MaxChecks = [int]($Duration * 60 / $Interval)
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogFile = "logs\health_monitor_$Timestamp.log"

# Ensure log directory exists
if (!(Test-Path "logs")) {
    New-Item -ItemType Directory -Path "logs" -Force | Out-Null
}

# ── Helper Functions ─────────────────────────────────────────────────────────

function Write-Status {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    $timestamp = Get-Date -Format "HH:mm:ss"
    $logEntry = "[$timestamp] $Message"
    
    Write-Host $logEntry -ForegroundColor $Color
    Add-Content -Path $LogFile -Value $logEntry
}

function Get-RedisStatusColor {
    param([string]$Status)
    
    switch ($Status) {
        "healthy" { return "Green" }
        "degraded" { return "Yellow" }
        "unhealthy" { return "Red" }
        "error" { return "Red" }
        default { return "Gray" }
    }
}

function Get-ComponentStatusColor {
    param([string]$Status)
    
    if ($Status -eq "initialized") {
        return "Green"
    } else {
        return "Red"
    }
}

function Export-Results {
    param(
        [array]$Results,
        [string]$Filename
    )
    
    $results | Export-Csv -Path $Filename -NoTypeInformation
    Write-Status "Results exported to: $Filename" "Cyan"
}

# ── Main Monitoring Loop ─────────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# A.B.S.O.L.U.T.E. Health Endpoint Monitor                                    #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""
Write-Status "Starting health endpoint monitoring" "Cyan"
Write-Status "URL: $HealthEndpoint" "Cyan"
Write-Status "Duration: $Duration minutes" "Cyan"
Write-Status "Interval: ${Interval}s" "Cyan"
Write-Status "Max checks: $MaxChecks" "Cyan"
Write-Status "Log file: $LogFile" "Cyan"
Write-Host ""

# Initialize results collection
$Results = @()
$HealthyCount = 0
$DegradedCount = 0
$ErrorCount = 0
$FailCount = 0

for ($i = 1; $i -le $MaxChecks; $i++) {
    try {
        $response = Invoke-RestMethod -Uri $HealthEndpoint -Method Get -ErrorAction Stop
        
        # Extract status information
        $redisStatus = $response.redis.status
        $engineStatus = $response.engine
        $kernelStatus = $response.kernel
        $overallStatus = $response.status
        
        # Count statuses
        if ($redisStatus -eq "healthy") { $HealthyCount++ }
        elseif ($redisStatus -eq "degraded") { $DegradedCount++ }
        else { $ErrorCount++ }
        
        # Display status
        Write-Status "Check #$i/$MaxChecks" "Cyan"
        Write-Status "  Overall: $overallStatus" $(Get-ComponentStatusColor $overallStatus)
        Write-Status "  Redis:   $redisStatus" $(Get-RedisStatusColor $redisStatus)
        Write-Status "  Engine:  $engineStatus" $(Get-ComponentStatusColor $engineStatus)
        Write-Status "  Kernel:  $kernelStatus" $(Get-ComponentStatusColor $kernelStatus)
        
        # Show Redis metrics if healthy
        if ($redisStatus -eq "healthy" -and $response.redis.PSObject.Properties.Name -contains "connected_clients") {
            Write-Status "  ├─ Connected Clients: $($response.redis.connected_clients)" "Gray"
            Write-Status "  ├─ Used Memory: $($response.redis.used_memory)" "Gray"
            Write-Status "  └─ Total Keys: $($response.redis.total_keys)" "Gray"
        }
        
        # Show fallback info if degraded
        if ($redisStatus -eq "degraded" -and $response.redis.PSObject.Properties.Name -contains "cache_size") {
            Write-Status "  └─ Fallback Cache Size: $($response.redis.cache_size)" "Yellow"
        }
        
        # Show error message if error
        if ($redisStatus -eq "error" -and $response.redis.PSObject.Properties.Name -contains "error") {
            Write-Status "  └─ Error: $($response.redis.error)" "Red"
        }
        
        # Record result
        $Results += [PSCustomObject]@{
            CheckNumber = $i
            Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            OverallStatus = $overallStatus
            RedisStatus = $redisStatus
            EngineStatus = $engineStatus
            KernelStatus = $kernelStatus
            FallbackEnabled = $response.redis.fallback_enabled
            ConnectedClients = $response.redis.connected_clients
            UsedMemory = $response.redis.used_memory
            TotalKeys = $response.redis.total_keys
        }
        
        Write-Host ""
        
    } catch {
        $FailCount++
        Write-Status "Check #$i/$MaxChecks - FAILED: $_" "Red"
        Write-Host ""
        
        # Record failure
        $Results += [PSCustomObject]@{
            CheckNumber = $i
            Timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
            OverallStatus = "error"
            RedisStatus = "error"
            EngineStatus = "unknown"
            KernelStatus = "unknown"
            FallbackEnabled = $false
            ConnectedClients = $null
            UsedMemory = $null
            TotalKeys = $null
        }
    }
    
    # Wait for next check
    if ($i -lt $MaxChecks) {
        Start-Sleep -Seconds $Interval
    }
}

# ── Summary Report ───────────────────────────────────────────────────────────

Write-Host ""
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host "# MONITORING SUMMARY                                                          #" -ForegroundColor Cyan
Write-Host "###############################################################################" -ForegroundColor Cyan
Write-Host ""

$TotalChecks = $Results.Count
$SuccessRate = [math]::Round(($TotalChecks - $FailCount) / $TotalChecks * 100, 2)

Write-Status "Total Checks: $TotalChecks" "Cyan"
Write-Status "Successful: $($TotalChecks - $FailCount)" "Green"
Write-Status "Failed: $FailCount" $(if($FailCount -gt 0){"Red"}else{"Green"})
Write-Status "Success Rate: ${SuccessRate}%" $(if($SuccessRate -ge 95){"Green"}elseif($SuccessRate -ge 80){"Yellow"}else{"Red"})
Write-Host ""

Write-Status "Redis Status Breakdown:" "Cyan"
Write-Status "  Healthy:  $HealthyCount ($([math]::Round($HealthyCount/$TotalChecks*100, 1))%)" "Green"
Write-Status "  Degraded: $DegradedCount ($([math]::Round($DegradedCount/$TotalChecks*100, 1))%)" "Yellow"
Write-Status "  Error:    $ErrorCount ($([math]::Round($ErrorCount/$TotalChecks*100, 1))%)" "Red"
Write-Host ""

# Determine overall health
if ($SuccessRate -ge 95 -and $HealthyCount -gt $ErrorCount) {
    Write-Status "✅ OVERALL STATUS: HEALTHY" "Green"
    Write-Status "The system is operating normally." "Green"
} elseif ($SuccessRate -ge 80) {
    Write-Status "⚠️  OVERALL STATUS: DEGRADED" "Yellow"
    Write-Status "Some issues detected. Review logs for details." "Yellow"
} else {
    Write-Status "❌ OVERALL STATUS: UNHEALTHY" "Red"
    Write-Status "Critical issues detected. Immediate investigation required." "Red"
}

Write-Host ""

# Export results
$ResultsFile = "logs\health_monitor_results_$Timestamp.csv"
Export-Results -Results $Results -Filename $ResultsFile

Write-Host ""
Write-Status "Monitoring complete. Log file: $LogFile" "Cyan"
Write-Status "Results file: $ResultsFile" "Cyan"
Write-Host ""

# Exit with appropriate code
if ($SuccessRate -ge 95) {
    exit 0
} elseif ($SuccessRate -ge 80) {
    exit 1
} else {
    exit 2
}
