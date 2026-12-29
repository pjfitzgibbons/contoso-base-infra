# Subscription guardrails (Act 1.1)

Deployed once per subscription, before any workload.

| Piece | Kind | What it does |
|---|---|---|
| `subscription-monthly` budget | Notification | Emails at 50% and 100% actual, 100% forecast. Stops nothing. |
| `alert-delivery-test` budget | Notification | 1% of 1 unit: fires on the first cent of real cost, to prove mail arrives. |
| `guardrail-allowed-locations` | Policy, Deny | Resources only in `allowedLocations`. |
| `guardrail-allowed-rg-locations` | Policy, Deny | Resource groups only in `allowedLocations`. |
| `guardrail-allowed-vm-skus` | Policy, Deny | VMs only in the free-account burstable sizes. |

## Run

Cost Management features can take up to 48 hours to work on a new subscription, so the budgets may
fail on the first day.

```bash
az login
az deployment sub create -l westus2 -f guardrails/main.bicep \
  -p contactEmails='["you@example.com"]'
az group create -n rg-guardrail-probe-westus3 -l westus3
guardrails/verify.sh rg-guardrail-probe-westus3
```

The deployment command keeps `-l westus2`: that is only where Azure stores the deployment record, and
it can't change for an existing deployment name. The resources go in `westus3`.

`verify.sh` exits 0 when both probes are denied by policy.

## Prove alert delivery

Budgets are evaluated every 24 hours against cost data that lags 8–24 hours, so the test alert
arrives a day or two after the first billed cent. Once the email arrives, delete the test budget:

```bash
az consumption budget delete --budget-name alert-delivery-test
```
