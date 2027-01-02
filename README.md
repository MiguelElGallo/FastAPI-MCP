# Stockroom · FastAPI, MCP and Microsoft Entra ID

[Documentation](https://miguelelgallo.github.io/FastAPI-MCP/) · [Short demo](https://miguelelgallo.github.io/FastAPI-MCP/#demo) · [Step-by-step video](https://miguelelgallo.github.io/FastAPI-MCP/tutorial/walkthrough/) · [Deploy the sample](https://miguelelgallo.github.io/FastAPI-MCP/tutorial/first-run/) · [Sign-in diagrams](https://miguelelgallo.github.io/FastAPI-MCP/explanation/authentication/)

There are 14 field notebooks on the shelf. You need 20. Stockroom shows how one Python service answers that question through REST and the Model Context Protocol (MCP), using a single Microsoft Entra access token per client run.

| Desktop profile | Check stock | Preview a restock |
| --- | --- | --- |
| Reader | 14 available | REST returns 403. MCP hides the tool and rejects a direct call. |
| Planner | 14 available | Both interfaces propose 6 more notebooks. |

The catalog is fictional and read-only. You can try the profile switch on the [home page](https://miguelelgallo.github.io/FastAPI-MCP/) without signing in.

## Run locally without Azure

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.12, run the tests and preview the documentation.

```bash
uv sync --frozen
uv run pytest -q
uv run zensical serve
```

## Deploy on Azure

Follow the [guided tutorial](docs/tutorial/first-run.md) for permissions, sign-in and expected results. The example uses a new environment called `stockroom`. Check that `rg-stockroom` is unused and [review potential subscription charges](docs/how-to/cleanup.md) first. The template requests App Service Linux F1 and has no paid fallback.

```bash
az login
azd auth login
SUB='<subscription-id>'
azd env new stockroom --subscription "$SUB" --location swedencentral
uv run python scripts/identity.py setup --subscription "$SUB"
azd up
uv run python -m client --check
uv run python -m client --profile reader
uv run python -m client --profile planner
```

The app and its deployment endpoint require TLS 1.3. The `--check` command verifies health, anonymous stock denial and MCP discovery before sign-in. [Check both TLS endpoints](docs/how-to/tls.md) with OpenSSL 3.5 or later to see the negotiated key exchange and verify TLS 1.2 rejection.

Use the same account for both browser sign-ins. The [desktop client](client/) uses MSAL with PKCE and shows a [verified claim summary](docs/how-to/inspect.md) without printing the access token. Each profile selects a public client registration. Real purchasing applications also need server-side user entitlements.

**Cleanup** covers two separate systems. [Review the resources](docs/how-to/cleanup.md) before running `azd down`, then use `uv run python scripts/identity.py delete --subscription "$SUB"` for the recorded registrations. Keep the local `.azure/` folder until both steps finish.

## Explore the implementation

- [FastAPI routes and MCP tools](api/stockroom/__init__.py) share the [inventory functions](api/stockroom/catalog.py) and [token verifier](api/stockroom/security.py).
- [Entra setup](scripts/identity.py) registers one API and two desktop clients without creating client secrets.
- [Bicep](infra/) and [azure.yaml](azure.yaml) configure the web app. [GitHub Actions with OIDC](docs/how-to/actions.md) is an optional release path.
- [Why two client IDs?](docs/explanation/authorization.md) explains the permission model and credits [Pamela Fox's preauthorized client example](https://blog.pamelafox.org/2026/04/building-mcp-servers-with-entra-id-and.html).

[MIT license](LICENSE)
