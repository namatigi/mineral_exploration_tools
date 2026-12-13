#!/bin/sh
# Build the elution-gold room detail sheets, each in its own FreeCAD process (retry with a tiny view tilt if hidden-line removal crashes).
cd "$(dirname "$0")/../.." || exit 1
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SHEETS="CIP-400-GA-002 CIP-400-DE-001 CIP-400-DE-002"
[ -n "$1" ] && SHEETS="$*"
: > drawings/tools/run_elution.log
for s in $SHEETS; do
  CR_ONLY=$s $FC drawings/tools/make_elution.py > /dev/null 2>&1
  cat drawings/tools/make_elution.log >> drawings/tools/run_elution.log
  if ! grep -q "^wrote $s" drawings/tools/make_elution.log; then
    echo "retry $s with GA_PERTURB" >> drawings/tools/run_elution.log
    GA_PERTURB=1 CR_ONLY=$s $FC drawings/tools/make_elution.py > /dev/null 2>&1
    cat drawings/tools/make_elution.log >> drawings/tools/run_elution.log
  fi
done
grep -c "^wrote" drawings/tools/run_elution.log
