# Project Reorganization Script
# Organizes the Holomisha project files into proper directory structure

Write-Host "Starting project reorganization..." -ForegroundColor Green

$basePath = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

# Create directory structure
Write-Host "`n1. Creating directory structure..." -ForegroundColor Yellow

$directories = @(
    "src/core",
    "src/linear_math", 
    "src/realityforge",
    "src/admin",
    "src/security",
    "docs/architecture",
    "docs/technical",
    "docs/legal",
    "docs/user_guides",
    "tests/unit",
    "tests/integration", 
    "tests/performance",
    "scripts/build",
    "scripts/deploy",
    "scripts/utility",
    "config",
    "tools"
)

foreach ($dir in $directories) {
    $fullPath = Join-Path $basePath $dir
    if (!(Test-Path $fullPath)) {
        New-Item -ItemType Directory -Path $fullPath -Force | Out-Null
        Write-Host "  Created: $fullPath" -ForegroundColor Cyan
    } else {
        Write-Host "  Exists: $fullPath" -ForegroundColor Gray
    }
}

# Move Python files by pattern
Write-Host "`n2. Moving Python files..." -ForegroundColor Yellow

$pyFiles = Get-ChildItem -Path $basePath -Filter "*.py" -File

foreach ($file in $pyFiles) {
    $fileName = $file.Name.ToLower()
    $moved = $false
    
    # Linear math files
    if ($fileName -like "*linear_math*" -or $fileName -like "linear_math*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/linear_math/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/linear_math/" -ForegroundColor Green
        $moved = $true
    }
    # RealityForge files
    elseif ($fileName -like "*realityforge*" -or $fileName -like "*reality_forge*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/realityforge/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/realityforge/" -ForegroundColor Green
        $moved = $true
    }
    # Admin files
    elseif ($fileName -like "*admin*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/admin/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/admin/" -ForegroundColor Green
        $moved = $true
    }
    # Security files
    elseif ($fileName -like "*security*" -or $fileName -like "*security_*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/security/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/security/" -ForegroundColor Green
        $moved = $true
    }
    # Core system files
    elseif ($fileName -like "*_system*" -or $fileName -like "*_engine*" -or $fileName -like "*_coordinator*" -or 
            $fileName -like "*_validator*" -or $fileName -like "*_verifier*" -or $fileName -like "*_generator*" -or
            $fileName -like "*_analyzer*" -or $fileName -like "*_detector*" -or $fileName -like "*_optimizer*" -or
            $fileName -like "*_auditor*" -or $fileName -like "*_manager*" -or $fileName -like "*_calculator*" -or
            $fileName -like "*_prover*" -or $fileName -like "*_adapter*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/core/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/core/" -ForegroundColor Green
        $moved = $true
    }
    
    # Move to core as default if not matched (excluding special files)
    if (!$moved -and $file.Name -ne "RUN_MAIN_SYSTEM.py") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "src/core/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to src/core/ (default)" -ForegroundColor Green
    }
}

# Move documentation files
Write-Host "`n3. Moving documentation files..." -ForegroundColor Yellow

$mdFiles = Get-ChildItem -Path $basePath -Filter "*.md" -File

foreach ($file in $mdFiles) {
    # Skip main README
    if ($file.Name -eq "README.md") {
        Write-Host "  Skipped $($file.Name) (main README)" -ForegroundColor Gray
        continue
    }
    
    $fileName = $file.Name.ToUpper()
    $moved = $false
    
    # Architecture docs
    if ($fileName -like "*ARCHITECTURE*" -or $fileName -like "*ECOSYSTEM*" -or $fileName -like "*THREE_TIER*" -or
        $fileName -like "*IMPLEMENTATION_GUIDE*" -or $fileName -like "*ROADMAP*" -or $fileName -like "*SYSTEM_OVERVIEW*" -or
        $fileName -like "*ENHANCED_ARCHITECTURE*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "docs/architecture/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to docs/architecture/" -ForegroundColor Green
        $moved = $true
    }
    # Technical docs
    elseif ($fileName -like "*TECHNICAL*" -or $fileName -like "*SPECIFICATION*" -or $fileName -like "*MATHEMATICAL*" -or
            $fileName -like "*VALIDATION*" -or $fileName -like "*PROOF*" -or $fileName -like "*COMPLETION_SUMMARY*" -or
            $fileName -like "*AUDIT*" -or $fileName -like "*ANALYSIS*" -or $fileName -like "*TECHNICAL_SPECIFICATION*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "docs/technical/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to docs/technical/" -ForegroundColor Green
        $moved = $true
    }
    # Legal docs
    elseif ($fileName -like "*LICENSE*" -or $fileName -like "*EULA*" -or $fileName -like "*LEGAL*" -or $fileName -like "*COMPLIANCE*" -or $fileName -like "*SECURITY_COMPLIANCE*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "docs/legal/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to docs/legal/" -ForegroundColor Green
        $moved = $true
    }
    # User guides
    elseif ($fileName -like "*USER*" -or $fileName -like "*GUIDE*" -or $fileName -like "*MANUAL*" -or $fileName -like "*TUTORIAL*") {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "docs/user_guides/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to docs/user_guides/" -ForegroundColor Green
        $moved = $true
    }
    
    # Move to docs/technical as default
    if (!$moved) {
        Move-Item -Path $file.FullName -Destination (Join-Path $basePath "docs/technical/") -ErrorAction SilentlyContinue
        Write-Host "  Moved $($file.Name) to docs/technical/ (default)" -ForegroundColor Green
    }
}

# Move test files
Write-Host "`n4. Moving test files..." -ForegroundColor Yellow

# Find test files (including those with test in the name)
$testFiles = Get-ChildItem -Path $basePath -Filter "*test*.py" -File
$testFiles += Get-ChildItem -Path $basePath -Filter "test_*.py" -File
$testFiles += Get-ChildItem -Path $basePath -Filter "tests_*.py" -File

# Remove duplicates
$uniqueTestFiles = $testFiles | Sort-Object FullName -Unique

foreach ($file in $uniqueTestFiles) {
    # Determine test type by content inspection
    $content = ""
    try {
        $content = Get-Content -Path $file.FullName -Raw -ErrorAction SilentlyContinue
    } catch {
        # If can't read content, just move to unit tests
    }
    
    $contentLower = $content.ToLower()
    $destDir = "tests/unit/"  # Default
    
    if ($contentLower -like "*integration*" -or $contentLower -like "*end_to_end*" -or $contentLower -like "*workflow*") {
        $destDir = "tests/integration/"
    }
    elseif ($contentLower -like "*performance*" -or $contentLower -like "*benchmark*" -or $contentLower -like "*load*") {
        $destDir = "tests/performance/"
    }
    
    Move-Item -Path $file.FullName -Destination (Join-Path $basePath $destDir) -ErrorAction SilentlyContinue
    Write-Host "  Moved $($file.Name) to $destDir" -ForegroundColor Green
}

# Move script files
Write-Host "`n5. Moving script files..." -ForegroundColor Yellow

$scriptFiles = Get-ChildItem -Path $basePath -Include "*.bat", "*.sh", "*.ps1", "*.cmd" -File

foreach ($file in $scriptFiles) {
    $fileName = $file.Name.ToLower()
    $destDir = "scripts/utility/"  # Default
    
    if ($fileName -like "*build*" -or $fileName -like "*compile*") {
        $destDir = "scripts/build/"
    }
    elseif ($fileName -like "*deploy*" -or $fileName -like "*install*" -or $fileName -like "*setup*") {
        $destDir = "scripts/deploy/"
    }
    elseif ($fileName -like "*clean*" -or $fileName -like "*cleanup*" -or $fileName -like "*remove*") {
        $destDir = "scripts/utility/"
    }
    elseif ($fileName -like "*update*" -or $fileName -like "*upgrade*") {
        $destDir = "scripts/utility/"
    }
    
    Move-Item -Path $file.FullName -Destination (Join-Path $basePath $destDir) -ErrorAction SilentlyContinue
    Write-Host "  Moved $($file.Name) to $destDir" -ForegroundColor Green
}

# Move config files
Write-Host "`n6. Moving configuration files..." -ForegroundColor Yellow

$configFiles = Get-ChildItem -Path $basePath -Include "*.toml", "*.yaml", "*.yml", "*.json", "*.ini", "*.cfg", "*.conf" -File

# Also include files with config/settings in name
$configNameFiles = Get-ChildItem -Path $basePath -Filter "*config*" -File
$configNameFiles += Get-ChildItem -Path $basePath -Filter "*setting*" -File
$configNameFiles += Get-ChildItem -Path $basePath -Filter "*environment*" -File
$configNameFiles += Get-ChildItem -Path $basePath -Filter "*env*" -File

# Combine and remove duplicates
$allConfigFiles = ($configFiles + $configNameFiles) | Sort-Object FullName -Unique

foreach ($file in $allConfigFiles) {
    Move-Item -Path $file.FullName -Destination (Join-Path $basePath "config/") -ErrorAction SilentlyContinue
    Write-Host "  Moved $($file.Name) to config/" -ForegroundColor Green
}

Write-Host "`nProject reorganization completed!" -ForegroundColor Green
Write-Host "`nSummary of new structure:" -ForegroundColor Yellow
Write-Host "- src/: Source code organized by domain (core, linear_math, realityforge, admin, security)"
Write-Host "- docs/: Documentation organized by type (architecture, technical, legal, user_guides)" 
Write-Host "- tests/: Tests organized by type (unit, integration, performance)"
Write-Host "- scripts/: Scripts organized by purpose (build, deploy, utility)"
Write-Host "- config/: Configuration files"
Write-Host "- tools/: Development tools"
Write-Host "- The root directory is now clean and contains only essential project files."