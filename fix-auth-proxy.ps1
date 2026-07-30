# A.B.S.O.L.U.T.E. Auth Proxy Fix Script
# Fixes 404 on /api/v1/auth/login by rebuilding frontend with correct next.config.ts

Write-Host "🔧 Step 1: Stopping all containers..." -ForegroundColor Yellow
docker compose down

Write-Host "🔧 Step 2: Rebuilding 'web' frontend with --no-cache..." -ForegroundColor Yellow
docker compose build --no-cache web

Write-Host "🔧 Step 3: Starting 'web' container in background..." -ForegroundColor Yellow
docker compose up -d web

Write-Host "🔍 Step 4: Checking if rewrite rules are loaded..." -ForegroundColor Green
$logs = docker logs absolute-web 2>&1 | Select-String "rewrites|next.config"
if ($logs) {
    Write-Host "✅ Success: Rewrite rules detected in logs" -ForegroundColor Green
    Write-Host $logs
} else {
    Write-Host "⚠️  Warning: No rewrite logs found — check if container is healthy" -ForegroundColor Yellow
}

Write-Host "\n🚀 Done. Try logging in at http://localhost:3000/login" -ForegroundColor Cyan
