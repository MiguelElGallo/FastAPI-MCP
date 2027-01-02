# Troubleshoot a run

Start with the last successful step in your terminal. Keep access tokens, account details and browser callback URLs out of error reports.

## Setup or deployment failed

| Symptom | What to check |
| --- | --- |
| Subscription mismatch | Compare `azd env get-value AZURE_SUBSCRIPTION_ID` with the subscription you passed to `scripts/identity.py`. Use `azd env select <name>` to select the intended environment. |
| Cannot create an application | Check the account and directory in the Azure CLI. Ask the directory administrator whether you may create app registrations and service principals. Subscription permissions alone do not grant directory access. |
| An app is missing immediately after creation | Allow time for directory replication. Run setup again with the same environment and subscription. Keep the saved identity record. |
| F1 quota or policy failure | Check the subscription's App Service quota and allowed regions. Inspect the resource group for a partial deployment before retrying. Keep the F1 SKU. |
| Deployment succeeds but the site is unavailable | Allow time for the free worker to start. Check the App Service deployment log, the Python runtime and the Uvicorn startup command in `infra/web.bicep`. |

## Check the public endpoints

Run `uv run python -m client --check` from the repository root for a summary without sign-in. If the connection fails before HTTP, [check TLS on the app and deployment host](tls.md). Both require TLS 1.3. Check older clients and any proxy between your workstation and Azure.

To see the individual responses, use a TLS 1.3 capable curl. The commands send no credentials.

```bash
ORIGIN="$(azd env get-value FASTAPI_PUBLIC_URL)"
curl -i "$ORIGIN/health"
curl -i "$ORIGIN/.well-known/oauth-protected-resource/mcp"
curl -i -X POST "$ORIGIN/mcp" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"ping"}'
```

Look for **200**, **200**, then **401** with a Bearer challenge. The metadata includes the deployment URL and identifiers. Keep this output local.

- **403 even on health**. Check the App Service **Quotas** page. [CPU and bandwidth limits](https://learn.microsoft.com/en-us/azure/app-service/web-sites-monitor) can stop an F1 site until the quota resets.
- **Unexpected challenge or metadata**. Compare the configured origin with the deployed hostname. The metadata resource must end in `/mcp`, and the authority must match the configured tenant. Stop if a redirect or an unfamiliar hostname appears.
- **Shell and azd settings conflict**. Open a clean terminal at the repository root and select the intended environment. Check the [five settings](../reference/configuration.md#application-settings) together.

## Browser sign-in failed

Run the client on the same machine as the browser. Confirm that the desktop registration has the `http://localhost` redirect URI and that you are using the intended directory account. Check the registration for the profile you chose. Leave the client running while the browser redirects to the local listener.

## Sign-in worked but an operation failed

- **401 on inventory**. Run the client again for a fresh token. Check the API audience, tenant, client IDs, token version and `Inventory.Read` in the registration configuration.
- **403 only on the restock preview**. Expected for Reader. Use `uv run python -m client --profile planner` and check for both permissions in the [verified summary](inspect.md).
- **Unknown planning tool**. Reader cannot discover or call it. If Planner has the same problem, compare the token's client and scope with the [authorization rules](../explanation/authorization.md).
- **Stock or preview mismatch**. Confirm that the same version of the desktop code and API is deployed. Check the [sample catalog](../reference/interfaces.md#catalog) before modifying a test.
