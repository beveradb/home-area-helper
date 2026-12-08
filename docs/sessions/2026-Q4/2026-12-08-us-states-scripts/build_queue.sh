#!/bin/bash
# build_queue.sh <worker-name> <st>...: build each state in turn, then draw its corpus; one log each.
# Frees the state's merged extract afterwards (the per-state extracts stay for the next state).
S=/private/tmp/claude-502/s/288136211427/scratchpad
C=~/Projects/beveradb/hah-data-cache
cd /Users/andrew/Projects/beveradb/home-area-helper-add-us-states/pipeline
w=$1; shift
for st in "$@"; do
  t0=$(date +%s)
  if uv run hah build us-$st > $S/builds/us-$st.log 2>&1; then
    uv run python scripts/make_search_corpus.py us-$st > $S/builds/us-$st.corpus.log 2>&1 || echo "$w CORPUS-FAIL $st"
    uv run python scripts/make_search_corpus.py us-$st-reference >> $S/builds/us-$st.corpus.log 2>&1
    rm -f $C/us/us-$st-buffered.osm.pbf $C/us/us-$st-buffered.highways.osm.pbf $C/us/us-$st-buffered.pois.osm.pbf
    rm -rf $C/find/us-$st* 2>/dev/null
    echo "$w ok $st $(( $(date +%s) - t0 ))s $(du -sh out/us-$st | cut -f1) $(grep -c '^FAIL' $S/builds/us-$st.log) fails"
  else
    echo "$w BUILD-FAIL $st $(( $(date +%s) - t0 ))s: $(grep -E 'Error|FAIL' $S/builds/us-$st.log | tail -1 | cut -c1-200)"
  fi
done
echo "$w done"
