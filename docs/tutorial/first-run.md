# Check inventory through REST and MCP

You need 20 field notebooks for a workshop. The catalog calls this product `NB-01`. You will deploy a small Python service, sign in twice with the same account and see which client can calculate the shortfall.

A **profile** selects a registered desktop application. **Reader** can count notebooks. **Planner** can also preview a restock. Neither can place an order. Each run uses one access token for both interfaces.

## 1. Prepare your workstation

You need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), Python 3.12, the [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) (`az`), the [Azure Developer CLI](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/install-azd) (`azd`) and a browser on the same machine. Run the commands in Bash or Zsh.

Use a development subscription where you can deploy Bicep at subscription scope, create a resource group and deploy App Service. In its Microsoft Entra directory, you also need permission to register applications and create service principals. You can [run the tests locally](../reference/configuration.md#local-checks) without cloud access.

```bash
git clone https://github.com/MiguelElGallo/FastAPI-MCP.git
cd FastAPI-MCP
uv sync --frozen
az login
azd auth login
```

Sign in to both tools with the same account and directory. Replace the placeholder with your subscription ID. Keep this terminal open for the rest of the tutorial.

```bash
SUB='<subscription-id>'
az account show --subscription "$SUB" --query '{name:name,state:state}'
az group exists --name rg-stockroom --subscription "$SUB"
```

Check the name, look for `Enabled`, and make sure the group check returns `false`. If it returns `true`, choose a fresh environment name and substitute it for `stockroom` in the environment and group names throughout this guide.

!!! warning "Check costs before deploying"
    Bicep requests a [free Linux F1 plan](https://azure.microsoft.com/en-us/pricing/details/app-service/linux/). Regional capacity, subscription policies and services such as Defender can change availability or add charges. [Check your subscription](../how-to/cleanup.md#before-you-deploy) before continuing. The template does not upgrade to a paid plan.

## 2. Register the API and clients

An `azd` environment keeps deployment settings together on your machine. Create one for this lab, then use its subscription to identify the right directory.

```bash
azd env new stockroom --subscription "$SUB" --location swedencentral
uv run python scripts/identity.py setup --subscription "$SUB"
```

The script uses your signed-in Azure CLI session to register the API, Reader and Planner. It preauthorizes each client for its own permissions and saves the application IDs in the selected environment. No client secret is needed.

Keep `.azure/stockroom/` private and intact. You will need its registration record for cleanup.

You can [check all three registrations in the Azure portal](../how-to/portal.md) before deploying.

## 3. Deploy with one command

```bash
azd up
```

The Azure Developer CLI packages the Python service, applies the Bicep template and deploys the app. The app and its deployment endpoint require TLS 1.3. Wait for deployment to finish, then check both interfaces without signing in.

```bash
uv run python -m client --check
```

Expect **200** for health, **401 Unauthorized** for stock and MCP, and a successful metadata check. The first call can take longer while the free worker starts. If the connection fails before you see a status code, [check the TLS handshake](../how-to/tls.md).

## 4. Count notebooks as Reader

```bash
uv run python -m client --profile reader
```

The client sends a request to `/mcp` without a token and checks the sign-in instructions returned with the 401. Your browser opens the Microsoft sign-in page. Sign in with an account from the directory you used above, then return to the terminal.

Look for these lines. The number of seconds remaining on your token will vary.

```text
Verified    ver 2.0   aud Stockroom   tid matched   azp reader
Claims      scp Inventory.Read   expires in 3584s
MCP tools   get_stock
REST + MCP  NB-01   Field notebook   14 available
MCP         stockroom://catalog   3 items   stock_check(NB-01)
Read only   REST 403   plan_restock hidden and direct MCP call denied
```

The REST restock preview returns **403 Forbidden**. MCP leaves `plan_restock` out of the tool list and rejects a direct call. Both decisions are intentional.

## 5. Preview a restock as Planner

```bash
uv run python -m client --profile planner
```

Use the **same account**. The browser may reuse your existing Microsoft session. Compare `scp`, the list of delegated permissions, with the Reader run. Planner has both `Inventory.Read` and `Inventory.Plan`.

The tool list now includes `plan_restock`. The client checks that both interfaces return the same preview for a target of 20.

```text
Verified    ver 2.0   aud Stockroom   tid matched   azp planner
Claims      scp Inventory.Read Inventory.Plan   expires in 4210s
MCP tools   get_stock, plan_restock
REST + MCP  NB-01   Field notebook   14 available
MCP         stockroom://catalog   3 items   stock_check(NB-01)
REST + MCP  Target 20   order 6   preview only
Passed      One access token verified across both interfaces
```

You need **six more notebooks**. The catalog still holds 14. The preview changes no data.

## 6. Finish the lab

[Check the resource inventory and clean up](../how-to/cleanup.md). When the results differ from the examples, [find the step that failed](../how-to/troubleshoot.md). To follow the access token from the browser to the API, see [how sign-in works](../explanation/authentication.md).
