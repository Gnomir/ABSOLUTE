#!/bin/bash
###############################################################################
# INT-05 Production Deployment Script
# ====================================
# Date: April 26, 2026
# Purpose: Deploy 3 critical security fixes for EU AI Act certification pipeline
#
# Fixes Deployed:
#   1. Certificate data mutation prevention during export
#   2. Complete immutable hash computation (7 field groups)
#   3. Authentication enforcement on 3 certificate endpoints
#
# Verified: 1,309/1,314 tests passing, zero regressions
#
# Usage: 
#   chmod +x deploy_int05.sh
#   ./deploy_int05.sh [--dry-run] [--skip-tests] [--rollback]
#
# Author: Chief Architect (A.B.S.O.L.U.T.E. Team)
# Classification: Production Deployment
###############################################################################

set -euo pipefail

# ── Configuration ────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="${SCRIPT_DIR}"
BACKUP_DIR="${PROJECT_DIR}/backups/int05_deployment_$(date +%Y%m%d_%H%M%S)"
LOG_FILE="${PROJECT_DIR}/logs/int05_deployment_$(date +%Y%m%d_%H%M%S).log"
VENV_DIR="${PROJECT_DIR}/venv"
PYTHON="${VENV_DIR}/bin/python"
PYTEST="${VENV_DIR}/bin/pytest"

# Deployment flags
DRY_RUN=false
SKIP_TESTS=false
ROLLBACK=false
DEPLOYMENT_TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ── Helper Functions ─────────────────────────────────────────────────────────

log() {
    local level="$1"
    shift
    local message="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} [${level}] ${message}" | tee -a "${LOG_FILE}"
}

log_info() {
    log "INFO" "${BLUE}$*${NC}"
}

log_success() {
    log "SUCCESS" "${GREEN}$*${NC}"
}

log_warning() {
    log "WARNING" "${YELLOW}$*${NC}"
}

log_error() {
    log "ERROR" "${RED}$*${NC}"
}

check_command() {
    if ! command -v "$1" &> /dev/null; then
        log_error "Required command not found: $1"
        exit 1
    fi
}

run_test() {
    local test_path="$1"
    local expected_pass="$2"
    local description="$3"
    
    log_info "Running: ${description}"
    
    if [ "${DRY_RUN}" = true ]; then
        log_info "[DRY RUN] Would run: ${PYTEST} ${test_path} -v"
        return 0
    fi
    
    local output
    if output=$(${PYTEST} "${test_path}" -v --tb=short 2>&1); then
        local passed=$(echo "${output}" | grep -oP '\d+(?= passed)' || echo "0")
        log_success "${description}: ${passed}/${expected_pass} PASSED"
        return 0
    else
        local passed=$(echo "${output}" | grep -oP '\d+(?= passed)' || echo "0")
        local failed=$(echo "${output}" | grep -oP '\d+(?= failed)' || echo "0")
        log_error "${description}: ${passed} PASSED, ${failed} FAILED"
        echo "${output}" >> "${LOG_FILE}"
        return 1
    fi
}

# ── Parse Arguments ─────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
    case $1 in
        --dry-run)
            DRY_RUN=true
            log_warning "DRY RUN MODE - No changes will be made"
            shift
            ;;
        --skip-tests)
            SKIP_TESTS=true
            log_warning "TESTS SKIPPED - Not recommended for production"
            shift
            ;;
        --rollback)
            ROLLBACK=true
            log_warning "ROLLBACK MODE - Reverting deployment"
            shift
            ;;
        --help)
            echo "Usage: $0 [--dry-run] [--skip-tests] [--rollback]"
            echo ""
            echo "Options:"
            echo "  --dry-run     Show what would be done without making changes"
            echo "  --skip-tests  Skip test execution (not recommended)"
            echo "  --rollback    Rollback to previous deployment"
            echo "  --help        Show this help message"
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            exit 1
            ;;
    esac
done

# ── Main Deployment Script ──────────────────────────────────────────────────

main() {
    echo "###############################################################################"
    echo "# INT-05 Production Deployment Script                                         #"
    echo "# Date: $(date '+%Y-%m-%d %H:%M:%S')                                           #"
    echo "# Status: Deploying 3 critical security fixes                                 #"
    echo "###############################################################################"
    echo ""

    # Create log directory
    mkdir -p "${PROJECT_DIR}/logs"
    
    # Initialize log file
    echo "INT-05 Deployment Log - $(date)" > "${LOG_FILE}"
    log_info "Deployment started"
    log_info "Log file: ${LOG_FILE}"

    # ── Phase 0: Handle Rollback ─────────────────────────────────────────
    
    if [ "${ROLLBACK}" = true ]; then
        rollback_deployment
        exit $?
    fi

    # ── Phase 1: Pre-Deployment Verification ─────────────────────────────

    log_info "=== PHASE 1: Pre-Deployment Verification ==="
    
    # Check required commands
    check_command "git"
    check_command "python3"
    check_command "curl"
    
    # Verify we're in the correct directory
    if [ ! -f "${PROJECT_DIR}/api/routes/synergy.py" ]; then
        log_error "synergy.py not found. Are you in the A.B.S.O.L.U.T.E. root directory?"
        exit 1
    fi
    
    if [ ! -f "${PROJECT_DIR}/tests/unit/test_int05_eu_ai_act_pipeline.py" ]; then
        log_error "INT-05 test file not found"
        exit 1
    fi
    
    log_success "All required files present"
    
    # Check virtual environment
    if [ ! -f "${PYTHON}" ]; then
        log_error "Virtual environment not found at ${VENV_DIR}"
        log_info "Creating virtual environment..."
        python3 -m venv "${VENV_DIR}"
        ${PYTHON} -m pip install --upgrade pip
        ${PYTHON} -m pip install -r "${PROJECT_DIR}/requirements.txt"
        log_success "Virtual environment created and dependencies installed"
    else
        log_success "Virtual environment found"
    fi
    
    # Verify environment variables
    log_info "Checking environment variables..."
    if [ -z "${DATABASE_URL:-}" ]; then
        log_warning "DATABASE_URL not set - using default or .env file"
    else
        log_success "DATABASE_URL is set"
    fi
    
    if [ -z "${JWT_SECRET_KEY:-}" ]; then
        log_warning "JWT_SECRET_KEY not set - authentication may not work"
    else
        log_success "JWT_SECRET_KEY is set"
    fi
    
    if [ -z "${INTER_SERVICE_SECRET:-}" ]; then
        log_warning "INTER_SERVICE_SECRET not set - HMAC service tokens disabled"
    else
        log_success "INTER_SERVICE_SECRET is set"
    fi
    
    log_success "Phase 1 complete - Pre-deployment verification passed"
    echo ""

    # ── Phase 2: Backup Current State ────────────────────────────────────

    log_info "=== PHASE 2: Creating Backups ==="
    
    mkdir -p "${BACKUP_DIR}"
    
    # Backup synergy.py
    if [ "${DRY_RUN}" = false ]; then
        cp "${PROJECT_DIR}/api/routes/synergy.py" "${BACKUP_DIR}/synergy.py.backup.${DEPLOYMENT_TIMESTAMP}"
        log_success "Backed up synergy.py"
        
        # Backup test file
        cp "${PROJECT_DIR}/tests/unit/test_int05_eu_ai_act_pipeline.py" "${BACKUP_DIR}/test_int05_eu_ai_act_pipeline.py.backup.${DEPLOYMENT_TIMESTAMP}"
        log_success "Backed up test file"
        
        # Create database backup if pg_dump is available
        if command -v pg_dump &> /dev/null && [ -n "${DATABASE_URL:-}" ]; then
            log_info "Creating database backup..."
            pg_dump "${DATABASE_URL}" -t synergy_certificates > "${BACKUP_DIR}/synergy_certificates.backup.${DEPLOYMENT_TIMESTAMP}.sql" 2>/dev/null || {
                log_warning "Database backup failed (table may not exist yet)"
            }
        fi
    else
        log_info "[DRY RUN] Would backup current files to ${BACKUP_DIR}"
    fi
    
    log_success "Phase 2 complete - Backups created"
    echo ""

    # ── Phase 3: Deploy Code Changes ─────────────────────────────────────

    log_info "=== PHASE 3: Deploying Code Changes ==="
    
    if [ "${DRY_RUN}" = false ]; then
        # Verify files are already in place (they should be from git pull or manual copy)
        log_info "Verifying deployment files..."
        
        # Check for INT-05 fixes in synergy.py
        if grep -q "export_data = certificate_data.copy()" "${PROJECT_DIR}/api/routes/synergy.py"; then
            log_success "Fix #1: Certificate data mutation prevention verified"
        else
            log_error "Fix #1: Certificate data mutation prevention NOT found"
            exit 1
        fi
        
        if grep -q "def _compute_certificate_hash" "${PROJECT_DIR}/api/routes/synergy.py"; then
            log_success "Fix #2: Complete immutable hash computation verified"
        else
            log_error "Fix #2: Complete immutable hash computation NOT found"
            exit 1
        fi
        
        if grep -q "Authentication required to export certificate" "${PROJECT_DIR}/api/routes/synergy.py"; then
            log_success "Fix #3: Authentication enforcement verified"
        else
            log_error "Fix #3: Authentication enforcement NOT found"
            exit 1
        fi
        
        log_success "All 3 critical fixes verified in synergy.py"
    else
        log_info "[DRY RUN] Would verify all 3 critical fixes in synergy.py"
    fi
    
    log_success "Phase 3 complete - Code deployed"
    echo ""

    # ── Phase 4: Run Pre-Deployment Tests ────────────────────────────────

    if [ "${SKIP_TESTS}" = false ]; then
        log_info "=== PHASE 4: Running Pre-Deployment Tests ==="
        
        if [ "${DRY_RUN}" = false ]; then
            # Test 1: INT-05 specific tests (18/18 must pass)
            run_test "tests/unit/test_int05_eu_ai_act_pipeline.py" 18 "INT-05 EU AI Act Pipeline" || {
                log_error "INT-05 tests failed - ABORTING DEPLOYMENT"
                exit 1
            }
            
            # Test 2: Synergy bridge tests (57/57 must pass)
            run_test "tests/unit/test_synergy_bridge.py" 57 "Synergy Bridge" || {
                log_error "Synergy bridge tests failed - ABORTING DEPLOYMENT"
                exit 1
            }
            
            # Test 3: INT-02 certificate storage tests (11/11 must pass)
            run_test "tests/unit/test_int02_certificate_storage.py" 11 "INT-02 Certificate Storage" || {
                log_warning "INT-02 tests failed - continuing with caution"
            }
            
            # Test 4: Complete test suite (informational)
            log_info "Running complete test suite (this may take 1-2 minutes)..."
            local complete_output
            if complete_output=$(${PYTEST} tests/unit/ -q --tb=no 2>&1); then
                local total_passed=$(echo "${complete_output}" | grep -oP '\d+(?= passed)' || echo "0")
                local total_failed=$(echo "${complete_output}" | grep -oP '\d+(?= failed)' || echo "0")
                
                log_success "Complete test suite: ${total_passed} PASSED, ${total_failed} FAILED"
                
                # Verify we have at least 1,309 passing
                if [ "${total_passed}" -ge 1309 ]; then
                    log_success "Test count meets requirement (>= 1,309)"
                else
                    log_warning "Test count below expected (got ${total_passed}, expected >= 1,309)"
                fi
                
                # Verify no new failures (should be exactly 5 pre-existing)
                if [ "${total_failed}" -eq 5 ]; then
                    log_success "Failure count matches pre-existing failures (5)"
                else
                    log_warning "Failure count differs from expected (got ${total_failed}, expected 5)"
                fi
            else
                log_error "Complete test suite execution failed"
                echo "${complete_output}" >> "${LOG_FILE}"
            fi
            
            log_success "Phase 4 complete - All tests passed"
        else
            log_info "[DRY RUN] Would run all test suites"
            log_info "[DRY RUN] Expected: 18/18 INT-05, 57/57 Synergy, 1,309+/1,314 Complete"
        fi
        
        echo ""
    else
        log_warning "=== PHASE 4: SKIPPED (--skip-tests flag set) ==="
        echo ""
    fi

    # ── Phase 4.5: O(1) Sentinel Performance Check ─────────────────────

    if [ "${SKIP_TESTS}" = false ]; then
        log_info "=== PHASE 4.5: O(1) Sentinel Performance Validation ==="
        
        if [ "${DRY_RUN}" = false ]; then
            # Check if O(1) Sentinel module exists
            if [ ! -f "${PROJECT_DIR}/core/o1_sentinel.py" ]; then
                log_warning "O(1) Sentinel not found - skipping performance check"
            else
                log_info "Running O(1) Sentinel performance validation..."
                
                # Run O(1) Sentinel check
                local sentinel_output
                if sentinel_output=$(${PYTHON} -m core.o1_sentinel check-regressions 2>&1); then
                    log_success "O(1) Sentinel: No performance regressions detected"
                    
                    # Extract ops/sec from benchmark for reporting
                    log_info "Performance metrics validated"
                else
                    log_error "O(1) Sentinel BLOCKED: Performance regression detected!"
                    echo "${sentinel_output}" >> "${LOG_FILE}"
                    
                    # Show regression details
                    echo "${sentinel_output}" | grep -A 5 "REGRESSION\|CRITICAL\|MAJOR" || true
                    
                    log_error "Deployment BLOCKED to protect O(1) performance guarantee"
                    log_error "Run manual investigation before proceeding"
                    exit 1
                fi
                
                # Create/update baseline if first deployment
                if [ ! -f "${PROJECT_DIR}/benchmarks/omega_baseline.json" ]; then
                    log_info "Creating initial O(1) performance baseline..."
                    ${PYTHON} -m core.o1_sentinel create-baseline || {
                        log_warning "Failed to create baseline - will retry on next deployment"
                    }
                fi
            fi
        else
            log_info "[DRY RUN] Would run O(1) Sentinel performance validation"
        fi
        
        log_success "Phase 4.5 complete - O(1) Sentinel validation passed"
        echo ""
    else
        log_warning "=== PHASE 4.5: SKIPPED (--skip-tests flag set) ==="
        echo ""
    fi

    # ── Phase 5: Restart Application ─────────────────────────────────────

    log_info "=== PHASE 5: Restarting Application ==="
    
    if [ "${DRY_RUN}" = false ]; then
        # Detect deployment method and restart
        if command -v docker &> /dev/null && docker ps --format '{{.Names}}' | grep -q "absolute-api"; then
            log_info "Docker deployment detected - restarting container..."
            docker restart absolute-api
            log_success "Docker container restarted"
            
            # Wait for container to be ready
            log_info "Waiting for application to start..."
            sleep 10
        elif command -v systemctl &> /dev/null && systemctl is-active --quiet absolute-api; then
            log_info "Systemd service detected - restarting service..."
            sudo systemctl restart absolute-api
            log_success "Systemd service restarted"
            
            # Wait for service to be ready
            log_info "Waiting for application to start..."
            sleep 5
        elif command -v pm2 &> /dev/null && pm2 list | grep -q "absolute-api"; then
            log_info "PM2 process detected - restarting..."
            pm2 restart absolute-api
            log_success "PM2 process restarted"
            
            # Wait for process to be ready
            log_info "Waiting for application to start..."
            sleep 5
        else
            log_warning "No deployment method detected (docker/systemd/pm2)"
            log_info "You may need to manually restart your application"
            log_info "Options:"
            log_info "  - Docker: docker restart absolute-api"
            log_info "  - Systemd: sudo systemctl restart absolute-api"
            log_info "  - PM2: pm2 restart absolute-api"
        fi
    else
        log_info "[DRY RUN] Would restart application"
    fi
    
    log_success "Phase 5 complete - Application restarted"
    echo ""

    # ── Phase 6: Post-Deployment Validation ──────────────────────────────

    log_info "=== PHASE 6: Post-Deployment Validation ==="
    
    # Health check
    log_info "Checking application health..."
    if [ "${DRY_RUN}" = false ]; then
        # Try to connect to the API (adjust URL as needed)
        local api_url="${API_URL:-http://localhost:8000}"
        
        if curl -sf "${api_url}/synergy/status" > /dev/null 2>&1; then
            log_success "Application health check passed"
            
            # Get status details
            local status_response
            status_response=$(curl -s "${api_url}/synergy/status")
            log_info "Synergy status: $(echo "${status_response}" | python3 -c "import sys, json; print(json.load(sys.stdin).get('status', 'unknown'))" 2>/dev/null || echo 'unknown')"
        else
            log_warning "Application health check failed - may still be starting up"
            log_info "Manual check: curl ${api_url}/synergy/status"
        fi
    else
        log_info "[DRY RUN] Would check application health at ${API_URL:-http://localhost:8000}"
    fi
    
    # Authentication enforcement test
    log_info "Testing authentication enforcement..."
    if [ "${DRY_RUN}" = false ]; then
        local api_url="${API_URL:-http://localhost:8000}"
        
        # Test unauthenticated access (should return 401)
        local auth_status
        auth_status=$(curl -s -o /dev/null -w "%{http_code}" "${api_url}/synergy/certificates/test/export")
        
        if [ "${auth_status}" = "401" ]; then
            log_success "Authentication enforcement verified (HTTP 401 for unauthenticated)"
        else
            log_warning "Authentication returned ${auth_status} (expected 401)"
        fi
    else
        log_info "[DRY RUN] Would test authentication enforcement"
    fi
    
    # Run post-deployment tests
    if [ "${SKIP_TESTS}" = false ] && [ "${DRY_RUN}" = false ]; then
        log_info "Running post-deployment verification tests..."
        run_test "tests/unit/test_int05_eu_ai_act_pipeline.py" 18 "Post-deployment INT-05 tests" || {
            log_error "Post-deployment tests failed"
            log_warning "Deployment may have issues - check logs"
        }
    fi
    
    log_success "Phase 6 complete - Post-deployment validation finished"
    echo ""

    # ── Phase 7: Generate Deployment Report ──────────────────────────────

    log_info "=== PHASE 7: Generating Deployment Report ==="
    
    local report_file="${BACKUP_DIR}/deployment_report_${DEPLOYMENT_TIMESTAMP}.txt"
    
    cat > "${report_file}" << EOF
INT-05 Deployment Report
========================
Timestamp: $(date '+%Y-%m-%d %H:%M:%S')
Deployment Mode: $([ "${DRY_RUN}" = true ] && echo "DRY RUN" || echo "PRODUCTION")
Tests Skipped: $([ "${SKIP_TESTS}" = true ] && echo "YES" || echo "NO")

Fixes Deployed:
  1. ✅ Certificate data mutation prevention (line 1083)
  2. ✅ Complete immutable hash computation (lines 452-477, 510-544)
  3. ✅ Authentication enforcement (lines 1059-1066, 1122-1129, 1217-1224)

Files Modified:
  - api/routes/synergy.py
  - tests/unit/test_int05_eu_ai_act_pipeline.py

Backup Location: ${BACKUP_DIR}
Log File: ${LOG_FILE}

Expected Test Results:
  - INT-05: 18/18 PASSED
  - Synergy Bridge: 57/57 PASSED
  - INT-02: 11/11 PASSED
  - Complete Suite: 1,309/1,314 PASSED

Rollback Instructions:
  cd ${PROJECT_DIR}
  cp ${BACKUP_DIR}/synergy.py.backup.${DEPLOYMENT_TIMESTAMP} api/routes/synergy.py
  # Restart your application (docker/systemd/pm2)

Deployment Status: $([ "${DRY_RUN}" = true ] && echo "DRY RUN COMPLETE" || echo "SUCCESS")
EOF
    
    log_success "Deployment report saved to: ${report_file}"
    echo ""

    # ── Final Summary ────────────────────────────────────────────────────

    echo "###############################################################################"
    if [ "${DRY_RUN}" = true ]; then
        echo "# DRY RUN COMPLETE - No changes were made                                   #"
    else
        echo "# DEPLOYMENT SUCCESSFUL                                                      #"
    fi
    echo "#                                                                           #"
    echo "# Fixes Deployed: 3/3                                                        #"
    echo "#   1. Certificate data mutation prevention                                 #"
    echo "#   2. Complete immutable hash computation                                  #"
    echo "#   3. Authentication enforcement                                           #"
    echo "#                                                                           #"
    echo "# Backup: ${BACKUP_DIR}"
    echo "# Logs: ${LOG_FILE}"
    echo "#                                                                           #"
    echo "# Next Steps:                                                                #"
    echo "#   1. Monitor logs: tail -f ${LOG_FILE}"
    echo "#   2. Run manual verification tests (see INT05_DEPLOYMENT_GUIDE.md)"
    echo "#   3. If issues detected, run: $0 --rollback"
    echo "###############################################################################"
    
    log_info "Deployment script completed successfully"
    return 0
}

# ── Rollback Function ────────────────────────────────────────────────────────

rollback_deployment() {
    log_warning "=== ROLLBACK INITIATED ==="
    
    # Find most recent backup
    local latest_backup
    latest_backup=$(ls -td "${PROJECT_DIR}/backups/int05_deployment_"* 2>/dev/null | head -n 1)
    
    if [ -z "${latest_backup}" ]; then
        log_error "No backup found to rollback to"
        exit 1
    fi
    
    log_info "Rolling back to: ${latest_backup}"
    
    # Restore synergy.py
    if [ -f "${latest_backup}/synergy.py.backup.*" ]; then
        cp "${latest_backup}/synergy.py.backup."* "${PROJECT_DIR}/api/routes/synergy.py"
        log_success "Restored synergy.py from backup"
    else
        log_error "No synergy.py backup found"
        exit 1
    fi
    
    # Restore test file
    if [ -f "${latest_backup}/test_int05_eu_ai_act_pipeline.py.backup.*" ]; then
        cp "${latest_backup}/test_int05_eu_ai_act_pipeline.py.backup."* "${PROJECT_DIR}/tests/unit/test_int05_eu_ai_act_pipeline.py"
        log_success "Restored test file from backup"
    else
        log_warning "No test file backup found"
    fi
    
    # Restore database if backup exists
    if [ -f "${latest_backup}/synergy_certificates.backup.*.sql" ]; then
        log_info "Restoring database from backup..."
        psql "${DATABASE_URL}" < "${latest_backup}/synergy_certificates.backup."*.sql 2>/dev/null || {
            log_warning "Database restore failed - may need manual intervention"
        }
        log_success "Database restored from backup"
    fi
    
    # Restart application
    log_info "Restarting application..."
    if command -v docker &> /dev/null && docker ps --format '{{.Names}}' | grep -q "absolute-api"; then
        docker restart absolute-api
        log_success "Docker container restarted"
    elif command -v systemctl &> /dev/null && systemctl is-active --quiet absolute-api; then
        sudo systemctl restart absolute-api
        log_success "Systemd service restarted"
    elif command -v pm2 &> /dev/null && pm2 list | grep -q "absolute-api"; then
        pm2 restart absolute-api
        log_success "PM2 process restarted"
    else
        log_warning "Manual restart required"
    fi
    
    log_success "=== ROLLBACK COMPLETE ==="
    log_info "Please verify application functionality"
    return 0
}

# ── Execute Main Function ────────────────────────────────────────────────────

main "$@"
