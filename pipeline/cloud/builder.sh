#!/bin/bash
# Runs once on a homearea builder (EC2, Amazon Linux 2023), as its user data. `hah cloud`
# (pipeline/hah/cloud.py) puts the run's settings above this line:
#   RUN_ID BUCKET ECR AWS_REGION SHA MAX_HOURS CACHE_PREFIXES CACHE_EXCLUDE COMMANDS SAVE_OUT FROM_RUN
# It mounts the instance's NVMe, checks out the commit, gets the pipeline image (from ECR, or
# builds and pushes it), syncs the source cache from S3, runs the commands in the image, then
# saves the cache and pipeline/out back to S3 and powers off (the instance then terminates).
# The log goes to s3://$BUCKET/runs/$RUN_ID/log.txt every 15 s; status.json says where it is.
set -uo pipefail
export AWS_DEFAULT_REGION="$AWS_REGION"
LOG=/var/log/hah-run.log
exec > >(tee -a "$LOG") 2>&1
RUNS="s3://$BUCKET/runs/$RUN_ID"
STARTED=$(date -u +%FT%TZ)
# whatever happens, the instance goes away
shutdown -h "+$((MAX_HOURS * 60))" "homearea run $RUN_ID hit its ${MAX_HOURS} h limit"

status() { # status <phase> [exit code]
  local itype
  itype=$(curl -s -H "X-aws-ec2-metadata-token: $(curl -s -X PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 60')" http://169.254.169.254/latest/meta-data/instance-type)
  printf '{"run":"%s","phase":"%s","exit":%s,"started":"%s","updated":"%s","instanceType":"%s","sha":"%s"}\n' \
    "$RUN_ID" "$1" "${2:-null}" "$STARTED" "$(date -u +%FT%TZ)" "$itype" "$SHA" | aws s3 cp - "$RUNS/status.json" --quiet
  echo "== $(date -u +%T) $1${2:+ (exit $2)}"
}
( while sleep 15; do aws s3 cp "$LOG" "$RUNS/log.txt" --quiet; done ) &
SHIPPER=$!
finish() {
  local rc=$?
  kill "$SHIPPER" 2>/dev/null; wait "$SHIPPER" 2>/dev/null
  echo "== $(date -u +%T) ${PHASE_DONE:-failed} (exit $rc)"
  sleep 2  # let tee flush, so the last lines are in the final copy
  aws s3 cp "$LOG" "$RUNS/log.txt" --quiet
  status "${PHASE_DONE:-failed}" "$rc"
  sync; shutdown -h now
}
trap finish EXIT
status starting

# --- disk: the instance's own NVMe (striped if several), else the root disk
dnf install -y -q docker git jq zstd mdadm >/dev/null
mapfile -t disks < <(lsblk -dpno NAME,MODEL | awk '/Instance Storage/ {print $1}')
mkdir -p /data
if [ "${#disks[@]}" -gt 1 ]; then
  mdadm --create /dev/md0 --level=0 --raid-devices="${#disks[@]}" "${disks[@]}" --run >/dev/null && mkfs.xfs -q /dev/md0 && mount /dev/md0 /data
elif [ "${#disks[@]}" -eq 1 ]; then
  mkfs.xfs -q -f "${disks[0]}" && mount "${disks[0]}" /data
fi
# every builder type has NVMe: without it a big build would fill the 60 GB root disk hours in
if [ "${#disks[@]}" -gt 0 ] && ! mountpoint -q /data; then echo "the NVMe disk didn't mount"; exit 1; fi
df -h /data | tail -1
mkdir -p /data/cache /data/out /data/docker
# docker's images and layers on the big disk too
echo '{"data-root":"/data/docker"}' > /etc/docker/daemon.json
systemctl start docker

# --- the code at the commit asked for
status checkout
git init -q /data/repo && cd /data/repo || exit 1
git remote add origin https://github.com/beveradb/home-area-helper
git fetch -q --depth 1 origin "$SHA" && git checkout -q FETCH_HEAD || exit 1
git log -1 --format='%h %s'

# --- the image: built once per Dockerfile + lockfile, then pulled
status image
TAG=$(cat pipeline/Dockerfile pipeline/pyproject.toml pipeline/uv.lock | sha256sum | cut -c1-16)
IMAGE="$ECR:$TAG"
aws ecr get-login-password | docker login -u AWS --password-stdin "${ECR%%/*}" >/dev/null
if ! docker pull -q "$IMAGE"; then
  echo "no image $TAG yet: building it"
  docker build -q -t "$IMAGE" -f pipeline/Dockerfile pipeline || exit 1
  docker push -q "$IMAGE" || echo "push failed (the next run builds it again)"
fi

# --- sources: the whole cache (S3 to the instance in one region is free and fast)
aws configure set default.s3.max_concurrent_requests 64
status cache-down
# a refresh (hah cloud build --fresh) leaves out what it should download again: S3 keeps it, and
# the fresh copies replace it when the run saves the cache
excl=()
set -f; for g in ${CACHE_EXCLUDE:-}; do excl+=(--exclude "$g"); done; set +f
[ "${#excl[@]}" -gt 0 ] && echo "not syncing down (fetched fresh): ${CACHE_EXCLUDE}"
if [ -n "$CACHE_PREFIXES" ]; then
  for p in $CACHE_PREFIXES; do aws s3 sync "s3://$BUCKET/cache/$p" "/data/cache/$p" --only-show-errors "${excl[@]}"; done
else
  aws s3 sync "s3://$BUCKET/cache/" /data/cache/ --only-show-errors "${excl[@]}"
fi
du -sh /data/cache

# --- an earlier run's build to carry on from (hah cloud run --from <run>: the next steps of a long build)
if [ -n "${FROM_RUN:-}" ]; then
  status restore
  for from in $FROM_RUN; do  # several runs: each one's files laid over the last's
    for key in $(aws s3 ls "s3://$BUCKET/out/$from/" | awk '{print $4}' | grep '\.tar\.zst$' | grep -v '^repo-files'); do
      aws s3 cp "s3://$BUCKET/out/$from/$key" - --quiet | zstd -dcq | tar -x -C /data/out || { echo "couldn't restore $key from $from"; exit 1; }
      echo "restored $key from run $from"
    done
  done
fi

# --- secrets: every /homearea/env/NAME parameter becomes NAME in the container
aws ssm get-parameters-by-path --path /homearea/env/ --with-decryption --recursive --output json \
  | jq -r '.Parameters[] | "\(.Name | sub("^/homearea/env/"; ""))=\(.Value)"' > /data/env
chmod 600 /data/env
echo "secrets: $(cut -d= -f1 /data/env | tr '\n' ' ')"

# --- the run
status running
docker run --rm --env-file /data/env -e HAH_CACHE=/cache -e HAH_CLOUD_RUN="$RUN_ID" \
  -v /data/repo:/work -v /data/cache:/cache -v /data/out:/work/pipeline/out -w /work/pipeline \
  "$IMAGE" bash -euo pipefail -c "uv sync -q --frozen --no-dev -p 3.13; $COMMANDS"
RC=$?
echo "commands exited $RC"

# --- keep what was downloaded, and the build
status saving
aws s3 sync /data/cache/ "s3://$BUCKET/cache/" --only-show-errors --exclude '.publish.lock/*' --exclude '.secrets/*' --exclude '*.tmp' --exclude 'tmp*'
if [ "$SAVE_OUT" = 1 ]; then
  for d in /data/out/*/; do
    [ -d "$d" ] || continue
    r=$(basename "$d")
    # a stream's size is unknown to the CLI: give it one (the raw size bounds the compressed one)
    size=$(du -sb "$d" | cut -f1)
    if tar -C /data/out -cf - "$r" | zstd -q -T0 | aws s3 cp - "s3://$BUCKET/out/$RUN_ID/$r.tar.zst" --quiet --expected-size "$size"; then
      echo "saved out/$r ($(du -sh "$d" | cut -f1))"
    else
      echo "SAVE FAILED for out/$r"; [ "$RC" = 0 ] && RC=1
    fi
  done
fi
# files the commands made or changed in the repo (a search corpus, a region's generated rows):
# `hah cloud fetch` puts them in the local checkout
cd /data/repo || exit 1
changed=$(git status --porcelain --untracked-files=all | awk '{print $NF}' | grep -v '^pipeline/out/' || true)
if [ -n "$changed" ]; then
  echo "repo files made or changed:"; echo "$changed" | head -50
  if echo "$changed" | tar -cf - -T - | zstd -q -T0 | aws s3 cp - "s3://$BUCKET/out/$RUN_ID/repo-files.tar.zst" --quiet; then
    echo "saved them (hah cloud fetch $RUN_ID)"
  else
    echo "SAVE FAILED for the repo files"; [ "$RC" = 0 ] && RC=1
  fi
fi
[ "$RC" = 0 ] && PHASE_DONE="done"
exit "$RC"
