---
title: Step-by-step video
hide:
  - navigation
  - toc
---

# Deploy Stockroom and follow the access token

Deploy with `azd`, inspect three Microsoft Entra registrations and see how one access token lets the Python client call both REST and MCP.

<div class="lab-film lab-extended">
  <video id="walkthrough" controls playsinline preload="metadata" width="1920" height="1080" poster="../assets/walkthrough.jpg" aria-label="Step-by-step Azure deployment, Entra configuration and token verification">
    <source src="../assets/walkthrough.mp4" type="video/mp4">
    <track src="../assets/walkthrough.vtt" kind="captions" label="English" srclang="en">
  </video>
  <div class="lab-chapters" role="group" aria-label="Video chapters">
    <strong>English tutorial · 7 min 30 s</strong>
    <button type="button" data-start="0"><span>00:00</span> One token for two interfaces</button>
    <button type="button" data-start="18"><span>00:18</span> Prepare the project</button>
    <button type="button" data-start="54"><span>00:54</span> Select the azd environment</button>
    <button type="button" data-start="90"><span>01:30</span> Register the API and clients</button>
    <button type="button" data-start="126"><span>02:06</span> Check scopes and permissions</button>
    <button type="button" data-start="162"><span>02:42</span> Verify the redirect URI</button>
    <button type="button" data-start="180"><span>03:00</span> Preview and run azd up</button>
    <button type="button" data-start="234"><span>03:54</span> Check the live deployment</button>
    <button type="button" data-start="270"><span>04:30</span> Discover MCP and sign in</button>
    <button type="button" data-start="324"><span>05:24</span> Follow the PKCE exchange</button>
    <button type="button" data-start="360"><span>06:00</span> Validate the access token</button>
    <button type="button" data-start="396"><span>06:36</span> Compare Reader and Planner</button>
    <button type="button" data-start="432"><span>07:12</span> Test failures and clean up</button>
  </div>
</div>

[Open the full MP4](../assets/walkthrough.mp4) · [English captions](../assets/walkthrough.vtt) · [Written tutorial](first-run.md) · [Short demo](../index.md#demo)

The video uses real Entra screenshots, the first deployment’s `azd up` log and terminal output from both clients. The command above each terminal is the one to run. The `cat` commands inside the terminal display recorded results. The PKCE diagram illustrates the private exchange. Account details, codes and bearer tokens stay off screen.

## Run the commands

Start at the repository root. Follow the [workstation setup](first-run.md#1-prepare-your-workstation) to install dependencies, sign in with both CLIs and set `SUB` to your chosen subscription ID. Check [F1 availability and costs](../how-to/cleanup.md#before-you-deploy) first.

For a fresh deployment, choose an unused environment name. The commands below assume `rg-stockroom` is available. If you already deployed Stockroom, select that environment with `azd env select <name>` and skip to the [health check](#check-the-deployment-and-sign-in).

```bash
azd env new stockroom --subscription "$SUB" --location swedencentral
uv run python scripts/identity.py setup --subscription "$SUB"
```

In **Microsoft Entra ID → App registrations → All applications**, search for `Stockroom`. Match the registrations to [these portal screenshots](../how-to/portal.md). Keep your local `.azure/` folder for cleanup.

| Open | Check |
| --- | --- |
| API → Expose an API | `Inventory.Read` and `Inventory.Plan` are enabled. Both clients appear under Authorized client applications. |
| Reader → API permissions | Reader requests `Inventory.Read`. |
| Planner → API permissions | Planner requests both delegated permissions. |
| Each client → Authentication | The desktop redirect URI is `http://localhost`. |

Preview the infrastructure changes.

```bash
azd provision --preview
```

Check the target group, Linux F1 plan and web app. If they match your environment, deploy the service and wait for the command to finish.

```bash
azd up
```

## Check the deployment and sign in

The video uses curl. The current desktop client can check the same endpoints and validate MCP discovery in one command. Both the app and deployment host now [require TLS 1.3](../how-to/tls.md).

```bash
uv run python -m client --check
```

Expect **200** for health and **401 Unauthorized** from the protected stock and MCP endpoints. Run each profile in turn, using the same account.

```bash
uv run python -m client --profile reader
uv run python -m client --profile planner
```

1. **Get the token.** The client checks the MCP challenge and discovery metadata. After sign-in, the browser returns an authorization code to the local Python process. The Microsoft Authentication Library (MSAL) exchanges the code and a [PKCE verifier](../explanation/authentication.md#what-the-browser-does) for an access token.
2. **Verify the request.** The client sends the token in the `Authorization` header. The API checks its signature, issuer, lifetime, tenant, audience, user, client ID and scopes. The client checks the [masked summary](../how-to/inspect.md) from `GET /api/session` against its selected profile. Keep the token itself private.
3. **Compare the results.** Both clients see 14 notebooks. Reader gets a **403** for the REST preview and a denied MCP tool call. Planner can preview six more notebooks through either interface. No order is placed.

To see how the API rejects invalid tokens, run the server tests with local signing fixtures.

```bash
uv run pytest -q tests/test_server.py
```

[Trace sign-in in the diagrams](../explanation/authentication.md) · [Troubleshoot a run](../how-to/troubleshoot.md) · [Clean up Azure and Entra](../how-to/cleanup.md)
