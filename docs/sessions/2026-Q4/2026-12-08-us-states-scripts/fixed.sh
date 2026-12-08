#!/bin/bash
# fixed.sh <st>...: after correcting a state's known places: validate again, draw its corpus, free
# its merged extract and mark it built for the driver.
S=/private/tmp/claude-502/s/288136211427/scratchpad
cd /Users/andrew/Projects/beveradb/home-area-helper-add-us-states/pipeline
for st in "$@"; do
  uv run hah validate us-$st > $S/builds/us-$st.validate2.log 2>&1
  n=$(grep -c "^FAIL" $S/builds/us-$st.validate2.log)
  if [ "$n" != 0 ]; then echo "still failing $st: $(grep '^FAIL' $S/builds/us-$st.validate2.log | cut -c1-160)"; continue; fi
  uv run python scripts/make_search_corpus.py us-$st > $S/builds/us-$st.corpus.log 2>&1
  uv run python scripts/make_search_corpus.py us-$st-reference >> $S/builds/us-$st.corpus.log 2>&1
  rm -f ~/Projects/beveradb/hah-data-cache/us/us-$st-buffered*.osm.pbf; rm -rf ~/Projects/beveradb/hah-data-cache/find/us-$st*
  echo "G ok $st manual" >> $S/queueG.log; echo "fixed $st"
done
