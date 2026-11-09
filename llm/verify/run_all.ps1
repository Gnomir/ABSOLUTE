# AQUA-LLM Verification Launcher
# Запуск: .\llm\verify\run_all.ps1
# Сесія 205 | A.B.S.O.L.U.T.E.

$env:PYTHONIOENCODING = "utf-8"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $root ".venv\Scripts\python.exe"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  AQUA-LLM VERIFICATION SUITE" -ForegroundColor Cyan
Write-Host "  Session 205 | A.B.S.O.L.U.T.E." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Головний верифікатор
Write-Host "[1/2] Running empirical_verification.py..." -ForegroundColor Yellow
& $py "$root\llm\verify\empirical_verification.py"
$v1 = $LASTEXITCODE

Write-Host ""

# 2. Pytest suite
Write-Host "[2/2] Running pytest test_aqua_llm_pipeline.py..." -ForegroundColor Yellow
& $py -m pytest "$root\tests\unit\test_aqua_llm_pipeline.py" -v --tb=short 2>&1

$v2 = $LASTEXITCODE

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
if ($v1 -eq 0 -and $v2 -eq 0) {
    Write-Host "  ALL CHECKS PASSED ✅" -ForegroundColor Green
} else {
    Write-Host "  SOME CHECKS FAILED ❌  (v1=$v1, v2=$v2)" -ForegroundColor Red
}
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
