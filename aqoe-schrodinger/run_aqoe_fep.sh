#!/usr/bin/env bash
# AQOE → FEP+ pipeline automation script
#
# Workflow:
#   1. AQOE O(1) screens all candidates — selects top hits
#   2. Builds star FEP perturbation map (reference → each top hit)
#   3. Submits FEP+ job via Maestro HTTP Service (port 52999)
#   4. Polls until completed; retrieves ΔΔG values
#   5. Writes ranked CSV: rank, candidate_smiles, ddg_kcal, ddg_err, convergence
#
# Usage:
#   export AQOE_BASE_URL=http://your-aqoe-server:8000
#   export AQOE_API_KEY=aqoe_live_xxxx
#   export MAESTRO_URL=http://localhost:52999
#   export MAESTRO_API_TOKEN=<token>
#
#   bash run_aqoe_fep.sh \
#     --candidates candidates.csv \
#     --reference  "c1ccc2c(c1)cc(nc2N)Nc1ncnc2c1cccc2" \
#     --target     EGFR \
#     --top-hits   10 \
#     --output     egfr_fep_results.csv
#
# Requirements:
#   - Schrödinger Suite 2022-4+ with Maestro HTTP Service
#   - Python 3.8+ in PATH (or $SCHRODINGER/run python3)
#   - aqoe_fep.py in the same directory as this script

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── defaults ──────────────────────────────────────────────────────────────────
CANDIDATES=""
REFERENCE=""
TARGET="unknown"
TOP_HITS=10
MAX_FEP_EDGES=20
OUTPUT="fep_results.csv"
JOB_NAME="aqoe_fep"
POLL_TIMEOUT=3600

AQOE_URL="${AQOE_BASE_URL:-http://localhost:8000}"
AQOE_KEY="${AQOE_API_KEY:-}"
MAESTRO_URL="${MAESTRO_URL:-http://localhost:52999}"
MAESTRO_TOKEN="${MAESTRO_API_TOKEN:-}"

PYTHON="${SCHRODINGER:+$SCHRODINGER/run python3}"
PYTHON="${PYTHON:-python3}"

usage() {
    echo "Usage: $0 --candidates candidates.csv --reference SMILES [options]"
    echo ""
    echo "Options:"
    echo "  --candidates     Input CSV with SMILES column (required)"
    echo "  --reference      Reference ligand SMILES (required)"
    echo "  --target         Target protein name [unknown]"
    echo "  --top-hits       AQOE hits to pass to FEP+ [$TOP_HITS]"
    echo "  --max-fep-edges  Maximum FEP perturbation edges [$MAX_FEP_EDGES]"
    echo "  --output         Output CSV file [$OUTPUT]"
    echo "  --job-name       Maestro job label [$JOB_NAME]"
    echo "  --poll-timeout   Max wait for FEP+ job (seconds) [$POLL_TIMEOUT]"
    exit 1
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --candidates)    CANDIDATES="$2";    shift 2 ;;
        --reference)     REFERENCE="$2";     shift 2 ;;
        --target)        TARGET="$2";        shift 2 ;;
        --top-hits)      TOP_HITS="$2";      shift 2 ;;
        --max-fep-edges) MAX_FEP_EDGES="$2"; shift 2 ;;
        --output)        OUTPUT="$2";        shift 2 ;;
        --job-name)      JOB_NAME="$2";      shift 2 ;;
        --poll-timeout)  POLL_TIMEOUT="$2";  shift 2 ;;
        *) echo "Unknown option: $1"; usage ;;
    esac
done

[[ -z "$CANDIDATES" ]] && { echo "ERROR: --candidates required"; usage; }
[[ -z "$REFERENCE"  ]] && { echo "ERROR: --reference required";  usage; }

echo "[$(date)] AQOE→FEP+ pipeline started"
echo "  Candidates: $CANDIDATES"
echo "  Reference:  $REFERENCE"
echo "  Target:     $TARGET"
echo "  Top hits:   $TOP_HITS (→ FEP+ edges)"
echo "  Output:     $OUTPUT"
echo ""

"$PYTHON" "$SCRIPT_DIR/aqoe_fep.py" \
    --candidates-csv   "$CANDIDATES" \
    --reference-smiles "$REFERENCE" \
    --target           "$TARGET" \
    --top-hits         "$TOP_HITS" \
    --max-fep-edges    "$MAX_FEP_EDGES" \
    --aqoe-url         "$AQOE_URL" \
    --aqoe-key         "$AQOE_KEY" \
    --maestro-url      "$MAESTRO_URL" \
    --maestro-token    "$MAESTRO_TOKEN" \
    --output-csv       "$OUTPUT" \
    --job-name         "$JOB_NAME" \
    --poll-timeout     "$POLL_TIMEOUT"

echo ""
echo "[$(date)] Pipeline complete. Results: $OUTPUT"
