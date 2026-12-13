#!/bin/sh
# Build every GA sheet in its own FreeCAD process (a crash in hidden-line removal then only affects one sheet;
# such a sheet is retried with per-group projection).
cd "$(dirname "$0")/../.." || exit 1
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SHEETS="CIP-000-GA-001 CIP-000-GA-002 CIP-100-GA-001 CIP-160-GA-001 CIP-200-GA-001 CIP-300-GA-001 CIP-400-GA-001 CIP-600-GA-001 CIP-250-GA-001 CIP-720-GA-001 CIP-850-GA-001 CIP-910-GA-001 CIP-940-GA-001 CIP-950-GA-001 CIP-960-GA-001 CIP-970-GA-001"
[ -n "$1" ] && SHEETS="$*"
: > drawings/tools/run_ga.log
for s in $SHEETS; do
  GA_ONLY=$s $FC drawings/tools/make_ga.py > /dev/null 2>&1
  cat drawings/tools/make_ga.log >> drawings/tools/run_ga.log
  if ! grep -q "^wrote $s" drawings/tools/make_ga.log; then
    echo "retry $s with GA_PERTURB" >> drawings/tools/run_ga.log
    GA_PERTURB=1 GA_ONLY=$s $FC drawings/tools/make_ga.py > /dev/null 2>&1
    cat drawings/tools/make_ga.log >> drawings/tools/run_ga.log
  fi
  if ! grep -q "^wrote $s" drawings/tools/make_ga.log; then
    echo "retry $s with GA_SPLIT" >> drawings/tools/run_ga.log
    GA_SPLIT=1 GA_ONLY=$s $FC drawings/tools/make_ga.py > /dev/null 2>&1
    cat drawings/tools/make_ga.log >> drawings/tools/run_ga.log
  fi
done
grep -c "^wrote" drawings/tools/run_ga.log
