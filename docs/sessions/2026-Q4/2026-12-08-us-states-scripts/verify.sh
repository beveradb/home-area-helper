#!/bin/bash
# verify.sh <st>...: score each built state's corpus (and set floors), run its named searches,
# take its example picture. Restarts the local data server so it lists the new builds.
S=/private/tmp/claude-502/s/288136211427/scratchpad
W=/Users/andrew/Projects/beveradb/home-area-helper-add-us-states
pkill -f "hah serve --port 8870"; sleep 1
(cd $W/pipeline && nohup uv run hah serve --port 8870 > $S/serve.log 2>&1 < /dev/null &)
until curl -s localhost:8870/regions.json >/dev/null; do sleep 1; done
cd $W/app
for st in "$@"; do
  name=$(cd $W/pipeline && uv run python -c "from hah.regions import us_$st as m; print(m.STATE.name)")
  vlog=$S/builds/us-$st.log; [ -s $S/builds/us-$st.validate.log ] && vlog=$S/builds/us-$st.validate.log
  [ -s $S/builds/us-$st.validate2.log ] && vlog=$S/builds/us-$st.validate2.log
  echo "=== $st $name: validate $(grep -cE '^FAIL' $vlog) fails; $(grep -E '^PASS  transit|^SKIP  transit|^WARN' $S/builds/us-$st.log | cut -c1-150 | tr '\n' ' ')"
  HAH_DATA_URL=http://localhost:8870 HAH_CORPUS_ONLY=us-$st npx vitest run src/search.corpus.test.ts > $S/builds/us-$st.score.log 2>&1 || echo "CORPUS TEST FAILED"
  python3 -I $S/gen/floors.py $st | awk '{printf "%s %s | ", $2, $5} END {print ""}'
  HAH_DATA_URL=http://localhost:8870 npx vitest run src/search.data.test.ts -t " $name " 2>&1 | grep -E "×|got:|Tests " | cut -c1-600
  [ -f src/assets/example-us-$st.jpg ] || cp src/assets/example-us-sc.jpg src/assets/example-us-$st.jpg
  node scripts/capture-example.mjs us-$st /us/$st http://localhost:4410 2>&1 | tail -2 | cut -c1-300
done
