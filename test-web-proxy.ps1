# test-web-proxy.ps1
$Body = @{ user_id = "admin"; password = "Admin123!" } | ConvertTo-Json
Write-Host "→ Testing proxy via http://localhost:3000/api/v1/auth/login" -ForegroundColor Green
try {
    $Response = Invoke-RestMethod -Uri "http://localhost:3000/api/v1/auth/login" -Method POST -ContentType "application/json" -Body $Body -ErrorAction Stop
    Write-Host "✅ SUCCESS: 200 OK from web proxy" -ForegroundColor Green
    Write-Host "→ Token type: $($Response.token_type)" -ForegroundColor White
} catch {
    Write-Host "❌ FAILED: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        Write-Host "→ Status code: $($_.Exception.Response.StatusCode)" -ForegroundColor Yellow
    }
}
