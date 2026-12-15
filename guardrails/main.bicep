// Act 1.1 cost guardrails, deployed once per subscription before any workload.
// Budgets notify; the policy assignments are the preventive control. See PLAN.md, R10 answer.
targetScope = 'subscription'

@description('Addresses that receive budget alerts. Passed at deploy time, never committed.')
param contactEmails array

@description('Monthly budget in the billing currency.')
param monthlyBudget int = 10

@description('Amount of the alert-delivery test budget. Its 1% threshold fires on the first cent of real cost.')
param testBudget int = 1

@description('Regions where resources and resource groups may be created.')
param allowedLocations array = [
  'westus2'
]

@description('VM sizes that may be deployed. Defaults to the three burstable sizes the free account covers.')
param allowedVmSkus array = [
  'Standard_B1s'
  'Standard_B2pts_v2'
  'Standard_B2ats_v2'
]

@description('First of the current month; a budget start date must fall inside the current period.')
param startDate string = '${utcNow('yyyy-MM')}-01'

resource budget 'Microsoft.Consumption/budgets@2023-11-01' = {
  name: 'subscription-monthly'
  properties: {
    category: 'Cost'
    amount: monthlyBudget
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: {
      actual50: { enabled: true, operator: 'GreaterThan', threshold: 50, thresholdType: 'Actual', contactEmails: contactEmails }
      actual100: { enabled: true, operator: 'GreaterThan', threshold: 100, thresholdType: 'Actual', contactEmails: contactEmails }
      forecast100: { enabled: true, operator: 'GreaterThan', threshold: 100, thresholdType: 'Forecasted', contactEmails: contactEmails }
    }
  }
}

// Proves alert delivery end to end. Delete it once the email has arrived.
resource alertTest 'Microsoft.Consumption/budgets@2023-11-01' = {
  name: 'alert-delivery-test'
  properties: {
    category: 'Cost'
    amount: testBudget
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: {
      actual1: { enabled: true, operator: 'GreaterThanOrEqualTo', threshold: 1, thresholdType: 'Actual', contactEmails: contactEmails }
    }
  }
}

var builtIn = {
  allowedLocations: 'e56962a6-4747-49cd-b67b-bf8b01975c4c'
  allowedRgLocations: 'e765b5de-1225-4ba3-bd56-1ac6695af988'
  allowedVmSkus: 'cccc23c7-8427-4f53-ad12-b6a63eb452b3'
}

resource locations 'Microsoft.Authorization/policyAssignments@2024-04-01' = {
  name: 'guardrail-allowed-locations'
  properties: {
    displayName: 'Guardrail: allowed locations'
    policyDefinitionId: tenantResourceId('Microsoft.Authorization/policyDefinitions', builtIn.allowedLocations)
    parameters: { listOfAllowedLocations: { value: allowedLocations } }
  }
}

resource rgLocations 'Microsoft.Authorization/policyAssignments@2024-04-01' = {
  name: 'guardrail-allowed-rg-locations'
  properties: {
    displayName: 'Guardrail: allowed resource group locations'
    policyDefinitionId: tenantResourceId('Microsoft.Authorization/policyDefinitions', builtIn.allowedRgLocations)
    parameters: { listOfAllowedLocations: { value: allowedLocations } }
  }
}

resource vmSkus 'Microsoft.Authorization/policyAssignments@2024-04-01' = {
  name: 'guardrail-allowed-vm-skus'
  properties: {
    displayName: 'Guardrail: allowed VM sizes'
    policyDefinitionId: tenantResourceId('Microsoft.Authorization/policyDefinitions', builtIn.allowedVmSkus)
    parameters: { listOfAllowedSKUs: { value: allowedVmSkus } }
  }
}
