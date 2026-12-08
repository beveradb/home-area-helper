#!/usr/bin/env bash
# Prints "true" if anything the site is built from changed between the commit Cloudflare Pages is
# serving in production and HEAD, else "false". Prints "true" whenever it can't tell (no token,
# API error, commit not fetchable). Details go to stderr. Used by ci.yml (run the app's tests on a
# push to main whenever a deploy would follow) and deploy.yml (deploy only then).
# Needs CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID.
set -u
SITE_PATHS=(package.json package-lock.json engine app listings/hah_listings/filters.json .github/workflows/deploy.yml .github/scripts/site-changed.sh)

# the newest production deployment that finished, not one that failed or is still going
live=$(curl -fsS -H "Authorization: Bearer ${CLOUDFLARE_API_TOKEN:-}" \
  "https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID:-}/pages/projects/homearea/deployments?env=production&per_page=10" \
  | jq -r '[.result[] | select(.latest_stage.name == "deploy" and .latest_stage.status == "success")][0].deployment_trigger.metadata.commit_hash // empty' 2>/dev/null) || live=""

if [ -z "$live" ] || ! git fetch -q --depth=1 origin "$live" 2>/dev/null; then
  echo "Can't tell what is live (${live:-unknown}): counting the site as changed." >&2
  echo true; exit 0
fi
changed=$(git diff --name-only "$live" HEAD -- "${SITE_PATHS[@]}")
if [ -n "$changed" ]; then
  echo "Live is $live; changed since:" >&2; echo "$changed" | head -40 >&2
  echo true
else
  echo "Live is $live; nothing the site is built from changed since." >&2
  echo false
fi
