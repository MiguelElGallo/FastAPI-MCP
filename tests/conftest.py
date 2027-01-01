"""Use ephemeral signing keys and the real verification path. No Entra login required."""

import asyncio
import socket
import time
from collections.abc import AsyncIterator
from typing import TypedDict
from uuid import UUID

import jwt
import pytest
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from pydantic import AnyHttpUrl

from api.stockroom import Settings, StockroomVerifier, create_app
from api.stockroom.security import READ

type ClaimValue = str | int | list[str] | None


class PublicKeySet(TypedDict):
    """The subset of Entra's discovery response used by the verifier."""

    keys: list[dict[str, object]]


CONFIG = Settings(
    tenant=UUID(int=1),
    api=UUID(int=2),
    reader=UUID(int=3),
    planner=UUID(int=4),
    origin=AnyHttpUrl("http://127.0.0.1:8000"),
)


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    """Share one ephemeral signing key within each test module."""
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def local_keys(key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace only the network lookup so the real verifier still checks every signature."""

    async def jwks(self: StockroomVerifier) -> PublicKeySet:
        assert self.jwks_uri == f"https://login.microsoftonline.com/{CONFIG.tenant}/discovery/v2.0/keys"
        public = RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
        return {"keys": [{**public, "kid": "fixture"}]}

    monkeypatch.setattr(StockroomVerifier, "_fetch_jwks", jwks)


def issue(key: rsa.RSAPrivateKey, **overrides: ClaimValue) -> str:
    """Sign a fictional Reader token. Pass None to omit a claim entirely."""
    now = int(time.time())
    claims: dict[str, ClaimValue] = {
        "iss": CONFIG.issuer,
        "aud": str(CONFIG.api),
        "tid": str(CONFIG.tenant),
        "sub": "fictional-subject",
        "oid": str(UUID(int=5)),
        "azp": str(CONFIG.reader),
        "ver": "2.0",
        "scp": READ,
        "nbf": now - 60,
        "exp": now + 600,
        **overrides,
    }
    return jwt.encode(
        {k: v for k, v in claims.items() if v is not None},
        key,
        algorithm="RS256",
        headers={"kid": "fixture"},
    )


@pytest.fixture
async def origin() -> AsyncIterator[str]:
    """Run the ASGI lifespan and Streamable HTTP on a random loopback port."""
    with socket.socket() as sock:
        # Hand the bound socket to Uvicorn so another process cannot claim the chosen port.
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        app = create_app(CONFIG.model_copy(update={"origin": AnyHttpUrl(url)}))
        server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if task.done():
                        await task
                        pytest.fail("Uvicorn stopped during startup")
                    await asyncio.sleep(0.01)
            yield url
        finally:
            server.should_exit = True
            await asyncio.wait_for(task, timeout=10)
