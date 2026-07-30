# Second pass - move remaining analysis/report files

$docsPath = "e:\A.B.S.O.L.U.T.E\docs"
$archivePath = "e:\A.B.S.O.L.U.T.E\docs\archive"

# Additional files to move
$filesToMove = @(
    "AMPLITUDE_CORRELATION_EXPERIMENT_REAL_HARDWARE_RESULTS.md",
    "AMPLITUDE_CORRELATION_EXPERIMENT_RESULTS.md",
    "MATEMATYCHNYI_PARADYGMALNYI_ZSUV_ANALIZ.md",
    "MILITARY_ENGINE_2.0_REVOLUTIONARY_ACHIEVEMENTS.md",
    "SCIENTIFIC_ACHIEVEMENTS_AI_SCHOOL.md",
    "SCIENTIFIC_LANCEDB_INTEGRATION_SECRET.md",
    "SCIENTIFIC_MICRO_ARCHITECTURE_CORRELATION_EXPERIMENT.md",
    "test_quantum_mathematical_foundation.md",
    "VITA_ENGINE_2.0_REVOLUTIONARY_ARCHITECTURE.md",
    "LANCEDB_INTEGRATION_COMPLETE.md",
    "PHASE3_REAL_TASKS.md",
    "TECHNICAL_SPECIFICATION_ARCHITECTURAL_IMPROVEMENTS.md",
    "CIRCUIT_BREAKER_HTTP_INTEGRATION_AND_THREAD_SAFETY.md",
    "CIRCUIT_BREAKER_PROMETHEUS_INTEGRATION.md",
    "IEEE_PAPER_DRAFT.md",
    "IEEE_TRANSACTIONS_MANUSCRIPT.md",
    "presentation_regime_transitions.md",
    "BRAVE1_APPLICATION.md",
    "AI_TO_AI_QUANTUM_SCHOOL.md",
    "ABSOLUTE_PHARMA_ESSAY_2026_05_05.md",
    "A.B.S.O.L.U.T.E_Academic_Essay.pdf.md",
    "A.B.S.O.L.U.T.E_Academic_Essay_Enhanced.pdf.md",
    "A.B.S.O.L.U.T.E_Academic_Essay_Final.pdf.md",
    "A.B.S.O.L.U.T.E_Pharma_Pitch_Deck.pdf.md"
)

$movedCount = 0
foreach ($fileName in $filesToMove) {
    $sourcePath = Join-Path $docsPath $fileName
    $destPath = Join-Path $archivePath $fileName
    
    if (Test-Path $sourcePath) {
        if (Test-Path $destPath) {
            Write-Host "Skipping (already archived): $fileName" -ForegroundColor Yellow
        } else {
            Move-Item -Path $sourcePath -Destination $destPath -Force
            Write-Host "Moved: $fileName" -ForegroundColor Cyan
            $movedCount++
        }
    }
}

Write-Host "`n========================================" -ForegroundColor Green
Write-Host "SECOND PASS COMPLETE" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host "Additional files moved: $movedCount" -ForegroundColor Green
Write-Host "========================================`n" -ForegroundColor Green
