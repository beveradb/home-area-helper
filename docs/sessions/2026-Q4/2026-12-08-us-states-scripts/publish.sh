#!/bin/bash
# publish.sh <st>...: publish each state (the shared lock is taken by hah publish itself, only for
# the switch of regions.json), then check it is listed live.
cd /Users/andrew/Projects/beveradb/home-area-helper-add-us-states/pipeline
for st in "$@"; do
  t0=$(date +%s)
  HAH_PUBLISH_FLIP_LOCK=1 direnv exec /Users/andrew/Projects/beveradb uv run hah publish us-$st --no-live-checks > /private/tmp/claude-502/s/288136211427/scratchpad/builds/us-$st.publish.log 2>&1; rc=$?
  sleep 2
  live=$(curl -s "https://data.homearea.info/regions.json?$(date +%s)" | grep -c "\"us-$st\"")
  echo "publish $st rc=$rc live=$live $(( $(date +%s) - t0 ))s"
done
