# PowerShell script to search for validation and hardware-related files
# Corrected syntax to avoid the .Name error

Write-Host "🔍 Searching for validation and hardware-related files..." -ForegroundColor Green
Write-Host "================================="

# Search for files containing validation-related terms
Write-Host "`n📁 Files containing 'validate' or 'validation':" -ForegroundColor Cyan
$validationFiles = Get-ChildItem -Path . -Recurse -Include "*.py", "*.md", "*.txt", "*.json", "*.yaml", "*.yml" | 
    Where-Object { $_.Name -match 'validate|validation|hardware|system|spec|config' }

foreach ($file in $validationFiles) {
    Write-Host "  $($file.FullName)" -ForegroundColor Yellow
}

Write-Host "`n🔍 Searching file contents for validation/hardware patterns..." -ForegroundColor Cyan

# Search for specific patterns in files
$searchPatterns = @('validate', 'validation', 'hardware', 'spec', 'system', 'gpu', 'cuda', 'performance')

foreach ($pattern in $searchPatterns) {
    Write-Host "`n📋 Files containing '$pattern':" -ForegroundColor White
    $filesWithPattern = Select-String -Path .\* -Pattern $pattern -Recurse -Include "*.py", "*.md", "*.txt", "*.json", "*.yaml", "*.yml" -List
    
    foreach ($match in $filesWithPattern) {
        Write-Host "  $($match.Path):$($match.LineNumber) - $($match.Line.Substring(0, [Math]::Min(100, $match.Line.Length)))" -ForegroundColor Gray
    }
}

Write-Host "`n✅ Search completed!" -ForegroundColor Green
Write-Host "================================="