#!/bin/sh
# Build the primary-crushing detail sheets, each in its own FreeCAD process (retry with a tiny view tilt if hidden-line removal crashes).
cd "$(dirname "$0")/../.." || exit 1
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
SHEETS="CIP-100-GA-002 CIP-100-DE-001 CIP-100-DE-002"
[ -n "$1" ] && SHEETS="$*"
: > drawings/tools/run_crusher.log
for s in $SHEETS; do
  CR_ONLY=$s $FC drawings/tools/make_crusher.py > /dev/null 2>&1
  cat drawings/tools/make_crusher.log >> drawings/tools/run_crusher.log
  if ! grep -q "^wrote $s" drawings/tools/make_crusher.log; then
    echo "retry $s with GA_PERTURB" >> drawings/tools/run_crusher.log
    GA_PERTURB=1 CR_ONLY=$s $FC drawings/tools/make_crusher.py > /dev/null 2>&1
    cat drawings/tools/make_crusher.log >> drawings/tools/run_crusher.log
  fi
done
grep -c "^wrote" drawings/tools/run_crusher.log
