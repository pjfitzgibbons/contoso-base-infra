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

# $1 = assignment that must appear in the denial, so an unrelated inherited policy cannot satisfy the probe
denied_by_policy() { local text; text=$(cat); grep -q 'RequestDisallowedByPolicy' <<<"$text" && grep -q "policyAssignments/$1" <<<"$text"; }

echo "1. Resource group in $denied_region"
probe_rg="guardrail-probe-region-$$-$RANDOM"
out=$(az group create -n "$probe_rg" -l "$denied_region" -o none 2>&1)
if [ $? -eq 0 ]; then
  echo "   FAIL: not denied by policy"; fail=1
  az group delete -n "$probe_rg" --yes --no-wait 2>/dev/null  # created by this run under a unique name
elif denied_by_policy guardrail-allowed-rg-locations <<<"$out"; then
  echo "   PASS: denied by policy"
else
  echo "   FAIL or inconclusive: create was not denied by guardrail-allowed-rg-locations"; echo "$out" | head -20; fail=1
fi

echo "2. Oversized VM (preflight only) in $rg"
out=$(az deployment group validate -g "$rg" -f "$here/probe-vm.bicep" 2>&1)
if denied_by_policy guardrail-allowed-vm-skus <<<"$out"; then
  echo "   PASS: denied by policy"
else
  echo "   FAIL or inconclusive: preflight was not denied by guardrail-allowed-vm-skus"; echo "$out" | head -20; fail=1
fi

exit $fail
