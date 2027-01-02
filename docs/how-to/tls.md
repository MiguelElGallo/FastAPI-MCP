# Check TLS and key exchange

Stockroom's REST and MCP endpoints share one Azure App Service hostname. The deployment service (SCM, also called Kudu) has a second hostname. The template sets [both minimum TLS versions](https://learn.microsoft.com/en-us/azure/app-service/tls-minimum-version) to 1.3. An older client or deployment runner limited to TLS 1.2 can no longer connect. Local HTTP development and the browser's loopback sign-in callback are unchanged.

## Check compatibility before updating an existing site

1. Select the intended environment with `azd env select <name>`. Check the subscription and resource group.
2. Run `uv run python -m client --check`. The client checks health, the anonymous stock denial, the MCP challenge and discovery metadata. It skips browser sign-in.
3. Run the TLS check below from each client and deployment network. Both hosts should return a verified `TLSv1.3` result. An existing site with a 1.2 minimum can still report `accepted` for the older version. Test the actual deployment tooling and any proxies before changing the minimum.
4. Review the infrastructure preview before applying the change. Redeploying only the Python code leaves the site's TLS settings unchanged. In Azure, open **App Service → Settings → Configuration → General settings** to check both inbound minimums.
5. After the change, repeat the checks. Allow time for the front ends to update. Investigate any continuing TLS 1.2 acceptance even if Azure already shows 1.3.

## Sample both handshakes

Use the [OpenSSL command-line client](https://docs.openssl.org/3.5/man1/openssl-s_client/) version 3.5 or later. Check `openssl version` in the same shell that runs the monitor. Some Macs ship LibreSSL. If you have Homebrew OpenSSL 3 installed, run `export PATH="$(brew --prefix openssl@3)/bin:$PATH"` in that shell.

```bash
ORIGIN="$(azd env get-value FASTAPI_PUBLIC_URL)"
uv run --frozen python scripts/check_tls.py "$ORIGIN"
```

The script uses the template's default `https://<site>.azurewebsites.net` origin. It sends no HTTP requests or tokens. For each host it checks the certificate and hostname, observes the group chosen with the client's default TLS 1.3 group list, then tries a separate TLS 1.2 connection.

Each line is one JSON record with a UTC timestamp. Read the two hosts independently. If OpenSSL cannot complete the TLS 1.3 handshake, the script reports an error for that host and skips its TLS 1.2 check. In that case the record has no `tls12` field.

| Field | Expected | What to investigate |
| --- | --- | --- |
| `status` and `group` | `hybrid` and a recognized group such as `X25519MLKEM768` | `classical` means this connection used a classical group. Check client policy, proxies and the Azure front end. `unknown` means the group needs review. `error` means the handshake or measurement failed. |
| `tls12` | `rejected` | `accepted` means TLS 1.2 succeeded. `inconclusive` means the client did not see a protocol-version rejection. Check connectivity and client policy. |

For ongoing monitoring, schedule the command with a fixed origin on a trusted runner. Keep the two JSON records and alert on nonzero exits. Exit **0** requires hybrid key exchange and explicit TLS 1.2 rejection on both hosts. Exit **1** means at least one check failed or was inconclusive. Exit **2** indicates an input or OpenSSL prerequisite problem. Stop scheduled checks when you remove the site.

## Understand the result

[Azure App Service negotiates hybrid key exchange](https://learn.microsoft.com/en-us/azure/app-service/overview-tls#post-quantum-hybrid-key-exchange) with compatible clients. TLS 1.3 also permits classical groups. The cipher name alone cannot identify the key exchange.

This probe samples connections from its own machine to the Azure front ends. It cannot describe every REST or MCP session, the connection to the worker or the Entra sign-in flow. The [Entra access token signature](https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens#validate-the-signature) is independent of TLS. Stockroom's Azure verifier still requires `RS256`.
