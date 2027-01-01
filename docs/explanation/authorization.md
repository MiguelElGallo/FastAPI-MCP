# Why two client IDs?

Imagine the same employee opening a stock counter and a purchasing planner. Both applications need to know the current count. Only the planner needs to calculate a restock. This lab models the two applications with two profiles of one Python desktop client.

## One API, two permission sets

The API registration exposes two delegated permissions, also called **scopes**. A delegated permission lets a client call the API on a signed-in user's behalf. The setup script preauthorizes each client for its own set.

| Client | Granted scopes | Count stock | Preview an order |
| --- | --- | --- | --- |
| Reader | `Inventory.Read` | Yes | No |
| Planner | `Inventory.Read`, `Inventory.Plan` | Yes | Yes |

Microsoft Entra can include [preauthorized permissions](https://learn.microsoft.com/en-us/entra/identity-platform/scopes-oidc#preauthorization) in an access token even when the client asks for fewer scopes. Separate client IDs make the difference repeatable. Stockroom also checks the authorized client ID (`azp`) before permitting planning, so a Reader token that unexpectedly contains both scopes still cannot preview an order.

## Discoverability and enforcement

Reader sees `get_stock` in the MCP tool list. Planner also sees `plan_restock`. Hiding a tool helps an assistant offer relevant choices. The direct call check matters because a caller might already know the tool name.

Both clients can be used by the same person. A public client ID identifies a registration and cannot prove that a particular binary launched it. Anyone in the demo tenant allowed to use Planner can choose it. For real purchasing decisions, enforce user or group entitlements and per-item authorization on the server. A restock preview here never creates an order.

## Where the pattern comes from

[Pamela Fox's guide to preauthorized MCP clients](https://blog.pamelafox.org/2026/04/building-mcp-servers-with-entra-id-and.html) explains how a registered client can discover a protected server and sign in directly with Entra. Her [identity-aware MCP server on GitHub](https://github.com/pamelafox/azure-cosmosdb-identity-aware-mcp-server) goes further with Cosmos DB and Microsoft Graph group checks.

Stockroom adapts the discovery and token verification approach to two dedicated desktop registrations. [FastMCP's Azure integration](https://gofastmcp.com/docs/integrations/azure) verifies access tokens using public keys. The fixed catalog keeps storage, downstream consent and an OAuth proxy out of this deployment. An arbitrary third-party client would need its own reviewed registration and corresponding API policy.

For a different client registration model, see Pamela Fox's [Entra CIMD proof of concept](https://github.com/pamelafox/entra-cimd-mcp-server). It explores client ID metadata documents and a verified domain. This tutorial deliberately uses pre-registered clients and the default App Service hostname.
