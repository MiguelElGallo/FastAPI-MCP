"""Verify an Entra access token once per request, then apply the same policy."""

import os
import time
from typing import Self
from uuid import UUID

from fastmcp.server.auth import AccessToken, RemoteAuthProvider
from fastmcp.server.auth.providers.azure import AzureJWTVerifier
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, model_validator

READ = "Inventory.Read"
PLAN = "Inventory.Plan"


class Settings(BaseModel):
    """Public application IDs and the origin advertised to MCP clients."""

    model_config = ConfigDict(frozen=True)
    tenant: UUID
    api: UUID
    reader: UUID
    planner: UUID
    origin: AnyHttpUrl

    @classmethod
    def from_env(cls) -> Self:
        """Read the deployment values supplied by the Bicep template."""
        return cls.model_validate(
            {
                "tenant": os.environ["ENTRA_TENANT_ID"],
                "api": os.environ["ENTRA_API_ID"],
                "reader": os.environ["ENTRA_READER_ID"],
                "planner": os.environ["ENTRA_PLANNER_ID"],
                "origin": os.environ["FASTAPI_PUBLIC_URL"],
            }
        )

    @model_validator(mode="after")
    def check_configuration(self) -> Self:
        """Reject ambiguous client IDs and origins that would break protected resource discovery."""
        if len({self.api, self.reader, self.planner}) != 3:
            raise ValueError("Use separate registrations for the API, Reader and Planner")
        url = self.origin
        # FastMCP appends the /mcp path to the configured origin when it builds metadata.
        if url.path != "/" or url.username or url.password or url.query or url.fragment:
            raise ValueError("FASTAPI_PUBLIC_URL must contain only an origin")
        if url.scheme != "https" and url.host not in ("localhost", "127.0.0.1", "[::1]"):
            raise ValueError("Only loopback development servers may use plain HTTP")
        return self

    @property
    def issuer(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant}/v2.0"


class StockroomVerifier(AzureJWTVerifier):
    """Accept delegated Entra access tokens from the two registered Stockroom clients."""

    def __init__(self, settings: Settings) -> None:
        # The verifier's client_id identifies the API audience. The caller appears in azp.
        super().__init__(client_id=str(settings.api), tenant_id=str(settings.tenant), required_scopes=[READ])
        self.settings = settings

    def provider(self) -> RemoteAuthProvider:
        """Tell MCP clients where to request the scopes Entra issues for this API."""
        # Discovery uses full scope URIs. The verified token's scp claim uses short names.
        return RemoteAuthProvider(
            token_verifier=self,
            authorization_servers=[AnyHttpUrl(self.settings.issuer)],
            base_url=self.settings.origin,
            scopes_supported=[f"api://{self.settings.api}/{scope}" for scope in (READ, PLAN)],
        )

    async def verify_token(self, token: str) -> AccessToken | None:
        """Require a signed-in user and Inventory.Read on every protected request."""
        # Verify the signature with Entra's public keys before trusting any claims.
        access = await super().verify_token(token)
        if access is None:
            return None

        # Entra v2 uses the API's GUID as audience. Requiring scp prevents an app-only
        # token with a similarly named role from standing in for a delegated user.
        claims = access.claims
        scp = claims.get("scp")
        if not (
            claims.get("ver") == "2.0"
            and claims.get("tid") == str(self.settings.tenant)
            and claims.get("aud") == str(self.settings.api)
            and claims.get("azp") in (str(self.settings.reader), str(self.settings.planner))
            and claims.get("sub")
            and claims.get("oid")
            and claims.get("idtyp") != "app"
            and access.expires_at is not None
            and isinstance(scp, str)
            and scp.split() == access.scopes
        ):
            return None
        return access

    def may_plan(self, access: AccessToken | None) -> bool:
        """Require the Planner registration and the planning scope, even on direct tool calls."""
        return access is not None and access.claims["azp"] == str(self.settings.planner) and PLAN in access.scopes


class Session(BaseModel):
    """Only these fields may leave the server during the token walkthrough."""

    ver: str
    scp: str
    tid: str
    aud: str
    azp: str
    expires_in: int

    @classmethod
    def summarize(cls, access: AccessToken) -> Self:
        """Return a fixed set of fields so new claims cannot leak into the walkthrough."""
        claims = access.claims

        def masked(key: str) -> str:
            return f"{claims[key][:4]}…{claims[key][-4:]}"

        return cls(
            ver=claims["ver"],
            scp=" ".join(scope for scope in (READ, PLAN) if scope in access.scopes),
            tid=masked("tid"),
            aud=masked("aud"),
            azp=masked("azp"),
            expires_in=max(0, claims["exp"] - int(time.time())),
        )
