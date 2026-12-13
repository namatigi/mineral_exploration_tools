#!/bin/sh
# Build the oxide Cu and SX-EW detail sheets, each in its own FreeCAD process (retry with a tiny view tilt if hidden-line removal crashes).
cd "$(dirname "$0")/../.." || exit 1
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SHEETS="CIP-250-GA-002 CIP-250-DE-001 CIP-250-DE-002"
[ -n "$1" ] && SHEETS="$*"
: > drawings/tools/run_oxide.log
for s in $SHEETS; do
  CR_ONLY=$s $FC drawings/tools/make_oxide.py > /dev/null 2>&1
  cat drawings/tools/make_oxide.log >> drawings/tools/run_oxide.log
  if ! grep -q "^wrote $s" drawings/tools/make_oxide.log; then
    echo "retry $s with GA_PERTURB" >> drawings/tools/run_oxide.log
    GA_PERTURB=1 CR_ONLY=$s $FC drawings/tools/make_oxide.py > /dev/null 2>&1
    cat drawings/tools/make_oxide.log >> drawings/tools/run_oxide.log
  fi
done
grep -c "^wrote" drawings/tools/run_oxide.log
