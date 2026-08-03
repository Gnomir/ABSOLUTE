#!/bin/bash
# Session Logger — append timestamped notes to WORKSPACE/sessions/
# Usage: session-log.sh "Your note here"
#        session-log.sh  (interactive — reads from stdin)

SESSION_DIR="/e/A.B.S.O.L.U.T.E/WORKSPACE/sessions"
TIMESTAMP=$(date +"%Y-%m-%d_%H-%M")
DATE_TAG=$(date +"%Y-%m-%d")

if [ -n "$1" ]; then
  echo "[$TIMESTAMP] $1" >> "$SESSION_DIR/${DATE_TAG}.log"
  echo "Logged: [$TIMESTAMP] $1"
else
  echo "Enter notes (Ctrl+D to save):"
  while IFS= read -r line; do
    echo "[$TIMESTAMP] $line" >> "$SESSION_DIR/${DATE_TAG}.log"
  done
  echo "Saved to $SESSION_DIR/${DATE_TAG}.log"
fi
