#!/bin/bash
# regeo.sh <st>...: rebuild the search index of a state built before the whole-boundaries file existed.
S=/private/tmp/claude-502/s/288136211427/scratchpad
C=~/Projects/beveradb/hah-data-cache
cd /Users/andrew/Projects/beveradb/home-area-helper-add-us-states/pipeline
for st in "$@"; do
  t0=$(date +%s)
  if uv run hah build us-$st --only geocode manifest > $S/builds/us-$st.regeo.log 2>&1 && uv run hah validate us-$st > $S/builds/us-$st.validate.log 2>&1; then
    echo "R ok $st $(( $(date +%s) - t0 ))s"
  else
    echo "R FAIL $st: $(grep -E 'Error|^FAIL' $S/builds/us-$st.regeo.log $S/builds/us-$st.validate.log | tail -1 | cut -c1-200)"
  fi
  rm -f $C/us/us-$st-buffered.osm.pbf $C/us/us-$st-buffered.highways.osm.pbf $C/us/us-$st-buffered.pois.osm.pbf; rm -rf $C/find/us-$st* 2>/dev/null
done
echo "R done"
