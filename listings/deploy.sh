#!/bin/sh
# Deploy the listings service to hf2 (docs/OPERATIONS.md). Refuses to deploy code that is behind
# origin/main: on 2026-12-05 a branch cut before the home filters overwrote them on hf2, and every
# "Show homes" failed for ten hours (the live app sends filters the old service rejects).
set -eu
cd "$(dirname "$0")"
git fetch -q origin main
if ! git merge-base --is-ancestor origin/main HEAD; then
  echo "refusing: this checkout is behind origin/main. Merge or rebase onto origin/main first." >&2
  exit 1
fi
if [ -n "$(git status --porcelain -- .)" ] && [ "${ALLOW_DIRTY:-}" != 1 ]; then
  echo "refusing: listings/ has uncommitted changes (ALLOW_DIRTY=1 to deploy them anyway)." >&2
  exit 1
fi
version=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
echo "deploying listings $version from $(git rev-parse --short HEAD)"
rsync -a --delete --exclude .venv --exclude .pytest_cache --exclude .coverage --exclude __pycache__ \
  ./ homefanless2local:/home/andrew/services/homearea-listings/
ssh homefanless2local 'cd /home/andrew/services && docker compose build -q homearea-listings && docker compose up -d homearea-listings'
sleep 6
curl -s https://listings.homearea.info/healthz; echo
