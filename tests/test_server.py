"""Exercise Stockroom's access policy through REST and MCP with locally signed tokens."""

import json
from collections.abc import Iterator
from uuid import UUID

import httpx
import pytest
from conftest import CONFIG, ClaimValue, issue
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from fastmcp import Client
from fastmcp.exceptions import ToolError
from pydantic import ValidationError

from api.stockroom import Settings, create_app
from api.stockroom.security import PLAN, READ

STOCK = {"sku": "NB-01", "name": "Field notebook", "available": 14}
PREVIEW = {"sku": "NB-01", "target": 20, "order": 6}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api() -> Iterator[TestClient]:
    with TestClient(create_app(CONFIG), base_url=str(CONFIG.origin)) as session:
        yield session


def test_discovery(api: TestClient) -> None:
    """An anonymous client can find the tenant and scopes without reading the catalog."""
    assert api.get("/health").json() == {"status": "ok"}
    for path in ("/api/session", "/api/stock/NB-01", "/api/plan/NB-01"):
        assert api.get(path).status_code == 401
    response = api.post("/mcp")
    assert response.status_code == 401
    metadata = f"{CONFIG.origin}.well-known/oauth-protected-resource/mcp"
    challenge = response.headers["WWW-Authenticate"]
    assert f'resource_metadata="{metadata}"' in challenge
    assert f'scope="api://{CONFIG.api}/{READ}"' in challenge
    document = api.get(metadata).json()
    assert document["resource"] == f"{CONFIG.origin}mcp"
    assert document["authorization_servers"] == [CONFIG.issuer]
    assert document["scopes_supported"] == [f"api://{CONFIG.api}/{s}" for s in (READ, PLAN)]
    assert document["bearer_methods_supported"] == ["header"]


def test_public_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the configured public host should appear in discovery."""
    public = "https://stock.example.org"
    monkeypatch.setenv("FASTAPI_PUBLIC_URL", public)
    for role in ("tenant", "api", "reader", "planner"):
        monkeypatch.setenv(f"ENTRA_{role.upper()}_ID", str(getattr(CONFIG, role)))
    with TestClient(create_app(Settings.from_env()), base_url=public) as session:
        response = session.post("/mcp")
        assert response.status_code == 401
        assert f'{public}/.well-known/oauth-protected-resource/mcp"' in response.headers["WWW-Authenticate"]
        assert session.post("/mcp", headers={"Host": "other.example.org"}).status_code == 421
        foreign = {"Origin": "https://other.example.org"}
        assert session.post("/mcp", headers=foreign).status_code == 403


@pytest.mark.parametrize(
    "change",
    [
        {"iss": "https://example.net/v2.0"},
        {"tid": str(UUID(int=6))},
        {"aud": str(CONFIG.reader)},
        {"aud": f"api://{CONFIG.api}"},
        {"azp": str(UUID(int=7))},
        {"ver": "1.0"},
        {"exp": 1},
        {"exp": None},
        {"nbf": 4102444800},
        {"oid": None},
        {"sub": None},
        {"scp": None, "roles": [READ]},
        {"scp": None, "scope": READ},
        {"scp": PLAN},
        {"idtyp": "app"},
    ],
)
def test_both_transports_reject_invalid_claims(
    api: TestClient, key: rsa.RSAPrivateKey, change: dict[str, ClaimValue]
) -> None:
    """A trusted signature alone must never authorize a token with unrelated claims."""
    headers = bearer(issue(key, **change))
    assert api.get("/api/session", headers=headers).status_code == 401
    assert api.post("/mcp", headers=headers).status_code == 401


def test_invalid_signature(api: TestClient) -> None:
    """Keep the claims valid and change only the signing key."""
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    headers = bearer(issue(other))
    assert api.get("/api/stock/NB-01", headers=headers).status_code == 401
    assert api.post("/mcp", headers=headers).status_code == 401


def test_session_discloses_only_redacted_fields(api: TestClient, key: rsa.RSAPrivateKey) -> None:
    token = issue(key, name="Someone", email="test@example.net")
    response = api.get("/api/session", headers=bearer(token))
    assert response.headers["Cache-Control"] == "no-store"
    data = response.json()
    assert set(data) == {"ver", "scp", "azp", "aud", "tid", "expires_in"}
    assert data["ver"] == "2.0" and data["scp"] == READ
    assert 0 < data["expires_in"] <= 600
    for value in (token, "Someone", "test@example.net", CONFIG.reader, CONFIG.api, CONFIG.tenant):
        assert str(value) not in response.text


def test_catalog_boundaries(api: TestClient, key: rsa.RSAPrivateKey) -> None:
    """Distinguish malformed codes from missing products and cover zero and surplus stock."""
    headers = bearer(issue(key, azp=str(CONFIG.planner), scp=f"{READ} {PLAN}"))
    assert api.get("/api/stock/MISSING", headers=headers).status_code == 422
    assert api.get("/api/stock/XX-99", headers=headers).status_code == 404
    assert api.get("/api/plan/NB-01?target=-1", headers=headers).status_code == 422
    assert api.get("/api/plan/PN-02", headers=headers).json()["order"] == 0
    assert api.get("/api/plan/CL-03", headers=headers).json()["order"] == 20


def test_invalid_configuration() -> None:
    for origin in ("http://example.org", "https://example.org/mcp", "https://a:b@example.org"):
        with pytest.raises(ValidationError):
            Settings.model_validate({**CONFIG.model_dump(), "origin": origin})
    with pytest.raises(ValidationError):
        Settings.model_validate({**CONFIG.model_dump(), "planner": CONFIG.reader})


@pytest.mark.parametrize(
    ("client_id", "scopes", "can_plan"),
    [
        (CONFIG.reader, READ, False),
        (CONFIG.reader, f"{READ} {PLAN}", False),
        (CONFIG.planner, READ, False),
        (CONFIG.planner, f"{PLAN} {READ}", True),
    ],
)
async def test_live_http_permissions(
    origin: str, key: rsa.RSAPrivateKey, client_id: UUID, scopes: str, can_plan: bool
) -> None:
    """Use one token over real loopback HTTP and compare both permission decisions."""
    token = issue(key, azp=str(client_id), scp=scopes)
    async with (
        httpx.AsyncClient(base_url=origin, headers=bearer(token)) as rest,
        Client(f"{origin}/mcp", auth=token) as mcp,
    ):
        tools = {tool.name for tool in await mcp.list_tools()}
        assert ("plan_restock" in tools) == can_plan
        assert "get_stock" in tools
        stock = await mcp.call_tool("get_stock", {"sku": "NB-01"})
        assert stock.structured_content == (await rest.get("/api/stock/NB-01")).json() == STOCK
        resource = await mcp.read_resource("stockroom://catalog")
        assert STOCK in json.loads(resource[0].text)
        prompt = await mcp.get_prompt("stock_check", {"sku": "NB-01"})
        assert "NB-01" in prompt.messages[0].content.text
        response = await rest.get("/api/plan/NB-01?target=20")
        arguments = {"sku": "NB-01", "target": 20}
        if can_plan:
            reply = await mcp.call_tool("plan_restock", arguments)
            assert reply.structured_content == response.json() == PREVIEW
        else:
            assert response.status_code == 403
            # A caller who already knows the hidden tool's name can still try to invoke it.
            with pytest.raises(ToolError, match="Unknown tool: 'plan_restock'"):
                await mcp.call_tool("plan_restock", arguments)
