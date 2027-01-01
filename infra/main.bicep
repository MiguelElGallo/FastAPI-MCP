targetScope = 'subscription'

@minLength(3)
@maxLength(32)
param environmentName string
param location string
param tenantId string
param apiId string
param readerId string
param plannerId string

var tags = {
  'azd-env-name': environmentName
  workload: 'stockroom-mcp'
}

resource group 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${environmentName}'
  location: location
  tags: tags
}

module web 'web.bicep' = {
  name: 'stockroom-${uniqueString(group.id)}'
  scope: group
  params: {
    location: location
    tags: tags
    tenantId: tenantId
    apiId: apiId
    readerId: readerId
    plannerId: plannerId
  }
}

output AZURE_RESOURCE_GROUP string = group.name
output FASTAPI_PUBLIC_URL string = web.outputs.origin
output SERVICE_API_ENDPOINT_URL string = web.outputs.origin
