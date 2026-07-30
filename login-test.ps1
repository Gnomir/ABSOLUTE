# login-test.ps1
$Body = @{ user_id = "admin"; password = "Admin123!" } | ConvertTo-Json
Write-Host "Sending login request..." -ForegroundColor Green
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/auth/login" -Method POST -ContentType "application/json" -Body $Body
