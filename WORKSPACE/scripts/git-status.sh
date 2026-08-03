#!/bin/bash
# Git Status Dashboard for A.B.S.O.L.U.T.E.
cd /e/A.B.S.O.L.U.T.E

echo "=== BRANCH ==="
git branch --show-current

echo ""
echo "=== RECENT COMMITS ==="
git log --oneline -5

echo ""
echo "=== WORKING TREE ==="
git status --short | head -40
TOTAL=$(git status --short | wc -l)
echo "... total changed: $TOTAL"

echo ""
echo "=== STASH LIST ==="
git stash list 2>/dev/null || echo "(empty)"
