# test-login.ps1
$Body = @{ user_id = "admin"; password = "Admin123!" } | ConvertTo-Json
Write-Host "→ Testing POST http://localhost:8000/api/v1/auth/login" -ForegroundColor Green
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/auth/login" -Method POST -ContentType "application/json" -Body $Body
