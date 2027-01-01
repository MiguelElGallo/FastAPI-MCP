"""Exercise registration, retry and deletion with a temporary ownership record and mocked CLIs."""

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, call
from uuid import uuid4

import pytest

from scripts import identity


@pytest.fixture
def state() -> identity.IdentityState:
    """Keep the directory object IDs distinct from the application IDs."""
    return {
        "subscription": str(uuid4()),
        "tenant": str(uuid4()),
        "marker": "stockroom-" + str(uuid4()),
        "apps": {k: {"id": str(uuid4()), "appId": str(uuid4())} for k in identity.ROLES},
        "scopes": {s: str(uuid4()) for s in identity.PERMISSIONS},
    }


def test_context_requires_explicit_same_subscription_and_directory() -> None:
    sub, tenant = str(uuid4()), str(uuid4())
    account = {"id": sub, "tenantId": tenant, "state": "Enabled"}
    env = {"AZURE_SUBSCRIPTION_ID": sub, "AZURE_ENV_NAME": "test", "ENTRA_TENANT_ID": tenant}
    assert identity.context(sub, env, account) == ("test", tenant)
    for k, v in [
        ("AZURE_SUBSCRIPTION_ID", str(uuid4())),
        ("ENTRA_TENANT_ID", str(uuid4())),
        ("AZURE_ENV_NAME", "../other"),
    ]:
        with pytest.raises(SystemExit):
            identity.context(sub, {**env, k: v}, account)
    with pytest.raises(SystemExit):
        identity.context(sub, env, dict(account, state="Disabled"))


def test_delete_guard(state: identity.IdentityState) -> None:
    record = state["apps"]["api"]
    actual = dict(record, notes="demo", signInAudience="AzureADMyOrg", displayName="demo api")
    identity.check_app(actual, record, "demo api", "demo")
    for field in actual:
        with pytest.raises(SystemExit):
            identity.check_app({**actual, field: "another"}, record, "demo api", "demo")


def test_setup_orders_graph_writes_and_limits_grants(
    monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState
) -> None:
    graph = Mock()
    monkeypatch.setattr(identity, "graph", graph)
    identity.configure(state["subscription"], state)
    assert [op.args[:3] for op in graph.call_args_list] == [
        (state["subscription"], "PATCH", "applications/" + state["apps"][role]["id"])
        for role in ("api", "api", "reader", "planner")
    ]
    scopes, grants, reader, planner = [op.args[3] for op in graph.call_args_list]
    assert scopes["api"]["requestedAccessTokenVersion"] == 2
    read, plan = [s["id"] for s in scopes["api"]["oauth2PermissionScopes"]]
    assert "preAuthorizedApplications" not in scopes["api"]
    preauth = grants["api"]["preAuthorizedApplications"]
    assert [g["appId"] for g in preauth] == [state["apps"][role]["appId"] for role in ("reader", "planner")]
    assert [g["delegatedPermissionIds"] for g in preauth] == [[read], [read, plan]]
    for body, grant in zip([reader, planner], preauth, strict=True):
        assert body["publicClient"] == {"redirectUris": ["http://localhost"]}
        assert body["requiredResourceAccess"] == [
            {
                "resourceAppId": state["apps"]["api"]["appId"],
                "resourceAccess": [{"id": uid, "type": "Scope"} for uid in grant["delegatedPermissionIds"]],
            }
        ]


def test_reject_unexpected_or_conflicting_records(state: identity.IdentityState) -> None:
    record = state["apps"]
    identity.check_records(record, {"ENTRA_READER_ID": record["reader"]["appId"]})
    with pytest.raises(SystemExit):
        identity.check_records({**record, "extra": record["reader"]}, {})
    with pytest.raises(SystemExit):
        identity.check_records(record, {"ENTRA_READER_ID": "different"})
    with pytest.raises(SystemExit):
        identity.check_records({}, {"ENTRA_API_ID": "orphan"})


def test_missing_or_unrelated_record(tmp_path: Path, state: identity.IdentityState) -> None:
    path = tmp_path / "stockroom-identities.json"
    sub, tenant = state["subscription"], state["tenant"]
    with pytest.raises(SystemExit, match="Missing local"):
        identity.load_state(path, sub, tenant, {}, setup=False)
    with pytest.raises(SystemExit, match="Missing local"):
        identity.load_state(path, sub, tenant, {"ENTRA_API_ID": "orphan"}, setup=True)
    assert not path.exists()
    identity.save(path, state)
    for wrong_sub, wrong_tenant in [(str(uuid4()), tenant), (sub, str(uuid4()))]:
        with pytest.raises(SystemExit, match="another subscription or directory"):
            identity.load_state(path, wrong_sub, wrong_tenant, {}, setup=True)
    assert json.loads(path.read_text()) == state


@pytest.mark.parametrize("setup", [True, False])
def test_verify_every_saved_registration_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState, setup: bool
) -> None:
    """A mismatched record must stop both setup and deletion before any mutation."""
    del state["apps"]["api"]
    reader = state["apps"]["reader"]
    wrong = dict(reader, notes="unrelated", signInAudience="AzureADMyOrg", displayName="Stockroom lab reader")
    graph = Mock(return_value=wrong)
    monkeypatch.setattr(identity, "graph", graph)
    with pytest.raises(SystemExit, match="does not match"):
        identity.register_apps("lab", tmp_path / "state.json", state, setup=setup)
    graph.assert_called_once()
    assert graph.call_args.args[1] == "GET"


def test_setup_resumes_without_duplicating_apps_or_permissions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState
) -> None:
    path = tmp_path / "stockroom-identities.json"
    sub, tenant = state["subscription"], state["tenant"]
    new = identity.load_state(path, sub, tenant, {}, setup=True)
    # Simulate losing connectivity after the API was created.
    apps = state["apps"]
    graph = Mock(side_effect=[apps["api"], subprocess.CalledProcessError(1, "az")])
    monkeypatch.setattr(identity, "graph", graph)
    with pytest.raises(subprocess.CalledProcessError):
        identity.register_apps("lab", path, new, setup=True)

    resumed = identity.load_state(path, sub, tenant, {}, setup=True)
    assert resumed["apps"] == {"api": apps["api"]}
    assert resumed["scopes"] == new["scopes"]
    registered = [
        dict(apps[role], notes=new["marker"], signInAudience="AzureADMyOrg", displayName=f"Stockroom lab {role}")
        for role in identity.ROLES
    ]
    graph.reset_mock()
    graph.side_effect = [registered[0], apps["reader"], apps["planner"], *registered]
    identity.register_apps("lab", path, resumed, setup=True)
    identity.register_apps("lab", path, resumed, setup=True)
    assert [op.args[1] for op in graph.call_args_list] == ["GET", "POST", "POST", "GET", "GET", "GET"]
    assert resumed["apps"] == apps
    assert json.loads(path.read_text()) == resumed


def test_enterprise_application_created_once(monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState) -> None:
    sub, app_id = state["subscription"], state["apps"]["api"]["appId"]
    graph = Mock(side_effect=[{"value": []}, {}, {"value": [{"appId": app_id}]}])
    monkeypatch.setattr(identity, "graph", graph)
    identity.ensure_principal(sub, app_id)
    identity.ensure_principal(sub, app_id)
    assert [op.args[1] for op in graph.call_args_list] == ["GET", "POST", "GET"]
    assert graph.call_args_list[1] == call(sub, "POST", "servicePrincipals", {"appId": app_id})


def test_setup_uses_explicit_subscription_and_named_azd_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState
) -> None:
    """Run the CLI entry point with only subprocess output mocked."""
    monkeypatch.chdir(tmp_path)
    directory = tmp_path / ".azure" / "lab"
    directory.mkdir(parents=True)
    sub = state["subscription"]
    monkeypatch.setattr(sys, "argv", ["identity.py", "setup", "--subscription", sub])
    env = {"AZURE_ENV_NAME": "lab", "AZURE_SUBSCRIPTION_ID": sub}
    account = {"id": sub, "state": "Enabled", "tenantId": state["tenant"]}
    replies = iter(state["apps"].values())

    def cli(*args: str) -> str:
        if args[:3] == ("azd", "env", "get-values"):
            return json.dumps(env)
        if args[:3] == ("azd", "env", "set"):
            assert args[-2:] == ("-e", "lab")
            env[args[3]] = args[4]
            return ""
        assert args[args.index("--subscription") + 1] == sub
        if args[:3] == ("az", "account", "show"):
            return json.dumps(account)
        assert args[:2] == ("az", "rest")
        url = args[args.index("--url") + 1]
        assert url.startswith(identity.GRAPH)
        if url == identity.GRAPH + "applications":
            return json.dumps(next(replies))
        if url.startswith(identity.GRAPH + "servicePrincipals?"):
            return '{"value":[]}'
        return ""

    monkeypatch.setattr(identity, "run", cli)
    identity.main()
    assert env["ENTRA_TENANT_ID"] == state["tenant"]
    for role, app in state["apps"].items():
        assert env[f"ENTRA_{role.upper()}_ID"] == app["appId"]
    record = json.loads((directory / "stockroom-identities.json").read_text())
    assert record["apps"] == state["apps"]


def test_cleanup_resumes_in_reverse_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: identity.IdentityState
) -> None:
    path = tmp_path / "stockroom-identities.json"
    sub, tenant = state["subscription"], state["tenant"]
    apps = state["apps"].copy()
    env = {f"ENTRA_{role.upper()}_ID": app["appId"] for role, app in apps.items()}
    env["ENTRA_TENANT_ID"] = tenant
    graph = Mock(side_effect=[{}, subprocess.CalledProcessError(1, "az"), {}, {}])
    azd = Mock()
    monkeypatch.setattr(identity, "graph", graph)
    monkeypatch.setattr(identity, "run", azd)
    with pytest.raises(subprocess.CalledProcessError):
        identity.delete_apps("lab", path, state, env)

    # Both local client references were cleared, but only Planner was actually deleted.
    del env["ENTRA_PLANNER_ID"], env["ENTRA_READER_ID"]
    resumed = identity.load_state(path, sub, tenant, env, setup=False)
    assert set(resumed["apps"]) == {"api", "reader"}
    identity.delete_apps("lab", path, resumed, env)
    assert graph.call_args_list == [
        call(sub, "DELETE", "applications/" + apps[role]["id"]) for role in ("planner", "reader", "reader", "api")
    ]
    assert azd.call_args_list == [
        call("azd", "env", "unset", f"ENTRA_{key}_ID", "--force", "-e", "lab")
        for key in ("PLANNER", "READER", "API", "TENANT")
    ]
    assert json.loads(path.read_text())["apps"] == {}
