cd /private/tmp/claude-501/s/463175837232/scratchpad/work; B=/Applications/Blender.app/Contents/MacOS/Blender
for s in ${@:-s02 s03 s04 s05 s06 s07 s08 s09 s10 s11 s12 s13 s14 s15 s16 s17 s01}; do
  for try in 1 2 3; do
    $B -b plant.blend -P shots.py -- $s final 1280 720 2>&1 </dev/null | grep -E 'DONE|Error'
    c=$(RM=1 $B -b --factory-startup -P chk.py -- "?_$s" 2>/dev/null | grep CHK); echo "$s $c"
    echo "$c" | grep -q 'bad: 0' && break
  done
done; echo ALLDONE
