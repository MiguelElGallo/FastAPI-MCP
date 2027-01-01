"""Pin the resource and authorization server before the browser opens."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

import httpx2
import msal

type Profile = Literal["reader", "planner"]

READ = "Inventory.Read"
PLAN = "Inventory.Plan"
VARIABLES = (
    "ENTRA_TENANT_ID",
    "ENTRA_API_ID",
    "ENTRA_READER_ID",
    "ENTRA_PLANNER_ID",
    "FASTAPI_PUBLIC_URL",
)


class DemoError(Exception):
    """A fixed message safe to display in a public recording."""


@dataclass(frozen=True)
class Settings:
    """Keep one client registration, its API and its tenant together for the entire run."""

    tenant: str
    api: str
    client: str
    origin: str
    profile: Profile

    @property
    def authority(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant}"

    @property
    def scopes(self) -> tuple[str, ...]:
        return (READ, PLAN) if self.profile == "planner" else (READ,)

    def scope_uri(self, scope: str) -> str:
        """MSAL needs the API-qualified scope. The token's scp claim uses the short name."""
        return f"api://{self.api}/{scope}"


def load_settings(profile: Profile) -> Settings:
    """Use a complete shell configuration or a matching, complete azd environment."""
    values = {key: os.environ[key] for key in VARIABLES if key in os.environ}
    if len(values) < len(VARIABLES):
        try:
            result = subprocess.run(
                ["azd", "env", "get-values", "--output", "json"],
                check=True,
                capture_output=True,
                timeout=30,
            )
            azd = json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            raise DemoError("Set the five client variables or select a deployed azd environment.") from None
        # A stale shell URL could otherwise receive a token for the new environment
        # before azd has finished provisioning that environment's own endpoint.
        if not isinstance(azd, dict) or any(key not in azd for key in VARIABLES):
            raise DemoError("Incomplete azd environment. Finish deployment before signing in.")
        if any(azd[key] != value for key, value in values.items()):
            raise DemoError("Shell and azd settings conflict. Select one environment.")
        values = {key: azd[key] for key in VARIABLES}

    try:
        tenant, api, reader, planner = (str(UUID(values[key])) for key in VARIABLES[:4])
        origin = values["FASTAPI_PUBLIC_URL"].removesuffix("/")
    except (KeyError, ValueError, TypeError, AttributeError):
        raise DemoError("Check the four Entra IDs and FASTAPI_PUBLIC_URL.") from None

    # Entra can include previously granted scopes for a client. Separate registrations
    # let the same user test Reader after Planner without inheriting the planning grant.
    if len({api, reader, planner}) != 3:
        raise DemoError("Use distinct Entra registrations for the API, Reader and Planner.")
    if not re.fullmatch(
        r"(?:https://[a-zA-Z0-9.-]+|http://(?:localhost|127\.0\.0\.1|\[::1\]))(?::[0-9]+)?",
        origin,
    ):
        raise DemoError("FASTAPI_PUBLIC_URL must be an HTTPS origin or a loopback HTTP origin.")
    return Settings(tenant, api, planner if profile == "planner" else reader, origin, profile)


async def discover(http: httpx2.AsyncClient, settings: Settings) -> None:
    """Check the MCP challenge and resource metadata before requesting a token.

    Stockroom knows its API and tenant in advance. Construct the discovery URL
    locally so a response cannot direct even the metadata request to another host.
    """
    expected = f"{settings.origin}/.well-known/oauth-protected-resource/mcp"
    response = await http.post(
        f"{settings.origin}/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        headers={"Accept": "application/json, text/event-stream"},
    )
    scheme, _, parameters = response.headers.get("WWW-Authenticate", "").partition(" ")
    # This demo expects exactly two comma-free parameters in either order. The
    # challenge names the minimum permission, even when Planner will request more.
    if (
        response.status_code != 401
        or scheme.lower() != "bearer"
        or sorted(part.strip() for part in parameters.split(","))
        != [
            f'resource_metadata="{expected}"',
            f'scope="{settings.scope_uri(READ)}"',
        ]
    ):
        raise DemoError("Unexpected MCP challenge. Check the deployment and public URL.")

    metadata = (await http.get(expected)).raise_for_status().json()
    if (
        metadata.get("resource") != f"{settings.origin}/mcp"
        or metadata.get("authorization_servers") != [f"{settings.authority}/v2.0"]
        or set(metadata.get("scopes_supported", [])) != {settings.scope_uri(s) for s in (READ, PLAN)}
        or metadata.get("bearer_methods_supported") != ["header"]
    ):
        raise DemoError("MCP metadata does not match the configured API, scopes or tenant.")


def sign_in(settings: Settings) -> str:
    """Ask MSAL to sign in through the browser and redeem the code with PKCE.

    A desktop application cannot keep a client secret. MSAL listens on loopback,
    checks the response and keeps its token cache in this process. A single demo
    run needs no refresh token, so exclude offline_access from the request.
    """
    app = msal.PublicClientApplication(settings.client, authority=settings.authority, exclude_scopes=["offline_access"])
    result = app.acquire_token_interactive(scopes=[settings.scope_uri(scope) for scope in settings.scopes], timeout=300)
    # Only the access token authorizes API calls. An ID token is for the desktop client.
    token = result.get("access_token")
    if not isinstance(token, str) or not token:
        raise DemoError("Sign-in failed. Check the account, delegated scopes and localhost redirect.")
    return token
