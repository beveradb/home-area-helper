#!/usr/bin/env bash
# Remove everything homearea.info has in AWS: running builders, the S3 cache and results, the
# image repository, the build secrets (SSM /homearea/), the operator user and its keys, the budget,
# and the stack itself. Afterwards the account holds nothing of homearea's and costs nothing for it.
# Run with an admin key for the account (see deploy.sh). Asks before deleting unless --yes.
#   teardown.sh               everything, the source cache too
#   teardown.sh --keep-cache  first copies the source cache (server-side, no download) into its own
#                             bucket, homearea-archive-<account>, as S3 Deep Archive: 100 GB costs
#                             about $0.10 a month; reading it back takes 12-48 hours and about
#                             $0.0025 per GB (docs/OPERATIONS.md). Then removes everything else.
set -euo pipefail
export AWS_DEFAULT_REGION=us-east-1
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET=homearea-build-$ACCOUNT
ARCHIVE=homearea-archive-$ACCOUNT
KEEP=0; YES=0
for a in "$@"; do case $a in --keep-cache) KEEP=1 ;; --yes) YES=1 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
if [ "$YES" != 1 ]; then
  what=$([ "$KEEP" = 1 ] && echo "the source cache is kept in $ARCHIVE" || echo "the source cache in $BUCKET included")
  read -r -p "Delete ALL homearea build resources in AWS account $ACCOUNT ($what)? [y/N] " a
  [ "$a" = y ] || exit 1
fi

ids=$(aws ec2 describe-instances --filters Name=tag:project,Values=homearea \
  Name=instance-state-name,Values=pending,running,shutting-down,stopping,stopped \
  --query 'Reservations[].Instances[].InstanceId' --output text)
if [ -n "$ids" ]; then
  # shellcheck disable=SC2086
  aws ec2 terminate-instances --instance-ids $ids >/dev/null
  echo "terminating $ids…"
  # shellcheck disable=SC2086
  aws ec2 wait instance-terminated --instance-ids $ids  # else they hold the security group and write to the bucket
fi

if aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  if [ "$KEEP" = 1 ]; then
    aws s3api head-bucket --bucket "$ARCHIVE" 2>/dev/null || {
      aws s3api create-bucket --bucket "$ARCHIVE" >/dev/null
      aws s3api put-public-access-block --bucket "$ARCHIVE" --public-access-block-configuration \
        BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
      aws s3api put-bucket-tagging --bucket "$ARCHIVE" --tagging 'TagSet=[{Key=project,Value=homearea}]'
    }
    aws s3 sync "s3://$BUCKET/cache/" "s3://$ARCHIVE/cache/" --storage-class DEEP_ARCHIVE --only-show-errors
    echo "kept the source cache: s3://$ARCHIVE/cache/ (Deep Archive)"
  fi
  aws s3 rm "s3://$BUCKET" --recursive --only-show-errors && echo "emptied $BUCKET"
fi

for name in $(aws ssm get-parameters-by-path --path /homearea/ --recursive --query 'Parameters[].Name' --output text); do
  aws ssm delete-parameter --name "$name" && echo "deleted $name"
done

for key in $(aws iam list-access-keys --user-name homearea-operator --query 'AccessKeyMetadata[].AccessKeyId' --output text 2>/dev/null); do
  aws iam delete-access-key --user-name homearea-operator --access-key-id "$key" && echo "deleted access key $key"
done

aws cloudformation delete-stack --stack-name homearea-build
echo "deleting stack homearea-build…"
aws cloudformation wait stack-delete-complete --stack-name homearea-build
[ "$KEEP" = 1 ] && echo "left on purpose: s3://$ARCHIVE (the source cache, Deep Archive). Delete it with: aws s3 rb s3://$ARCHIVE --force"
echo "done: homearea's resources are gone from $ACCOUNT. Left as they were: the 'project' cost-allocation"
echo "tag (an account-wide billing setting) and past bills. Remove HAH_AWS_* from ~/Projects/beveradb/.envrc."
