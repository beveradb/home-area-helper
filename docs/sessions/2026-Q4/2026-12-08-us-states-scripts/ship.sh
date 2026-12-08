#!/bin/bash
# ship.sh <st>...: verify each built state; publish it when everything is clean, else say what isn't.
S=/private/tmp/claude-502/s/288136211427/scratchpad
for st in "$@"; do
  $S/bin/verify.sh $st > $S/builds/us-$st.verify.log 2>&1
  bad=""
  [ -s /Users/andrew/Projects/beveradb/home-area-helper-add-us-states/app/corpus/search/us-$st.jsonl ] || bad="$bad no-corpus"
  grep -q "validate 0 fails" $S/builds/us-$st.verify.log || bad="$bad validate"
  grep -q "CORPUS TEST FAILED" $S/builds/us-$st.verify.log && bad="$bad corpus"
  grep -qE "Tests +[0-9]+ passed" $S/builds/us-$st.verify.log && ! grep -qE "[0-9]+ failed" $S/builds/us-$st.verify.log || bad="$bad named-searches"
  grep -qE "areas: [1-9]" $S/builds/us-$st.verify.log || bad="$bad example"
  if [ -n "$bad" ]; then
    echo "ship HOLD $st:$bad"
  else
    echo "ship verified $st $(grep -o 'all top1=[0-9.]*' $S/builds/us-$st.verify.log)"
    (nohup $S/bin/publish.sh $st >> $S/queueP.log 2>&1 < /dev/null &)
  fi
done
echo "ship done $*"
