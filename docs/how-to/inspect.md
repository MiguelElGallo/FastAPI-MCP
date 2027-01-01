# Inspect a token safely

Use this check after deployment to find out which client signed in and which permissions the API accepted. You never need to paste a token into a decoder.

## Compare the profiles

From the repository root, confirm the active environment with `azd env list`. Run each profile using the same account.

```bash
uv run python -m client --profile reader
uv run python -m client --profile planner
```

Compare the two lines labeled `Verified` and `Claims` in the terminal. The client prints aliases for identifiers and the actual remaining lifetime. Here is a Reader example.

```text
Verified    ver 2.0   aud Stockroom   tid matched   azp reader
Claims      scp Inventory.Read   expires in 3584s
```

In the second run, look for `azp planner` and `scp Inventory.Read Inventory.Plan`. The number of seconds will vary.

## Understand the server response

The CLI builds those lines from the API's response to `GET /api/session`. The server returns a small selection of verified claims. This example of the underlying JSON uses fictional, masked IDs and an illustrative lifetime.

```json
{
  "ver": "2.0",
  "tid": "1111…aaaa",
  "aud": "2222…bbbb",
  "azp": "3333…cccc",
  "scp": "Inventory.Read",
  "expires_in": 3584
}
```

| Field | What to check |
| --- | --- |
| `ver` | Both runs use version `2.0` of the Entra access token format. |
| `tid` | The masked tenant ID stays the same. |
| `aud` | The audience stays the same because both clients call the Stockroom API. |
| `azp` | The authorized party identifies the client application. It normally looks different when you switch profiles. |
| `scp` | Reader has `Inventory.Read`. Planner also has `Inventory.Plan`. |
| `expires_in` | The server calculates the remaining lifetime in seconds from the expiry time. This value changes. |

The API checks full IDs before masking. You cannot establish identity from a prefix and suffix alone. A token with the wrong audience or tenant fails before the API can return the summary.

## Verify the access decision

Check the REST preview and the MCP tool list in the same run. With Reader, expect 403 and no planning tool. With Planner, expect an order preview of six and a visible `plan_restock` tool. If these disagree, [check the deployment and identities](troubleshoot.md).

!!! warning "Keep the bearer token private"
    A bearer token can grant access to anyone who holds it. Avoid HTTP trace logs, online JWT decoders, screenshots of sign-in URLs and dumps of the MSAL result. The [Microsoft identity platform guidance](https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens) assigns access-token validation to the API. This client only presents the token and shows the server's summary.
