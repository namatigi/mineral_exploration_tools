#!/bin/sh
# Build the grinding detail sheets, each in its own FreeCAD process (retry with a tiny view tilt if hidden-line removal crashes).
cd "$(dirname "$0")/../.." || exit 1
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SHEETS="CIP-160-GA-002 CIP-160-DE-001 CIP-160-DE-002"
[ -n "$1" ] && SHEETS="$*"
: > drawings/tools/run_grinding.log
for s in $SHEETS; do
  CR_ONLY=$s $FC drawings/tools/make_grinding.py > /dev/null 2>&1
  cat drawings/tools/make_grinding.log >> drawings/tools/run_grinding.log
  if ! grep -q "^wrote $s" drawings/tools/make_grinding.log; then
    echo "retry $s with GA_PERTURB" >> drawings/tools/run_grinding.log
    GA_PERTURB=1 CR_ONLY=$s $FC drawings/tools/make_grinding.py > /dev/null 2>&1
    cat drawings/tools/make_grinding.log >> drawings/tools/run_grinding.log
  fi
done
grep -c "^wrote" drawings/tools/run_grinding.log
