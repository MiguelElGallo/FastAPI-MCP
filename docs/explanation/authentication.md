---
hide:
  - toc
---

# How sign-in works

Stockroom has one inventory service with two entry points. A REST client requests a URL. An MCP client discovers and calls a named tool. Both can ask for the same notebook because both entry points use the same Python catalog.

[Open the architecture diagram at full size](../diagrams/architecture.html)

<div class="lab-figure">
<iframe class="lab-diagram" src="../diagrams/architecture.html" title="Architecture of the two inventory interfaces" height="688" loading="lazy"></iframe>
</div>

## Why start with a 401?

The first anonymous MCP request asks the service how it expects the client to sign in. The HTTP 401 response includes a `WWW-Authenticate` header pointing to a protected resource metadata document.

The client already knows the expected site, tenant and API. It checks the metadata URL against the configured site before fetching the document. It then verifies the resource, authority, supported scopes and bearer method. This prevents a different site from silently choosing where the client should sign in.

Discovery is public. The authority URL contains the tenant ID, and the scope URIs include the API's application ID. These identifiers help route requests. They grant no access by themselves.

[Open the sign-in sequence at full size](../diagrams/sign-in.html)

<div class="lab-figure">
<iframe class="lab-diagram" src="../diagrams/sign-in.html" title="Sequence from the anonymous challenge through the authenticated responses" height="856" loading="lazy"></iframe>
</div>

## What the browser does

Microsoft Entra ID authenticates the user. The desktop client uses the [Microsoft Authentication Library for Python](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens) (MSAL) to start the authorization code flow. The browser sends a short-lived code back to the client's loopback listener.

Proof Key for Code Exchange (PKCE) ties that code to the client session that began sign-in. MSAL creates a random verifier, includes a derived challenge in the authorization request and presents the verifier when redeeming the code. A desktop app can use this flow without distributing a client secret.

## What the API checks

MSAL returns an access token for the Stockroom API. The client keeps it in memory and sends `Authorization: Bearer <access-token>` for both REST and MCP. The API validates the signature against the tenant's signing keys and checks the token lifetime, issuer, tenant, audience, delegated user, client ID and scopes. See [Microsoft's guidance on validating claims](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation).

The client shows selected, [server-verified fields](../how-to/inspect.md). The API neither forwards the access token to Microsoft Graph nor needs a credential for a downstream API. The operator uses Graph separately during registration.

## Why protect both entry points?

[FastAPI's MCP integration](https://fastapi.tiangolo.com/tutorial/mcp/#dependencies-and-authentication) uses FastMCP for MCP requests. A dependency attached to a REST route has no effect on a tool call. The API attaches the same verifier to the REST dependencies and to `app.mcp(auth=...)`. The planning route and tool each add the [Planner permission check](authorization.md).
