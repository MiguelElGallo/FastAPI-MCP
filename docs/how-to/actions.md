# Plan a GitHub Actions deployment

The published documentation lives on GitHub Pages. The tutorial deploys the API from your workstation. To move that second task into GitHub Actions, keep deployment permissions separate from the two desktop clients.

## Prepare a deployment identity

1. Deploy once from a trusted workstation. Keep the identity setup and deletion scripts with the directory operator.
2. Create a protected GitHub environment for the application. Restrict its deployment branches and configure approvals where available.
3. Give a dedicated deployment identity a [federated credential for that GitHub environment](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-azure). Match the organization, repository and environment exactly. GitHub can then exchange a short-lived OpenID Connect (OIDC) token for Azure access.
4. Limit the identity's permissions to the intended release task. An app-only release to an existing site needs fewer rights than a subscription-level Bicep deployment that creates a resource group.

## Choose a release task

For a code change, restore the selected `azd` environment and its non-secret configuration on a trusted runner, authenticate with federation, then run `azd deploy api`. For infrastructure changes, review the Bicep preview and subscription scope before a separate `azd up` approval.

The relevant job permissions are shown below. This fragment alone does not authenticate or deploy anything.

```yaml
permissions:
  contents: read
  id-token: write
```

Review the [Azure Developer CLI pipeline options](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/pipeline-advanced-features) before using `azd pipeline config`. It can create or update identities, permissions and repository settings. Keep the deployed app's environment values separate from the runner's Azure login details. Never upload `.azure/` or an interactive user's access token as an artifact.

## Verify the boundary

After deployment, check `/health` for 200 and anonymous inventory access for 401. Run the two interactive profiles from your workstation. A release identity should have no need to sign in as Reader or Planner.
