# test-auth-me.ps1
$Body = @{ user_id = "admin"; password = "Admin123!" } | ConvertTo-Json
Write-Host "→ Step 1: Logging in..." -ForegroundColor Green
try {
    $LoginResponse = Invoke-RestMethod -Uri "http://localhost:8000/auth/login" -Method POST -ContentType "application/json" -Body $Body -ErrorAction Stop
    Write-Host "✅ Login succeeded" -ForegroundColor Green
} catch {
    Write-Host "❌ Login failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "→ Step 2: Calling /auth/me with session cookies..." -ForegroundColor Green
try {
    # Use same session (cookies are auto-included by PowerShell)
    $MeResponse = Invoke-RestMethod -Uri "http://localhost:8000/auth/me" -Method GET -ErrorAction Stop
    Write-Host "✅ /auth/me succeeded:" -ForegroundColor Green
    $MeResponse | Format-List
} catch {
    Write-Host "❌ /auth/me failed: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        Write-Host "→ Status: $($_.Exception.Response.StatusCode)" -ForegroundColor Yellow
    }
}
