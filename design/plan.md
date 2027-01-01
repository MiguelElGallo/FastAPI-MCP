# Stockroom · FastAPI, MCP and Microsoft Entra ID

## 1. Goal

Build a new, reproducible lab in an empty Python repository. Answer a concrete question twice with one access token per profile. How many field notebooks (NB-01) are available, and what quantity would bring the stock back to 20? The catalog holds 14. The preview calculates six without placing an order.

## 2. Scope and research

Use one explicitly selected development subscription and one new group in Sweden Central. Target zero incremental hosting cost using F1 only. No paid fallback, database, registry, persistent telemetry, premium Entra features or scheduled Azure releases. Retain only the free F1 plan, its web app and the three free demo registrations after evidence collection. Remove any chargeable resources from the lab. Never publish account identifiers, credentials, login pages or access tokens.

* [FastAPI MCP](https://fastapi.tiangolo.com/tutorial/mcp/) supplies app.mcp and Streamable HTTP. FastAPI dependencies alone leave tools open.
* [Pamela Fox on pre-authorized clients](https://blog.pamelafox.org/2026/04/building-mcp-servers-with-entra-id-and.html) and her [identity-aware sample](https://github.com/pamelafox/azure-cosmosdb-identity-aware-mcp-server) demonstrate token verification and protected resource discovery. Adapt her approach for a registered desktop client. No downstream Graph calls or group permissions in the app.
* [MSAL](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens) handles interactive PKCE. [Microsoft token validation](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation) informs shared policy. [FastMCP](https://gofastmcp.com/docs/integrations/azure) verifies access tokens using Entra signing keys.
* [App Service Linux pricing](https://azure.microsoft.com/en-us/pricing/details/app-service/linux/) and [limits](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/azure-subscription-service-limits#app-service-limits) allow a small demo with cold starts and a 60 CPU minute daily limit. [azd up](https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/azd-up-workflow) can package, provision and deploy it.

## 3. Components

* api/ holds one Python 3.12 FastAPI service, Pydantic catalog models, REST, MCP tools, a resource and a prompt. Only liveness, API documentation and discovery are public.
* client/ holds a Python desktop CLI using MSAL and the FastMCP client. Check the unauthenticated challenge and metadata against configured values. Keep tokens in memory. Print the server's redacted, verified claim summary and compare REST and MCP results.
* infra/ holds Bicep. scripts/ provisions three single-tenant registrations and their enterprise applications in the subscription's directory with Microsoft Graph through the signed-in operator. No client credentials. Persist only non-secret identifiers locally. Idempotent setup and scoped teardown.
* docs/ and .github/workflows/ provide a themed English Zensical site, a check workflow and a GitHub Pages deployment. The final film includes a captioned walkthrough and a reproducible edit. Azure deployment stays manual.

## 4. Recipe

Use the Azure Developer CLI (`azd`).

Use Bicep with an explicitly chosen subscription and region, one dedicated group, one Linux F1 plan and one HTTPS website, one Uvicorn worker. Pin versions for repeatable builds. Validate template, package, preview and permissions before azd up. Each user's local subscription choice is explicit. Never infer it from an unrelated resource.

## 5. Architecture

See [architecture](../docs/diagrams/architecture.html) and [sign-in](../docs/diagrams/sign-in.html). Use two dedicated public client IDs with distinct pre-authorizations. Reader gets Inventory.Read. Planner gets Inventory.Read and Inventory.Plan. Use Reader first. With only Read, the preview returns REST 403 and is unavailable over MCP. With both, calculate a proposed quantity. Use one interactive sign-in per profile. Entra includes previously granted permissions, so asking for fewer scopes with one client is unreliable. Use the same verifier for both surfaces. Require a signature, expiration, v2 issuer, tenant, API audience, a signed-in subject, allowed client and scopes. Reject tokens from unrelated resources. Bind to the actual HTTPS origin. Keep data fictional and read-only.

## 6. Capacity and safeguards

Check Microsoft.Web registration, regional F1 availability and resource group capacity in the selected subscription. The reference deployment had capacity for one new F1 plan and one site in Sweden Central. Verify the ARM preview before provisioning. Stop if the free plan is unavailable. Check billing by group and report delayed data distinctly. Verify retained SKUs and protect unrelated resources.

## 7. Gates

1. Research, plan, draw, review independently, revise.
2. Implement, lint, type-check and test. Exercise real HTTP with a local signing fixture, failure cases and tool discovery.
3. Review the implementation, fix findings, run tests again. Verify live 401, sign-in, claims, scopes, 403, REST/MCP parity, prompt and resource on F1.
4. Capture sanitized evidence, validate the teardown guard and free inventory, check site navigation, render and inspect the English film, review the four Diátaxis paths, mention GitHub Actions with OIDC in the film and publish via PR and GitHub Pages. Read back the public result.

## 8. Limits

This is a registered public client. A client ID alone cannot authenticate a public binary. No general dynamic registration, multi-tenant trust, production SLA, client secret, or automatic cloud pipeline is implied.
