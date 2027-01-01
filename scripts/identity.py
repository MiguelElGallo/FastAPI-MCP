"""Manage Stockroom's single-tenant registrations using the operator's Azure CLI.

The local azd environment records which directory objects belong to this lab.
Keep that record through setup retries and teardown, even after deleting the resource group.
"""

import argparse
import json
import re
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict
from uuid import UUID, uuid4

GRAPH = "https://graph.microsoft.com/v1.0/"
ROLES = ("api", "reader", "planner")
PERMISSIONS = ("Inventory.Read", "Inventory.Plan")


class Registration(TypedDict):
    """Graph addresses the object by id. OAuth clients and token claims use appId."""

    id: str
    appId: str


class IdentityState(TypedDict):
    """A stable ownership marker and scope IDs survive a partially completed setup."""

    subscription: str
    tenant: str
    marker: str
    apps: dict[str, Registration]
    scopes: dict[str, str]


class AuthorizedClient(TypedDict):
    """One entry in the API registration's preAuthorizedApplications collection."""

    appId: str
    delegatedPermissionIds: list[str]


def run(*args: str) -> str:
    """Capture CLI output for parsing and leave diagnostics on stderr."""
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE).stdout.strip()


def graph(sub: str, method: str, path: str, data: Mapping[str, object] | None = None) -> dict[str, object]:
    """Use the operator's session for the selected subscription's directory."""
    args = [
        "az",
        "rest",
        "--subscription",
        sub,
        "--method",
        method,
        "--url",
        GRAPH + path,
        "--output",
        "json",
        "--only-show-errors",
    ]
    if data is not None:
        args += ["--headers", "Content-Type=application/json", "--body", json.dumps(data)]
    return json.loads(run(*args) or "{}")


def context(sub: str, env: Mapping[str, str], account: Mapping[str, str]) -> tuple[str, str]:
    """Check that the requested subscription and azd environment agree before any write."""
    sub = str(UUID(sub))
    if sub != env.get("AZURE_SUBSCRIPTION_ID") or account["id"] != sub or account["state"] != "Enabled":
        raise SystemExit("Subscription mismatch or disabled subscription. Check azd env get-values.")
    name = env["AZURE_ENV_NAME"]
    tenant = str(UUID(account["tenantId"]))
    if env.get("ENTRA_TENANT_ID", tenant) != tenant or not re.fullmatch("[a-zA-Z0-9-]{3,32}", name):
        raise SystemExit("Unexpected tenant or environment name.")
    return name, tenant


def save(path: Path, state: IdentityState) -> None:
    """Replace the local record atomically after each registration change."""
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2) + "\n")
    temp.replace(path)


def permission(scope: str, identifier: str) -> dict[str, str | bool]:
    """Describe a delegated scope on the inventory API consent screen."""
    action = "Read the sample inventory" if scope == PERMISSIONS[0] else "Preview restock quantities"
    return {
        "id": identifier,
        "type": "User",
        "isEnabled": True,
        "value": scope,
        "adminConsentDisplayName": action,
        "userConsentDisplayName": action,
        "adminConsentDescription": action + " on behalf of signed-in users.",
        "userConsentDescription": action + " on your behalf.",
    }


def clients(apps: Mapping[str, Registration], scopes: Mapping[str, str]) -> list[AuthorizedClient]:
    """Preauthorize Reader for stock checks and Planner for both inventory operations."""
    return [
        {
            "appId": apps[role]["appId"],
            "delegatedPermissionIds": [scopes[s] for s in PERMISSIONS[:count]],
        }
        for role, count in (("reader", 1), ("planner", 2))
    ]


def check_app(app: Mapping[str, object], record: Registration, expected_name: str, marker: str) -> None:
    """Require the saved identifiers and ownership marker even if the display name matches."""
    if (
        app["id"] != record["id"]
        or app["appId"] != record["appId"]
        or app.get("notes") != marker
        or app["displayName"] != expected_name
        or app["signInAudience"] != "AzureADMyOrg"
    ):
        raise SystemExit("Registration does not match the saved Stockroom identity. Stopping.")


def configure(sub: str, state: IdentityState) -> None:
    """Expose the API scopes, preauthorize clients and register their loopback redirects."""
    apps, scopes = state["apps"], state["scopes"]
    api = apps["api"]
    bindings = clients(apps, scopes)
    policy = {
        "identifierUris": ["api://" + api["appId"]],
        "api": {
            "requestedAccessTokenVersion": 2,
            "oauth2PermissionScopes": [permission(s, scopes[s]) for s in PERMISSIONS],
        },
    }
    graph(sub, "PATCH", "applications/" + api["id"], policy)
    # Graph checks the permission IDs against the previously saved scope set.
    graph(sub, "PATCH", "applications/" + api["id"], {"api": {"preAuthorizedApplications": bindings}})
    # Each public client requests only the delegated scopes already approved on our API.
    for role, grant in zip(ROLES[1:], bindings, strict=True):
        graph(
            sub,
            "PATCH",
            "applications/" + apps[role]["id"],
            {
                "publicClient": {"redirectUris": ["http://localhost"]},
                "requiredResourceAccess": [
                    {
                        "resourceAppId": api["appId"],
                        "resourceAccess": [{"id": uid, "type": "Scope"} for uid in grant["delegatedPermissionIds"]],
                    }
                ],
            },
        )


def ensure_principal(sub: str, app_id: str) -> None:
    """Graph registration does not automatically create the tenant's enterprise application."""
    path = f"servicePrincipals?$filter=appId eq '{app_id}'&$select=id,appId"
    if not graph(sub, "GET", path.replace(" ", "%20"))["value"]:
        graph(sub, "POST", "servicePrincipals", {"appId": app_id})


def check_records(apps: Mapping[str, Registration], env: Mapping[str, str]) -> None:
    """Accept an incomplete setup but stop if an existing environment ID points elsewhere."""
    if not apps.keys() <= set(ROLES):
        raise SystemExit("Unexpected registration in the local record.")
    for role in ROLES:
        saved = env.get(f"ENTRA_{role.upper()}_ID")
        if saved and (role not in apps or saved != apps[role]["appId"]):
            raise SystemExit("The selected environment and local registration record differ.")


def load_state(path: Path, sub: str, tenant: str, env: Mapping[str, str], *, setup: bool) -> IdentityState:
    """Create an ownership record only for a new deployment with no existing app IDs."""
    if not path.exists():
        if not setup or any(env.get(f"ENTRA_{r.upper()}_ID") for r in ROLES):
            raise SystemExit("Missing local registration record. Refusing to guess by name.")
        save(
            path,
            {
                "subscription": sub,
                "tenant": tenant,
                "marker": "stockroom-" + str(uuid4()),
                "apps": {},
                "scopes": {s: str(uuid4()) for s in PERMISSIONS},
            },
        )
    state: IdentityState = json.loads(path.read_text())
    if (state["subscription"], state["tenant"]) != (sub, tenant):
        raise SystemExit("Saved registration record belongs to another subscription or directory.")

    check_records(state["apps"], env)
    return state


def register_apps(name: str, path: Path, state: IdentityState, *, setup: bool) -> None:
    """Verify all saved registrations, then create any missing ones during setup."""
    apps = state["apps"]
    sub = state["subscription"]
    for role in ROLES:
        if role in apps:
            uid = str(UUID(apps[role]["id"]))
            app = graph(sub, "GET", f"applications/{uid}?$select=id,appId,displayName,notes,signInAudience")
            check_app(app, apps[role], f"Stockroom {name} {role}", state["marker"])
    if not setup:
        return
    for role in ROLES:
        if role in apps:
            continue
        app = graph(
            sub,
            "POST",
            "applications",
            {
                "displayName": f"Stockroom {name} {role}",
                "signInAudience": "AzureADMyOrg",
                "notes": state["marker"],
            },
        )
        apps[role] = {"id": str(UUID(str(app["id"]))), "appId": str(UUID(str(app["appId"])))}
        save(path, state)
        print(f"Registered {role} without a client secret.", flush=True)


def delete_apps(name: str, path: Path, state: IdentityState, env: Mapping[str, str]) -> None:
    """Remove verified clients before the API, saving progress after each Graph deletion."""
    apps = state["apps"]
    for role in reversed(ROLES):
        if role not in apps:
            continue
        # If Graph fails, the record still has the object ID needed for a retry.
        if env.get(f"ENTRA_{role.upper()}_ID"):
            run("azd", "env", "unset", f"ENTRA_{role.upper()}_ID", "--force", "-e", name)
        graph(state["subscription"], "DELETE", "applications/" + apps[role]["id"])
        del apps[role]
        save(path, state)
        print(f"Deleted {role}.")
    if env.get("ENTRA_TENANT_ID"):
        run("azd", "env", "unset", "ENTRA_TENANT_ID", "--force", "-e", name)


def configure_directory(name: str, state: IdentityState) -> None:
    """Configure permissions and enterprise applications before publishing IDs to azd."""
    sub = state["subscription"]
    apps = state["apps"]
    # A new application can take a few seconds to replicate across Graph endpoints.
    for attempt in range(4):
        try:
            configure(sub, state)
            for record in apps.values():
                ensure_principal(sub, record["appId"])
            break
        except subprocess.CalledProcessError:
            if attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))

    for role, record in apps.items():
        run("azd", "env", "set", f"ENTRA_{role.upper()}_ID", record["appId"], "-e", name)
    run("azd", "env", "set", "ENTRA_TENANT_ID", state["tenant"], "-e", name)
    print("Stockroom ready. Reader can read. Planner can read and preview an order.")


def main() -> None:
    """Check the selected environment before changing any registration."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "delete"))
    parser.add_argument("--subscription", required=True, type=UUID)
    args = parser.parse_args()
    sub = str(args.subscription)
    env: dict[str, str] = json.loads(run("azd", "env", "get-values", "--output", "json"))
    account = json.loads(run("az", "account", "show", "--subscription", sub, "-o", "json"))
    name, tenant = context(sub, env, account)
    path = Path(".azure") / name / "stockroom-identities.json"
    setup = args.action == "setup"
    state = load_state(path, sub, tenant, env, setup=setup)
    register_apps(name, path, state, setup=setup)
    if setup:
        configure_directory(name, state)
    else:
        delete_apps(name, path, state, env)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        raise SystemExit("CLI operation failed. Check the preceding error, then retry.") from None
