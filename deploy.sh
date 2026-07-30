#!/bin/bash
# A.B.S.O.L.U.T.E. - Production Deployment Script
# RealityForge Ω-7 MAXIMA

set -e

echo "============================================================"
echo "🚀 A.B.S.O.L.U.T.E. - Production Deployment"
echo "============================================================"

# Configuration
APP_NAME="realityforge-absolute"
RAILWAY_PROJECT="realityforge-absolute"

# Step 1: Verify tests pass
echo ""
echo "📋 Step 1: Running tests..."
python -m pytest tests/ -q --tb=no
if [ $? -eq 0 ]; then
    echo "✅ All tests passed"
else
    echo "❌ Tests failed! Aborting deployment."
    exit 1
fi

# Step 2: Check Railway CLI
echo ""
echo "📋 Step 2: Checking Railway CLI..."
if ! command -v railway &> /dev/null; then
    echo "❌ Railway CLI not found. Install with: npm i -g @railway/cli"
    exit 1
fi
echo "✅ Railway CLI found"

# Step 3: Login to Railway
echo ""
echo "📋 Step 3: Logging in to Railway..."
railway login

# Step 4: Initialize or link project
echo ""
echo "📋 Step 4: Setting up project..."
if railway link --project $RAILWAY_PROJECT 2>/dev/null; then
    echo "✅ Project linked"
else
    echo "Creating new project..."
    railway init --name $APP_NAME
fi

# Step 5: Deploy
echo ""
echo "📋 Step 5: Deploying to Railway..."
railway up

# Step 6: Get deployment URL
echo ""
echo "📋 Step 6: Getting deployment URL..."
DEPLOY_URL=$(railway domain 2>/dev/null || echo "Check Railway dashboard")
echo "✅ Deployed to: $DEPLOY_URL"

# Step 7: Verify deployment
echo ""
echo "📋 Step 7: Verifying deployment..."
sleep 10
curl -f "https://$DEPLOY_URL/health" || echo "⚠️  Health check failed, check Railway logs"

echo ""
echo "============================================================"
echo "✅ Deployment Complete!"
echo "📍 URL: https://$DEPLOY_URL"
echo "📚 API Docs: https://$DEPLOY_URL/docs"
echo "❤️  Mission: 60% to Come Back Alive Foundation"
echo "============================================================"
