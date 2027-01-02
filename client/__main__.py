"""Run with python -m client [--check | --profile reader|planner]."""

import argparse
import asyncio
import json
import logging
from collections.abc import Mapping

import httpx2
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from rich.console import Console

from .identity import DemoError, Settings, discover, load_settings, sign_in

console = Console(highlight=False, markup=False)
SKU = "NB-01"
TARGET = 20


def report(label: str, message: str) -> None:
    console.print(f"{label:<12}", style="bold cyan", end="")
    console.print(message)


def show_session(session: Mapping[str, object], settings: Settings) -> None:
    """Show the claims the API verified without decoding or displaying the token.

    Masked IDs help catch a mix-up between deployments. Authorization still
    depends on the server checking the full claims on every request.
    """
    identifiers = {"tid": settings.tenant, "aud": settings.api, "azp": settings.client}
    for key, value in identifiers.items():
        if session.get(key) != f"{value[:4]}…{value[-4:]}":
            raise DemoError("The verified session does not match the configured profile.")
    lifetime = session.get("expires_in")
    if (
        session.get("ver") != "2.0"
        or session.get("scp") != " ".join(settings.scopes)
        or type(lifetime) is not int
        or lifetime <= 0
    ):
        raise DemoError("Check the verified token version, lifetime and granted scopes.")
    report("Verified", f"ver 2.0   aud Stockroom   tid matched   azp {settings.profile}")
    report("Claims", f"scp {' '.join(settings.scopes)}   expires in {lifetime}s")


def mcp_http(
    headers: dict[str, str] | None = None,
    timeout: httpx2.Timeout | None = None,
    auth: httpx2.Auth | None = None,
    *,
    follow_redirects: bool = False,
) -> httpx2.AsyncClient:
    """Keep the bearer token on the exact MCP endpoint checked during discovery."""
    # FastMCP passes follow_redirects=True. A redirect, even on the same host,
    # would send the request to a path we never checked.
    return httpx2.AsyncClient(headers=headers, timeout=timeout, auth=auth, follow_redirects=False)


async def check_inventory(http: httpx2.AsyncClient, mcp: Client[StreamableHttpTransport], settings: Settings) -> None:
    """Compare stock across both interfaces and exercise both permission checks."""
    planner = settings.profile == "planner"
    expected = {"get_stock", "plan_restock"} if planner else {"get_stock"}
    tools = {tool.name for tool in await mcp.list_tools()}
    if tools != expected:
        raise DemoError("Visible MCP tools differ from the selected profile.")
    report("MCP tools", ", ".join(sorted(tools)))

    item: Mapping[str, object] = (await http.get(f"/api/stock/{SKU}")).raise_for_status().json()
    stock = await mcp.call_tool("get_stock", {"sku": SKU})
    available = item.get("available")
    # JSON booleans compare equal to 0 or 1 in Python. Require an actual count.
    if (
        item != stock.structured_content
        or item.get("sku") != SKU
        or item.get("name") != "Field notebook"
        or type(available) is not int
    ):
        raise DemoError("REST and MCP stock results do not match.")
    report("REST + MCP", f"{SKU}   Field notebook   {available} available")

    resources = await mcp.read_resource("stockroom://catalog")
    prompt = await mcp.get_prompt("stock_check", {"sku": SKU})
    catalog = json.loads(getattr(resources[0], "text", "[]"))
    if item not in catalog or not any(SKU in getattr(message.content, "text", "") for message in prompt.messages):
        raise DemoError("The catalog or prompt is missing the selected SKU.")
    report("MCP", f"stockroom://catalog   {len(catalog)} items   stock_check({SKU})")

    # A client can call a tool by name without listing it first. Try the same
    # direct call for both profiles so hiding a tool alone cannot pass this check.
    response = await http.get(f"/api/plan/{SKU}", params={"target": TARGET})
    plan = await mcp.call_tool("plan_restock", {"sku": SKU, "target": TARGET}, raise_on_error=False)
    if planner:
        preview: Mapping[str, object] = response.raise_for_status().json()
        expected_preview = {"sku": SKU, "target": TARGET, "order": max(0, TARGET - available)}
        if plan.is_error or preview != plan.structured_content or preview != expected_preview:
            raise DemoError("REST and MCP must both return the expected restock preview.")
        report("REST + MCP", f"Target {TARGET}   order {preview['order']}   preview only")
    else:
        # FastMCP reports an unauthorized tool as unknown. Other failures, such
        # as an input error, would tell us nothing about the access policy.
        if (
            response.status_code != 403
            or not plan.is_error
            or not any(getattr(block, "text", "") == "Unknown tool: 'plan_restock'" for block in plan.content)
        ):
            raise DemoError("Expected the Reader profile to be denied both previews.")
        report("Read only", "REST 403   plan_restock hidden and direct MCP call denied")


async def run(settings: Settings, *, check: bool = False) -> None:
    """Verify discovery anonymously and sign in only for a profile run."""
    report("Stockroom", "Anonymous check" if check else f"{settings.profile.title()}   FastAPI + MCP")
    async with httpx2.AsyncClient(base_url=settings.origin, timeout=90, follow_redirects=False) as http:
        health = (await http.get("/health")).raise_for_status()
        if check:
            try:
                healthy = health.status_code == 200 and health.json() == {"status": "ok"}
            except ValueError:
                healthy = False
            if not healthy:
                raise DemoError("Expected HTTP 200 and status ok from /health.")
            report("Health", "200 on /health   status ok")
            if (await http.get(f"/api/stock/{SKU}")).status_code != 401:
                raise DemoError("Expected HTTP 401 for anonymous stock access.")
            report("REST", f"401 on /api/stock/{SKU}")
        await discover(http, settings)
        report("Discovery", "401 on /mcp   resource, tenant and scopes matched")
        if check:
            report("Passed", "Anonymous REST and MCP checks")
            return

        report("Entra ID", "Browser sign-in   authorization code + PKCE")
        # MSAL's loopback listener blocks until the browser returns or times out.
        token = await asyncio.to_thread(sign_in, settings)
        http.headers["Authorization"] = f"Bearer {token}"
        session = (await http.get("/api/session")).raise_for_status().json()
        show_session(session, settings)

        transport = StreamableHttpTransport(f"{settings.origin}/mcp", auth=token, httpx_client_factory=mcp_http)
        async with Client(transport, timeout=30) as mcp:
            await check_inventory(http, mcp, settings)
    report("Passed", "One access token verified across both interfaces")


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m client", description="Check the Stockroom deployment.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check health, anonymous stock access and MCP discovery.")
    mode.add_argument("--profile", choices=["reader", "planner"], default="reader", help="Sign in (default: reader).")
    args = parser.parse_args()
    # SDK errors and browser-launch warnings can contain URLs or personal data.
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(run(load_settings(args.profile), check=args.check))
    except DemoError as error:
        report("Stopped", str(error))
    except httpx2.HTTPStatusError as error:
        report("Stopped", f"HTTP {error.response.status_code}. Check deployment and permissions.")
    except KeyboardInterrupt:
        report("Stopped", "Check cancelled." if args.check else "Sign-in cancelled.")
    except Exception:
        # The CLI is the final privacy boundary for exceptions from third-party SDKs.
        report("Stopped", "Check network access, Entra registration and the deployed API.")
    else:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
