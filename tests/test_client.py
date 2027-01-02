"""Use the real CLI workflow against a live loopback FastAPI app, without Azure."""

import json
from functools import partial
from unittest.mock import Mock

import httpx2
import pytest
from conftest import CONFIG, issue
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from api.stockroom import Settings as AppSettings
from api.stockroom import create_app
from client import identity
from client.__main__ import main, mcp_http, run, show_session
from client.identity import PLAN, READ, DemoError, Profile, Settings, discover, load_settings, sign_in

ENV = {
    "ENTRA_TENANT_ID": str(CONFIG.tenant),
    "ENTRA_API_ID": str(CONFIG.api),
    "ENTRA_READER_ID": str(CONFIG.reader),
    "ENTRA_PLANNER_ID": str(CONFIG.planner),
    "FASTAPI_PUBLIC_URL": "https://stock.example.org",
}


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> Settings:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    return load_settings("reader")


def test_anonymous_mode_excludes_sign_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["client", "--check", "--profile", "reader"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2


@pytest.mark.usefixtures("configured")
@pytest.mark.parametrize(
    ("path", "response", "expected"),
    [
        (None, None, "Passed"),
        ("/health", httpx2.Response(202, json={"status": "ok"}), "Expected HTTP 200"),
        ("/health", httpx2.Response(200, json={"status": "private"}), "Expected HTTP 200"),
        ("/health", httpx2.Response(200, html="<html>private</html>"), "Expected HTTP 200 and status ok from /health."),
        ("/health", httpx2.Response(200, content=b"\xffprivate"), "Expected HTTP 200 and status ok from /health."),
        ("/api/stock/NB-01", httpx2.Response(200, text="private"), "Expected HTTP 401"),
        ("/mcp", httpx2.Response(401), "Unexpected MCP challenge"),
        ("/.well-known/oauth-protected-resource/mcp", httpx2.Response(200, json={}), "MCP metadata does not match"),
    ],
)
def test_anonymous_check(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    path: str | None,
    response: httpx2.Response | None,
    expected: str,
) -> None:
    """Run the CLI against the ASGI app, optionally changing one response."""
    app = httpx2.ASGITransport(app=create_app(AppSettings.from_env()))
    msal_app = Mock()

    async def handle(request: httpx2.Request) -> httpx2.Response:
        assert "Authorization" not in request.headers
        if request.url.path == path and response is not None:
            return response
        return await app.handle_async_request(request)

    monkeypatch.setattr("sys.argv", ["client", "--check"])
    monkeypatch.setattr("logging.disable", Mock())
    monkeypatch.setattr(identity.msal, "PublicClientApplication", msal_app)
    monkeypatch.setattr(httpx2, "AsyncClient", partial(httpx2.AsyncClient, transport=httpx2.MockTransport(handle)))
    assert main() == (0 if path is None else 1)
    msal_app.assert_not_called()
    output = capsys.readouterr().out
    assert expected in output
    if path is None:
        assert all(text in output for text in ("200 on /health", "401 on /api/stock/NB-01", "401 on /mcp"))
    assert all(value not in output for value in ("private", *ENV.values()))


@pytest.mark.usefixtures("configured")
@pytest.mark.parametrize(
    ("profile", "client_id", "scopes", "result"),
    [
        ("reader", str(CONFIG.reader), [READ], "REST 403"),
        ("planner", str(CONFIG.planner), [READ, PLAN], "order 6"),
    ],
)
async def test_live_profile(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    origin: str,
    key: RSAPrivateKey,
    profile: Profile,
    client_id: str,
    scopes: list[str],
    result: str,
) -> None:
    """Replace browser sign-in with a signed fixture, keeping both HTTP transports real."""
    monkeypatch.setenv("FASTAPI_PUBLIC_URL", origin)
    token = issue(key, azp=client_id, scp=" ".join(scopes), name="Example Person")
    msal_app = Mock()
    msal_app.return_value.acquire_token_interactive.return_value = {"access_token": token}
    monkeypatch.setattr(identity.msal, "PublicClientApplication", msal_app)

    await run(load_settings(profile))

    msal_app.assert_called_once_with(
        client_id, authority=CONFIG.issuer.removesuffix("/v2.0"), exclude_scopes=["offline_access"]
    )
    msal_app.return_value.acquire_token_interactive.assert_called_once_with(
        scopes=[f"api://{CONFIG.api}/{scope}" for scope in scopes], timeout=300
    )
    output = capsys.readouterr().out
    for expected in ("401", "14 available", result, " ".join(scopes), "stock_check", "Passed"):
        assert expected in output
    for private in (token, "Example Person", origin, *ENV.values()):
        assert private not in output


def test_azd_fallback_and_mixed_environments(configured: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    azd = Mock(return_value=Mock(stdout=json.dumps(ENV)))
    monkeypatch.setattr(identity.subprocess, "run", azd)
    assert load_settings("reader") == configured
    azd.assert_not_called()
    monkeypatch.delenv("ENTRA_API_ID")
    assert load_settings("reader") == configured
    assert azd.call_args.args[0] == ["azd", "env", "get-values", "--output", "json"]
    monkeypatch.setenv("FASTAPI_PUBLIC_URL", "https://elsewhere.example.org")
    with pytest.raises(DemoError, match="conflict"):
        load_settings("reader")
    # A missing deployment output must never be filled with a stale shell URL.
    azd.return_value.stdout = json.dumps({k: v for k, v in ENV.items() if k != "FASTAPI_PUBLIC_URL"})
    with pytest.raises(DemoError, match="Incomplete"):
        load_settings("reader")


@pytest.mark.usefixtures("configured")
@pytest.mark.parametrize(
    "origin",
    [
        "http://remote.example.org",
        "https://x@m.example.org",
        "https://example.org/mcp",
        "http://localhost.example.org",
        "https://x?redirect=1",
        "https://x#fragment",
    ],
)
def test_reject_unsafe_origin(monkeypatch: pytest.MonkeyPatch, origin: str) -> None:
    monkeypatch.setenv("FASTAPI_PUBLIC_URL", origin)
    with pytest.raises(DemoError, match="origin"):
        load_settings("reader")


@pytest.mark.usefixtures("configured")
def test_reject_shared_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENTRA_PLANNER_ID", ENV["ENTRA_READER_ID"])
    with pytest.raises(DemoError, match="distinct"):
        load_settings("planner")


@pytest.mark.parametrize(
    "change",
    [
        "resource_metadata",
        "authorization_servers",
        "resource",
        "scopes_supported",
        "bearer_methods_supported",
    ],
)
async def test_untrusted_discovery(configured: Settings, change: str) -> None:
    """Change one discovery field at a time and fail before sending credentials."""

    def handle(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url).startswith(f"{configured.origin}/")
        assert "Authorization" not in request.headers
        if request.method == "POST":
            host = "https://elsewhere.example.org" if change == "resource_metadata" else configured.origin
            challenge = (
                f'Bearer scope="{configured.scope_uri(READ)}", '
                f'resource_metadata="{host}/.well-known/oauth-protected-resource/mcp"'
            )
            return httpx2.Response(401, headers={"WWW-Authenticate": challenge})
        assert change != "resource_metadata"
        document = {
            "resource": f"{configured.origin}/mcp",
            "authorization_servers": [f"{configured.authority}/v2.0"],
            "scopes_supported": [configured.scope_uri(s) for s in (READ, PLAN)],
            "bearer_methods_supported": ["header"],
        }
        document[change] = "https://elsewhere.example.org"
        return httpx2.Response(200, json=document)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        with pytest.raises(DemoError):
            await discover(http, configured)


async def test_mcp_does_not_follow_redirects() -> None:
    async with mcp_http(follow_redirects=True) as http:
        assert not http.follow_redirects


def test_never_echo_identity_error_or_untrusted_claims(
    configured: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    msal_app = Mock()
    msal_app.return_value.acquire_token_interactive.return_value = {
        "id_token": "private",
        "error_description": "private",
    }
    monkeypatch.setattr(identity.msal, "PublicClientApplication", msal_app)
    with pytest.raises(DemoError, match="Sign-in failed") as exc:
        sign_in(configured)
    assert "private" not in str(exc.value)
    with pytest.raises(DemoError):
        show_session({"aud": "private", "scp": "private"}, configured)
    assert "private" not in capsys.readouterr().out
