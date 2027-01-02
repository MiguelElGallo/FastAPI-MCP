# Configuration and commands

Run the commands from the root of the repository. The Python environment uses version 3.12. The project records direct dependencies in `pyproject.toml`, the resolved versions in `uv.lock` and the deployment dependencies in `api/requirements.txt`.

## Application settings

The API reads five environment variables at startup. The desktop client can use the same five values from the shell or the selected `azd` environment.

| Variable | Value | Source |
| --- | --- | --- |
| `ENTRA_TENANT_ID` | Directory ID for the chosen subscription | Identity setup |
| `ENTRA_API_ID` | Application ID of the API, also its expected audience | Identity setup |
| `ENTRA_READER_ID` | Reader desktop application's client ID | Identity setup |
| `ENTRA_PLANNER_ID` | Planner desktop application's client ID | Identity setup |
| `FASTAPI_PUBLIC_URL` | HTTPS origin, for example `https://example.azurewebsites.net` | Bicep deployment output |

Use each registration’s Application (client) ID. Give the API and both clients distinct IDs. The origin excludes the `/mcp` path, query and fragment. Plain HTTP is permitted only for loopback development.

## Deployment settings

| Name | Example | Meaning |
| --- | --- | --- |
| `AZURE_ENV_NAME` | `stockroom` | Local deployment name, 3 to 32 letters, digits or hyphens |
| `AZURE_SUBSCRIPTION_ID` | Your selected subscription | Explicit Azure Resource Manager target |
| `AZURE_LOCATION` | `swedencentral` | Region for the group and App Service |
| `AZURE_RESOURCE_GROUP` | `rg-stockroom` | Dedicated resource group created by Bicep |

The identity script keeps a local record in `.azure/<environment>/stockroom-identities.json`. This record ties the selected subscription and directory to the app objects. Keep the directory out of version control.

## Commands

| Command | Effect |
| --- | --- |
| `azd env list` | Show local environments and the active selection |
| `azd env select <name>` | Switch to an existing environment |
| `uv run python scripts/identity.py setup --subscription <id>` | Set up registrations, scopes and client permissions |
| `azd up` | Package the API, provision infrastructure and deploy |
| `azd deploy api` | Redeploy application code to an existing site |
| `uv run python -m client --check` | Verify health, anonymous stock denial, MCP challenge and discovery without signing in |
| `uv run python scripts/check_tls.py "$ORIGIN"` | [Check TLS 1.3, the negotiated group and TLS 1.2 rejection](../how-to/tls.md) on the app and SCM |
| `uv run python -m client --profile reader` | Test inventory access and the expected planning denial |
| `uv run python -m client --profile planner` | Test inventory and the planning preview |
| `azd down` | Remove the environment's Azure resources |
| `uv run python scripts/identity.py delete --subscription <id>` | Delete the recorded app registrations after ownership checks |

The desktop client defaults to Reader. An expected Reader denial is part of a passing run. Review the [cleanup procedure](../how-to/cleanup.md) before either deletion command.

## Local checks

These commands exercise the project without creating Azure resources.

```bash
uv sync --frozen
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run zensical build --clean --strict
```

To browse a local copy of this guide, run `uv run zensical serve` and open the URL it prints. The [Zensical](https://zensical.org/) site uses its modern theme with a custom palette and an interactive stock example.

The [Entra MCP example](https://github.com/pamelafox/entra-cimd-mcp-server/blob/1517403d52ab490e936b46c491ad3bea1093358b/pyproject.toml) and [Python MCP workshop](https://github.com/pamelafox/python-mcp-workshop/blob/88c9e0dedab905c8d0b7b27368ab2e3442903b58/pyproject.toml) by Pamela Fox use a 120-column Ruff configuration with `E`, `F`, `I` and `UP`. Stockroom matches those rules and targets its own Python 3.12 runtime. The workflow also runs `ty` on the application, client, setup script and tests. The API's `Annotated` fields keep constraints and descriptions together so both interfaces can explain a product code and target quantity.
