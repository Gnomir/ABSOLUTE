# PowerShell script to move audit reports, analysis docs, and fix reports to archive
# Keeps only clean technical documentation

$docsPath = "e:\A.B.S.O.L.U.T.E\docs"
$archivePath = "e:\A.B.S.O.L.U.T.E\docs\archive"

# Create archive directory if it doesn't exist
if (-not (Test-Path $archivePath)) {
    New-Item -Path $archivePath -ItemType Directory -Force
    Write-Host "Created archive directory" -ForegroundColor Green
}

# Files to KEEP in docs root (clean documentation only)
$keepFiles = @(
    "README.md",
    "INDEX.md",
    "DOCUMENTATION_MASTER_INDEX.md",
    "DOCUMENTATION_SUMMARY.md",
    "API_EXAMPLES_COOKBOOK.md",
    "API_REFERENCE.md",
    "ARCHITECTURE.md",
    "COMPLETE_TECHNICAL_REFERENCE.md",
    "DEPLOYMENT.md",
    "INTEGRATION_GUIDE.md",
    "PRODUCTION_HARDENING_GUIDE.md",
    "SECURITY_GUIDE.md",
    "QUICK_START_GUIDE.md",
    "THEORETICAL_MANUAL.md",
    "PRACTICAL_MANUAL.md",
    "KATALOG_MATEMATYCHNYKH_TEOREM.md",
    "PLATFORM_MANIFESTO.md",
    "AUTHOR_DEDICATION.md",
    "BILING.md",
    "CLIMATE_CLI_REFERENCE.md",
    "CLIMATE_DOCUMENTATION_INDEX.md",
    "CLIMATE_JS_SDK_REFERENCE.md",
    "CLIMATE_MODULE_COMPLETE_GUIDE.md",
    "CLIMATE_POSTGRESQL_INTEGRATION.md",
    "CLIMATE_PYTHON_SDK_REFERENCE.md",
    "CLIMATE_WEB_DASHBOARD_REFERENCE.md",
    "INDUSTRIAL_MODULES_DATABASE_INTEGRATION.md",
    "AQPU_REFERENCE_DESIGN_V1.md",
    "OPEN_AQPU_ISA_V1_PUBLIC.md",
    "SOVEREIGN_KIT_V1_SPEC.md",
    "POINCARE_ENGINE_SPEC.md",
    "PHARMA_ENGINE_TECHNICAL_DESCRIPTION.md",
    "VITA_ENGINE.MD",
    "UIT_INDUSTRIAL_MODULE.md",
    "NATO_STANAG_COMPATIBILITY.md",
    "AUTHENTICATION_SYSTEM_DESIGN.md",
    "CHIEF_ARCHITECT_PARTNERSHIP_COVENANT.md",
    "CTO_ARCHITECTURAL_DECISION_RECORD.md",
    "COMPLIANCE_MATRIX_SPEC_VS_CODE.md",
    "DEPLOYMENT_OPTIONS_UPDATE.md",
    "DOCTRINE_O1_EXPONENTIAL_BARRIER.md",
    "QUANTUM_CREDITS_TZ.md"
)

# Files to MOVE to archive (reports, audits, analysis, fixes, etc.)
$moveFiles = Get-ChildItem -Path $docsPath -File -Filter "*.md" | Where-Object {
    $name = $_.Name
    # Skip if in keep list
    if ($keepFiles -contains $name) {
        return $false
    }
    
    # Move if filename contains these keywords
    $archiveKeywords = @(
        "AUDIT", "REPORT", "ANALYSIS", "REVIEW", "FIX", "VERIFICATION",
        "TEST.*RESULT", "COMPLETION", "ROADMAP", "BENCHMARK", "STATUS",
        "DIAGNOSTIC", "INVESTIGATION", "IMPLEMENTATION", "SUMMARY",
        "EVIDENCE", "CONTRADICTIONS", "RECOVERY", "ERRORS"
    )
    
    foreach ($keyword in $archiveKeywords) {
        if ($name -match $keyword) {
            return $true
        }
    }
    
    return $false
}

# Move files
$movedCount = 0
foreach ($file in $moveFiles) {
    $sourcePath = $file.FullName
    $destPath = Join-Path $archivePath $file.Name
    
    # Skip if already exists in archive
    if (Test-Path $destPath) {
        Write-Host "Skipping (already in archive): $($file.Name)" -ForegroundColor Yellow
        continue
    }
    
    Move-Item -Path $sourcePath -Destination $destPath -Force
    Write-Host "Moved: $($file.Name)" -ForegroundColor Cyan
    $movedCount++
}

Write-Host "`n========================================" -ForegroundColor Green
Write-Host "ARCHIVE CLEANUP COMPLETE" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host "Files moved to archive: $movedCount" -ForegroundColor Green
Write-Host "Archive location: $archivePath" -ForegroundColor Green
Write-Host ""
Write-Host "Files kept in docs root: $($keepFiles.Count)" -ForegroundColor Green
Write-Host "========================================`n" -ForegroundColor Green
