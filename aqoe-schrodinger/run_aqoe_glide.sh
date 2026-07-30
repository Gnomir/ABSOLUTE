#!/usr/bin/env bash
# AQOE → Glide SP/XP automation script
#
# Workflow:
#   1. AQOE pre-filter: 100k compounds → 500 top hits (SDF)
#   2. Glide SP docking of the 500 hits
#   3. (Optional) Glide XP re-scoring of top 50
#
# Usage:
#   export SCHRODINGER=/path/to/schrodinger
#   export AQOE_BASE_URL=http://your-aqoe-server:8000
#   export AQOE_API_KEY=aqoe_live_xxxx
#
#   bash run_aqoe_glide.sh --input library.sdf --grid receptor.zip --target EGFR
#
# Requirements:
#   - Schrödinger Suite with Glide license
#   - Python 3.8+ in $SCHRODINGER/run python3
#   - aqoe_prefilter.py in the same directory as this script

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── defaults ──────────────────────────────────────────────────────────────────
INPUT=""
GRID=""
TARGET="unknown"
TOP_HITS=500
GLIDE_XP_HITS=50
BATCH_SIZE=200
BASE_URL="${AQOE_BASE_URL:-http://localhost:8000}"
API_KEY="${AQOE_API_KEY:-}"
OUTDIR="aqoe_glide_results"
RUN_XP=false

usage() {
    echo "Usage: $0 --input library.sdf --grid receptor.zip [options]"
    echo ""
    echo "Options:"
    echo "  --input        Input SDF library (required)"
    echo "  --grid         Glide grid file .zip (required)"
    echo "  --target       Target protein name [unknown]"
    echo "  --top-hits     AQOE pre-filter hit count [500]"
    echo "  --xp           Also run Glide XP on top 50 hits"
    echo "  --outdir       Output directory [aqoe_glide_results]"
    echo "  --base-url     AQOE server URL [\$AQOE_BASE_URL]"
    echo "  --api-key      AQOE API key [\$AQOE_API_KEY]"
    exit 1
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --input)     INPUT="$2";     shift 2 ;;
        --grid)      GRID="$2";      shift 2 ;;
        --target)    TARGET="$2";    shift 2 ;;
        --top-hits)  TOP_HITS="$2";  shift 2 ;;
        --xp)        RUN_XP=true;    shift 1 ;;
        --outdir)    OUTDIR="$2";    shift 2 ;;
        --base-url)  BASE_URL="$2";  shift 2 ;;
        --api-key)   API_KEY="$2";   shift 2 ;;
        *)           echo "Unknown option: $1"; usage ;;
    esac
done

[[ -z "$INPUT" ]] && { echo "ERROR: --input required"; usage; }
[[ -z "$GRID"  ]] && { echo "ERROR: --grid required";  usage; }

SCHRODINGER="${SCHRODINGER:-/opt/schrodinger}"
if [[ ! -d "$SCHRODINGER" ]]; then
    echo "ERROR: \$SCHRODINGER not set or not found: $SCHRODINGER"
    exit 1
fi

mkdir -p "$OUTDIR"
LOG="$OUTDIR/run.log"
echo "[$(date)] AQOE→Glide pipeline started" | tee "$LOG"
echo "  Input:    $INPUT" | tee -a "$LOG"
echo "  Grid:     $GRID"  | tee -a "$LOG"
echo "  Target:   $TARGET" | tee -a "$LOG"
echo "  Top hits: $TOP_HITS" | tee -a "$LOG"
echo "" | tee -a "$LOG"

# ── Step 1: AQOE pre-filter ───────────────────────────────────────────────────
FILTERED_SDF="$OUTDIR/aqoe_hits.sdf"
echo "[Step 1/3] AQOE pre-filter..." | tee -a "$LOG"

"$SCHRODINGER/run" python3 "$SCRIPT_DIR/aqoe_prefilter.py" \
    --input      "$INPUT" \
    --output     "$FILTERED_SDF" \
    --target     "$TARGET" \
    --top-hits   "$TOP_HITS" \
    --batch-size "$BATCH_SIZE" \
    --base-url   "$BASE_URL" \
    --api-key    "$API_KEY" \
    2>&1 | tee -a "$LOG"

if [[ ! -f "$FILTERED_SDF" ]]; then
    echo "ERROR: AQOE pre-filter did not produce output SDF" | tee -a "$LOG"
    exit 1
fi

NHITS=$(grep -c '^\$\$\$\$' "$FILTERED_SDF" 2>/dev/null || echo "?")
echo "  AQOE filter complete: $NHITS hits → $FILTERED_SDF" | tee -a "$LOG"
echo "" | tee -a "$LOG"

# ── Step 2: Glide SP docking ──────────────────────────────────────────────────
GLIDE_SP_OUT="$OUTDIR/glide_sp"
echo "[Step 2/3] Glide SP docking of $NHITS compounds..." | tee -a "$LOG"

# Write Glide SP input file
GLIDE_IN="$OUTDIR/glide_sp.in"
cat > "$GLIDE_IN" << EOF
GRIDFILE   $GRID
LIGANDFILE $FILTERED_SDF
DOCKING_METHOD  SP
POSE_OUTTYPE  LigandPose
POSES_PER_LIG  1
POSTDOCK_NPOSE  1
EOF

"$SCHRODINGER/glide" "$GLIDE_IN" -WAIT -JOBNAME aqoe_glide_sp \
    -HOST localhost -OUTDIR "$GLIDE_SP_OUT" \
    2>&1 | tee -a "$LOG" || {
    echo "WARNING: Glide SP exited with non-zero status — check logs" | tee -a "$LOG"
}

echo "" | tee -a "$LOG"

# ── Step 3: (Optional) Glide XP re-scoring ───────────────────────────────────
if [[ "$RUN_XP" == "true" ]]; then
    GLIDE_SP_POSES="$GLIDE_SP_OUT/aqoe_glide_sp_pv.maegz"
    if [[ -f "$GLIDE_SP_POSES" ]]; then
        echo "[Step 3/3] Glide XP re-scoring top $GLIDE_XP_HITS..." | tee -a "$LOG"
        GLIDE_XP_IN="$OUTDIR/glide_xp.in"
        cat > "$GLIDE_XP_IN" << EOF
GRIDFILE   $GRID
LIGANDFILE $GLIDE_SP_POSES
DOCKING_METHOD  XP
POSES_PER_LIG  1
EOF
        "$SCHRODINGER/glide" "$GLIDE_XP_IN" -WAIT -JOBNAME aqoe_glide_xp \
            -HOST localhost -OUTDIR "$OUTDIR/glide_xp" \
            2>&1 | tee -a "$LOG" || true
    else
        echo "[Step 3/3] SKIPPED — Glide SP pose file not found: $GLIDE_SP_POSES" | tee -a "$LOG"
    fi
else
    echo "[Step 3/3] Glide XP skipped (use --xp to enable)" | tee -a "$LOG"
fi

echo "" | tee -a "$LOG"
echo "[$(date)] Pipeline complete. Results in: $OUTDIR" | tee -a "$LOG"
