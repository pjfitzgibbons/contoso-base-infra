#!/usr/bin/env bash
# Proves the guardrail policies deny. Creates nothing billable:
#   1. a resource group in a non-approved region (resource groups are free; deleted if it slips through)
#   2. ARM preflight of an oversized VM (validate only, never deployed)
# Usage: verify.sh <approved-rg-name> [denied-region]
set -uo pipefail

rg=${1:?usage: verify.sh <approved-rg-name> [denied-region]}
denied_region=${2:-eastasia}
here=$(cd "$(dirname "$0")" && pwd)
fail=0

denied_by_policy() { grep -q 'RequestDisallowedByPolicy'; }

echo "1. Resource group in $denied_region"
if az group create -n guardrail-probe-region -l "$denied_region" -o none 2>&1 | denied_by_policy; then
  echo "   PASS: denied by policy"
else
  echo "   FAIL: not denied by policy"; fail=1
  az group delete -n guardrail-probe-region --yes --no-wait 2>/dev/null
fi

echo "2. Oversized VM (preflight only) in $rg"
out=$(az deployment group validate -g "$rg" -f "$here/probe-vm.bicep" 2>&1)
if denied_by_policy <<<"$out"; then
  echo "   PASS: denied by policy"
else
  echo "   FAIL or inconclusive: preflight did not report RequestDisallowedByPolicy"; echo "$out" | head -20; fail=1
fi

exit $fail
