#!/usr/bin/env bash
# Create or update everything homearea.info has in AWS (one CloudFormation stack), and make the
# operator's access key if there is none. Run with an admin key for the account, e.g. the Nomad
# Karaoke one:
#   cd ~/Projects/nomadkaraoke && AWS_ACCESS_KEY_ID=$NOMAD_AWS_ACCESS_KEY_ID \
#     AWS_SECRET_ACCESS_KEY=$NOMAD_AWS_SECRET_ACCESS_KEY ~/…/infra/aws/deploy.sh you@example.com
# A new key is printed once: put it in ~/Projects/beveradb/.envrc as HAH_AWS_ACCESS_KEY_ID and
# HAH_AWS_SECRET_ACCESS_KEY. To remove everything again: teardown.sh.
set -euo pipefail
EMAIL=${1:?usage: deploy.sh <budget alert email>}
export AWS_DEFAULT_REGION=us-east-1
HERE=$(cd "$(dirname "$0")" && pwd)

aws cloudformation deploy --stack-name homearea-build --template-file "$HERE/homearea-build.yaml" \
  --capabilities CAPABILITY_NAMED_IAM --parameter-overrides "AlertEmail=$EMAIL" \
  --tags project=homearea --no-fail-on-empty-changeset
aws cloudformation describe-stacks --stack-name homearea-build --query 'Stacks[0].Outputs' --output table

# the budget counts resources tagged project=homearea; the tag has to be switched on for billing
# (it can take a day after the first tagged resource exists before AWS accepts this)
aws ce update-cost-allocation-tags-status --cost-allocation-tags-status TagKey=project,Status=Active >/dev/null 2>&1 \
  && echo "cost allocation tag 'project' active" \
  || echo "cost allocation tag 'project' not accepted yet: run deploy.sh again tomorrow"

if [ -z "$(aws iam list-access-keys --user-name homearea-operator --query 'AccessKeyMetadata[].AccessKeyId' --output text)" ]; then
  echo "new access key for homearea-operator (shown once):"
  aws iam create-access-key --user-name homearea-operator --query 'AccessKey.[AccessKeyId,SecretAccessKey]' --output text \
    | awk '{print "export HAH_AWS_ACCESS_KEY_ID=" $1 "\nexport HAH_AWS_SECRET_ACCESS_KEY=" $2}'
fi
