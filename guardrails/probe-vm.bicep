// Policy probe only: verify.sh runs ARM preflight against this and never deploys it.
param location string = resourceGroup().location
param vmSize string = 'Standard_D96s_v5'

resource vm 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: 'guardrail-probe'
  location: location
  properties: {
    hardwareProfile: { vmSize: vmSize }
    storageProfile: {
      imageReference: { publisher: 'Canonical', offer: 'ubuntu-24_04-lts', sku: 'server', version: 'latest' }
    }
    osProfile: { computerName: 'probe', adminUsername: 'probe', linuxConfiguration: { disablePasswordAuthentication: true } }
    networkProfile: { networkInterfaces: [] }
  }
}
