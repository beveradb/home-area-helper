#!/bin/bash
# driver.sh <st>...: ship each state as soon as its build (and, where needed, its index rebuild) is done.
S=/private/tmp/claude-502/s/288136211427/scratchpad
REGEO=" vt de ct co il mn pa fl tn mi wa or "
for st in "$@"; do
  while true; do
    built=$(cat $S/queue[A-G].log 2>/dev/null | grep -cE "^. ok $st ")
    regeo=$(grep -cE "^R ok $st " $S/queueR.log 2>/dev/null)
    failed=$(cat $S/queue[A-G].log 2>/dev/null | grep -cE "^. BUILD-FAIL $st ")
    case "$REGEO" in *" $st "*) need=1;; *) need=0;; esac
    if [ $need = 1 ] && [ "$regeo" -ge 1 ]; then break; fi
    if [ $need = 0 ] && [ "$built" -ge 1 ]; then break; fi
    if [ "$failed" -ge 1 ] && [ "$built" = 0 ] && [ -f $S/skip-$st ]; then break; fi
    sleep 20
  done
  [ -f $S/skip-$st ] && { echo "ship SKIP $st (held for a fix)"; continue; }
  $S/bin/ship.sh $st
done
echo "driver done"
