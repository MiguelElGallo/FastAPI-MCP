param location string
param tags object
param tenantId string
param apiId string
param readerId string
param plannerId string

var suffix = uniqueString(resourceGroup().id)
resource plan 'Microsoft.Web/serverfarms@2024-11-01' = {
  name: 'plan-${suffix}'
  location: location
  tags: tags
  kind: 'linux'
  sku: {
    name: 'F1'
    tier: 'Free'
  }
  properties: {
    reserved: true
  }
}

resource app 'Microsoft.Web/sites@2024-11-01' = {
  name: 'stockroom-${suffix}'
  location: location
  kind: 'app,linux'
  tags: union(tags, { 'azd-service-name': 'api' })
  properties: {
    httpsOnly: true
    serverFarmId: plan.id
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.12'
      appCommandLine: 'python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log'
      // App Service negotiates the key exchange separately on each TLS 1.3 connection.
      minTlsVersion: '1.3'
      scmMinTlsVersion: '1.3'
      ftpsState: 'Disabled'
      alwaysOn: false
    }
  }
}

resource ftp 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2024-11-01' = {
  parent: app
  name: 'ftp'
  properties: { allow: false }
}
resource scm 'Microsoft.Web/sites/basicPublishingCredentialsPolicies@2024-11-01' = {
  parent: app
  name: 'scm'
  properties: { allow: false }
}

var origin = 'https://${app.properties.defaultHostName}'
resource settings 'Microsoft.Web/sites/config@2024-11-01' = {
  parent: app
  name: 'appsettings'
  properties: {
    SCM_DO_BUILD_DURING_DEPLOYMENT: 'true'
    FASTAPI_PUBLIC_URL: origin
    ENTRA_TENANT_ID: tenantId
    ENTRA_API_ID: apiId
    ENTRA_READER_ID: readerId
    ENTRA_PLANNER_ID: plannerId
    FASTMCP_SERVER_SHOW_BANNER: 'false'
  }
}

output origin string = origin
