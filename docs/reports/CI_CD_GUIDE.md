# 🔧 LOCAL CI/CD PIPELINE - SECRET PROJECT

**A.B.S.O.L.U.T.E. Local CI/CD System**  
**NO GITHUB - Fully Local/Private**

---

## 📋 OVERVIEW

This CI/CD pipeline is **100% local** - no external services, no GitHub, no cloud.

### Components:
1. **ci_pipeline.py** - Main CI/CD orchestrator
2. **scripts/pre-commit.ps1** - Pre-commit hook (PowerShell)
3. **.git/hooks/pre-commit.sh** - Pre-commit hook (Bash)
4. **ci_reports/** - Generated reports (local only)

---

## 🚀 USAGE

### Option 1: Run Full Pipeline

```bash
# Run everything: tests + build + deploy + report
python ci_pipeline.py --full
```

### Option 2: Run Tests Only

```bash
# Run tests and code quality checks
python ci_pipeline.py --test
```

### Option 3: Build Docker Only

```bash
# Build Docker image
python ci_pipeline.py --build
```

### Option 4: Deploy Only

```bash
# Deploy to local environment
python ci_pipeline.py --deploy
```

### Option 5: Generate Report Only

```bash
# Generate CI/CD report from last run
python ci_pipeline.py --report
```

---

## 📊 PIPELINE STAGES

### Stage 1: Tests
- ✅ Unit tests (test_p1_*.py)
- ✅ Integration tests
- ✅ Performance tests
- ✅ Load tests

### Stage 2: Code Quality
- ✅ Syntax check (py_compile)
- ✅ Security audit (pip-audit)
- ✅ Import validation

### Stage 3: Docker Build
- ✅ Build Docker image
- ✅ Tag with timestamp
- ✅ Store locally

### Stage 4: Deploy
- ✅ Stop existing services
- ✅ Start new services (docker-compose)
- ✅ Health check
- ✅ Verify deployment

### Stage 5: Report
- ✅ Generate JSON report
- ✅ Save to ci_reports/
- ✅ Print summary

---

## 🔒 PRE-COMMIT HOOK

### PowerShell (Windows):

```powershell
# Run before each commit
.\scripts\pre-commit.ps1

# Or configure Git to run automatically
git config core.hooksPath .git/hooks
```

### Bash (Linux/Mac):

```bash
# Make executable
chmod +x .git/hooks/pre-commit.sh

# Copy to Git hooks
cp .git/hooks/pre-commit.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

### What It Checks:
1. ✅ Syntax errors (py_compile)
2. ✅ Unit tests (pytest)
3. ✅ Import errors

### If Tests Fail:
```
ERROR: Unit tests failed!
Commit aborted.
```

**Commit is BLOCKED** until tests pass.

---

## 📁 FILE STRUCTURE

```
A.B.S.O.L.U.T.E/
├── ci_pipeline.py              # Main CI/CD script
├── scripts/
│   └── pre-commit.ps1          # Pre-commit hook (PowerShell)
├── .git/hooks/
│   └── pre-commit.sh           # Pre-commit hook (Bash)
├── ci_reports/                  # Generated reports (auto-created)
│   ├── ci_report_20260515_143022.json
│   └── ci_report_20260515_150045.json
└── CI_CD_GUIDE.md              # This file
```

---

## 📊 REPORT FORMAT

Reports are saved to `ci_reports/` in JSON format:

```json
{
  "timestamp": "2026-05-15T14:30:22.123456",
  "pipeline_version": "1.0.0",
  "project": "A.B.S.O.L.U.T.E. (SECRET)",
  "stages": {
    "tests": [true, {"unit_tests": {"passed": 29}}],
    "code_quality": [true, {"lint": {"passed": true}}],
    "build": [true, {"image": "absolute-quantum:latest"}],
    "deploy": [true, {"status": "deployed"}]
  },
  "overall_status": "success"
}
```

---

## 🔧 CUSTOMIZATION

### Modify Test Suite:

Edit `ci_pipeline.py`, function `step_tests()`:

```python
# Add your test files
success, stdout, stderr = run_command(
    "python -m pytest tests/your_new_tests.py -v"
)
```

### Modify Code Quality Checks:

Edit `ci_pipeline.py`, function `step_code_quality()`:

```python
# Add custom checks
success, stdout, stderr = run_command(
    "python -m pylint api/"
)
```

### Modify Docker Build:

Edit `ci_pipeline.py`, function `step_build_docker()`:

```python
# Change Dockerfile or image name
success, stdout, stderr = run_command(
    f"docker build -t your-image:tag -f YourDockerfile ."
)
```

---

## 🎯 WORKFLOW

### Daily Development:

```bash
# 1. Make changes to code
# 2. Run pre-commit hook (automatic or manual)
.\scripts\pre-commit.ps1

# 3. If tests pass, commit
git add .
git commit -m "Your message"
```

### Before Deployment:

```bash
# Run full pipeline
python ci_pipeline.py --full

# Check report
cat ci_reports/ci_report_*.json

# If all pass, deployment is ready
```

### Continuous Integration:

```bash
# Run tests every hour (Windows Task Scheduler)
python ci_pipeline.py --test --report

# Or run on file change (use watchdog)
pip install watchdog
python -m watchdog.watch ci_pipeline.py --test
```

---

## 📈 MONITORING

### View Reports:

```powershell
# List all reports
Get-ChildItem ci_reports/ | Sort-Object Name -Descending

# View latest report
Get-Content (Get-ChildItem ci_reports/*.json | Sort-Object Name -Descending | Select-Object -First 1).FullName | ConvertFrom-Json | Format-List
```

### Check Pipeline Status:

```bash
# Quick check
python ci_pipeline.py --test

# If exit code 0: All tests pass
# If exit code 1: Tests failed
```

---

## 🔒 SECURITY

### Local Only:
- ✅ No external services
- ✅ No GitHub integration
- ✅ No cloud storage
- ✅ All data stays local

### Secrets:
- ✅ Use `.env` file for secrets
- ✅ Never commit `.env`
- ✅ Git hooks prevent accidental commits

### Reports:
- ✅ Stored locally in `ci_reports/`
- ✅ Can be added to `.gitignore`
- ✅ No sensitive data in reports

---

## 🐛 TROUBLESHOOTING

### Issue: Tests fail in CI but pass locally

**Solution:**
```bash
# Clean Python cache
find . -type d -name __pycache__ -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Run tests again
python ci_pipeline.py --test
```

### Issue: Docker build fails

**Solution:**
```bash
# Check Docker is running
docker info

# Clean Docker cache
docker system prune -a

# Rebuild
python ci_pipeline.py --build
```

### Issue: Deploy fails

**Solution:**
```bash
# Check existing services
docker-compose ps

# Stop all services
docker-compose down

# Remove volumes (WARNING: deletes data)
docker-compose down -v

# Deploy again
python ci_pipeline.py --deploy
```

---

## 📋 BEST PRACTICES

### 1. Run Tests Before Every Commit

```bash
.\scripts\pre-commit.ps1
```

### 2. Run Full Pipeline Before Deployment

```bash
python ci_pipeline.py --full
```

### 3. Keep Reports for History

```bash
# Don't delete ci_reports/
# Archive old reports monthly
```

### 4. Monitor Pipeline Success Rate

```powershell
# Count successful vs failed runs
$reports = Get-ChildItem ci_reports/*.json
$success = ($reports | Select-String '"overall_status": "success"' | Measure-Object).Count
$failed = ($reports | Select-String '"overall_status": "failed"' | Measure-Object).Count
Write-Host "Success: $success, Failed: $failed"
```

### 5. Automate with Task Scheduler

```powershell
# Run tests every hour
$action = New-ScheduledTaskAction -Execute "python" -Argument "ci_pipeline.py --test"
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "ABSOLUTE-CI" -Action $action -Trigger $trigger
```

---

## 🎯 NEXT STEPS

### Future Enhancements:
- [ ] Add email notifications on failure
- [ ] Integrate with local GitLab (if available)
- [ ] Add performance regression detection
- [ ] Add automated rollback on deploy failure
- [ ] Add test coverage reporting

---

**CI/CD System Status:** ✅ **READY**  
**Security Level:** 🔒 **LOCAL ONLY - NO EXTERNAL SERVICES**  
**Project Classification:** 🚨 **SECRET**
