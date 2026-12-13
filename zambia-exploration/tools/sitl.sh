#!/usr/bin/env bash
# Run ArduCopter SITL (ArduPilot's own software-in-the-loop simulator) at the
# launch point of a zamex plan, for dry runs with zamex-gcs.
#
#   tools/sitl.sh PLAN.waypoints [SPEEDUP]
#   zamex-gcs fly --connect tcpout:127.0.0.1:5760 --plan PLAN.waypoints --fence FENCE.csv
#
# SITL waits for a connection on TCP 5760 before it boots.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
ap="$root/third_party/ardupilot"
bin="$ap/build/sitl/bin/arducopter"
if [ ! -x "$bin" ]; then
  echo "ArduCopter SITL is not built yet; see README, 'Testing against ArduPilot SITL'." >&2
  exit 1
fi
plan="${1:?usage: tools/sitl.sh PLAN.waypoints [SPEEDUP]}"
speedup="${2:-1}"
# Home = item 0 of the plan (lat, lon), at 1300 m above sea level, heading 0.
home="$(awk 'NR==2 {printf "%s,%s,1300,0", $9, $10}' "$plan")"
run="$root/third_party/sitl-run"
mkdir -p "$run"
cd "$run"
exec "$bin" --model quad --speedup "$speedup" --home "$home" -w \
  --defaults "$ap/Tools/autotest/default_params/copter.parm,$root/config/sitl/zamex-copter.parm"
