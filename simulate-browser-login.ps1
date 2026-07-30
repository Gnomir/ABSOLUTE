# simulate-browser-login.ps1
$Body = @{ user_id = "admin"; password = "Admin123!" } | ConvertTo-Json
Write-Host "→ Simulating browser POST to /api/v1/auth/login..." -ForegroundColor Green
try {
    $Response = Invoke-RestMethod `
        -Uri "http://localhost:3000/api/v1/auth/login" `
        -Method POST `
        -ContentType "application/json" `
        -Body $Body `
        -Headers @{
            "Accept" = "application/json, text/plain, */*"
            "Origin" = "http://localhost:3000"
            "Referer" = "http://localhost:3000/login"
        } `
        -ErrorAction Stop
    Write-Host "✅ SUCCESS: 200 OK from proxy" -ForegroundColor Green
    Write-Host "→ Response: $($Response | ConvertTo-Json -Depth 1)" -ForegroundColor White
} catch {
    Write-Host "❌ FAILED: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        Write-Host "→ Status code: $($_.Exception.Response.StatusCode)" -ForegroundColor Yellow
        Write-Host "→ Status description: $($_.Exception.Response.StatusDescription)" -ForegroundColor Yellow
    }
}
