# A.B.S.O.L.U.T.E. Pre-commit Hook (PowerShell)
# SECRET PROJECT - Runs tests before allowing commit
#
# Usage: Run manually before commit or integrate with Git
# .\scripts\pre-commit.ps1

Write-Host "`n======================================" -ForegroundColor Cyan
Write-Host "A.B.S.O.L.U.T.E. Pre-commit Hook" -ForegroundColor Cyan
Write-Host "SECRET PROJECT" -ForegroundColor Cyan
Write-Host "======================================`n" -ForegroundColor Cyan

$ErrorCount = 0

# Step 1: Syntax check
Write-Host "[1/3] Running syntax check..." -ForegroundColor Yellow
python -m py_compile api/gateway.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Syntax errors found!" -ForegroundColor Red
    $ErrorCount++
} else {
    Write-Host "Syntax check: PASS`n" -ForegroundColor Green
}

# Step 2: Unit tests
Write-Host "[2/3] Running unit tests..." -ForegroundColor Yellow
python -m pytest tests/test_p1_*.py -v --tb=short -q
if ($LASTEXITCODE -ne 0) {
    Write-Host "`nERROR: Unit tests failed!" -ForegroundColor Red
    Write-Host "Commit aborted." -ForegroundColor Red
    exit 1
} else {
    Write-Host "Unit tests: PASS`n" -ForegroundColor Green
}

# Step 3: Import check
Write-Host "[3/3] Checking imports..." -ForegroundColor Yellow
python -c "import api.gateway; import core.poincare_disk_metric"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Import errors found!" -ForegroundColor Red
    $ErrorCount++
} else {
    Write-Host "Import check: PASS`n" -ForegroundColor Green
}

# Summary
if ($ErrorCount -eq 0) {
    Write-Host "`n======================================" -ForegroundColor Green
    Write-Host "All checks passed! Committing..." -ForegroundColor Green
    Write-Host "======================================`n" -ForegroundColor Green
    exit 0
} else {
    Write-Host "`n======================================" -ForegroundColor Red
    Write-Host "Checks failed! Commit aborted." -ForegroundColor Red
    Write-Host "======================================`n" -ForegroundColor Red
    exit 1
}
