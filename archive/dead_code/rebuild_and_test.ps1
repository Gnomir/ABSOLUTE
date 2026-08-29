# PowerShell Script: Rebuild and Test Infinite Redirect Loop Fix
# Usage: .\rebuild_and_test.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Rebuilding Docker with Redirect Fix" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Stop existing containers
Write-Host "[1/4] Stopping existing containers..." -ForegroundColor Yellow
docker-compose down
Write-Host "✓ Containers stopped" -ForegroundColor Green
Write-Host ""

# Step 2: Rebuild with fix
Write-Host "[2/4] Rebuilding web-platform container..." -ForegroundColor Yellow
docker-compose build web
Write-Host "✓ Web container rebuilt" -ForegroundColor Green
Write-Host ""

# Step 3: Start containers
Write-Host "[3/4] Starting all containers..." -ForegroundColor Yellow
docker-compose up -d
Write-Host "✓ Containers started" -ForegroundColor Green
Write-Host ""

# Step 4: Show logs
Write-Host "[4/4] Waiting for services to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 5
Write-Host ""

# Check container status
Write-Host "Container Status:" -ForegroundColor Cyan
docker-compose ps
Write-Host ""

# Show web container logs
Write-Host "Web Container Logs (last 20 lines):" -ForegroundColor Cyan
docker-compose logs --tail=20 web
Write-Host ""

Write-Host "========================================" -ForegroundColor Green
Write-Host "✅ REBUILD COMPLETE" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "Test the fix:" -ForegroundColor Cyan
Write-Host "  • Open: http://localhost:3000" -ForegroundColor White
Write-Host "  • Open: http://localhost:3000/compute" -ForegroundColor White
Write-Host "  • Open browser console (F12) to check for errors" -ForegroundColor White
Write-Host ""
Write-Host "What to expect:" -ForegroundColor Cyan
Write-Host "  ✅ Pages load normally (no infinite refresh)" -ForegroundColor Green
Write-Host "  ✅ Single redirect to /login if unauthenticated" -ForegroundColor Green
Write-Host "  ✅ Console shows: 'Redirecting to login due to auth failure'" -ForegroundColor Green
Write-Host ""
Write-Host "View live logs:" -ForegroundColor Cyan
Write-Host "  docker-compose logs -f web" -ForegroundColor White
Write-Host ""
