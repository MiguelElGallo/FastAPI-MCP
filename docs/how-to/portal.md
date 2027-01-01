# Check the three registrations in Azure

After [registering the API and clients](../tutorial/first-run.md#2-register-the-api-and-clients), you can check their permissions without changing anything. These screenshots show the `stockroom27` environment deployed in Sweden Central. The registrations live in the subscription's Microsoft Entra directory.

## Find your deployment

In the [Azure portal](https://portal.azure.com/), switch to the directory for your subscription. Open **Microsoft Entra ID → App registrations → All applications**. Filter by `Stockroom`. Find your environment's three entries ending in `api`, `planner` and `reader`.

![Filtered list of the Stockroom API, Planner and Reader registrations](../assets/entra/list.jpg)

Compare each **Application (client) ID** with your local settings. For example, run `azd env get-value ENTRA_READER_ID` to identify Reader. Use `ENTRA_PLANNER_ID` and `ENTRA_API_ID` for the other two. Keep the output local.

## Check what the API allows

Open the **API** registration and select **Expose an API**. Check that the Application ID URI is `api://<API-client-ID>` and that both inventory scopes are enabled. The screenshot masks the URI and full scope names.

![Two enabled scopes for reading the sample inventory and previewing restock quantities](../assets/entra/expose.png)

Under **Authorized client applications**, match each client ID to its registration. Open each entry to check the selected scopes, then close it without saving.

| Client ID | Preauthorized scopes |
| --- | --- |
| `ENTRA_READER_ID` | `Inventory.Read` |
| `ENTRA_PLANNER_ID` | `Inventory.Read` and `Inventory.Plan` |

## Check what each client requests

Return to **All applications**. Open **Reader → API permissions**. Look for one delegated permission under the Stockroom API.

![Reader requests Inventory.Read](../assets/entra/reader-perms.jpg)

Repeat with **Planner → API permissions**. Planner requests both delegated permissions.

![Planner requests Inventory.Read and Inventory.Plan](../assets/entra/planner-perms.jpg)

The **Status** column can be blank. Leave **Grant admin consent** untouched. These clients use the Stockroom API's [preauthorization](../explanation/authorization.md). Neither client needs Microsoft Graph permissions.

For each desktop client, open **Authentication (Preview)**. Under **Mobile and desktop applications**, verify that the redirect URI is `http://localhost`. This lets the browser return an authorization code to the local Python client.

![Mobile and desktop redirect URI set to http://localhost](../assets/entra/loopback.jpg)

## Verify the issued permissions

**API permissions** lists what a client requests. The access token's `scp` claim shows what Entra granted for that sign-in. After deploying, run both profiles with the same account.

```bash
uv run python -m client --profile reader
uv run python -m client --profile planner
```

Compare `scp` in the [verified claim summaries](inspect.md) with the table above. Reader should get REST 403 and a denied MCP planning call. Planner should see both interfaces propose six notebooks.
