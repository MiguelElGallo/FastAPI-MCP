# REST and MCP

All paths are relative to `FASTAPI_PUBLIC_URL`. Inventory operations require an Entra access token in the HTTP `Authorization` header using the Bearer scheme. Each token belongs to one API, tenant and registered client.

## REST endpoints

| Method and path | Access | Result |
| --- | --- | --- |
| `GET /health` | Public | `{"status":"ok"}` |
| `GET /docs` | Public | Interactive REST documentation |
| `GET /openapi.json` | Public | OpenAPI schema |
| `GET /api/session` | Reader or Planner | [Selected, masked claims](../how-to/inspect.md) with `Cache-Control: no-store` |
| `GET /api/stock/{sku}` | Reader or Planner | Product code, name and available units |
| `GET /api/plan/{sku}?target=20` | Planner | Quantity needed to reach the target |

An authorized `GET /api/stock/NB-01` returns the same product as the MCP `get_stock` tool.

```json
{"sku": "NB-01", "name": "Field notebook", "available": 14}
```

An authorized `GET /api/plan/NB-01?target=20` returns the same preview as `plan_restock`.

```json
{"sku": "NB-01", "target": 20, "order": 6}
```

## MCP interface

Streamable HTTP is available at `/mcp`. An anonymous POST receives a 401 challenge. Public metadata at `/.well-known/oauth-protected-resource/mcp` identifies the resource, authorization server, scopes and bearer transport. The sample client checks all four.

| Kind | Name or URI | Access | Behavior |
| --- | --- | --- | --- |
| Tool | `get_stock(sku)` | Reader or Planner | Returns an item |
| Tool | `plan_restock(sku, target=20)` | Planner | Returns the preview |
| Resource | `stockroom://catalog` | Reader or Planner | Returns the catalog as JSON |
| Prompt | `stock_check(sku)` | Reader or Planner | Produces a request to check stock for the supplied code |

A prompt produces text. It does not execute a tool or call an AI model. The desktop client reads both the resource and the prompt as part of its checks.

## Catalog

A stock keeping unit (`sku`) identifies one product. It has two uppercase ASCII letters, a hyphen and two digits. The in-memory catalog contains these examples.

| SKU | Name | Available | Order preview for target 20 |
| --- | --- | ---: | ---: |
| `NB-01` | Field notebook | 14 | 6 |
| `PN-02` | Fineliner | 32 | 0 |
| `CL-03` | Binder clip | 0 | 20 |

The integer `target` ranges from 0 to 10,000 inclusive. The preview returns `max(0, target - available)`. No operation changes the inventory.

## Errors

| Case | REST | MCP |
| --- | --- | --- |
| Missing or rejected access token | 401 | HTTP 401 before tool execution |
| Reader requests a preview | 403 | The planning tool is hidden. A direct call returns an error. |
| Unknown, well-formed SKU | 404 | Tool error |
| Invalid SKU or target | 422 | Input validation error |

A successful HTTP exchange can contain a failed tool result. Check the MCP result's error flag as well as the response status.
