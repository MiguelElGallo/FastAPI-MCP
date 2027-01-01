"""Stockroom serves one catalog over REST and stateless Streamable HTTP."""

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastmcp.server.auth import AccessToken, AuthContext

from .catalog import CATALOG, Sku, UnknownSku, get_stock, plan_restock
from .security import Session, Settings, StockroomVerifier


def create_app(settings: Settings) -> FastAPI:
    """Register REST and MCP independently, with one verifier for both entry points."""
    app = FastAPI(title="Stockroom", version="0.1.0")
    verifier = StockroomVerifier(settings)
    # Handle missing and invalid credentials together so both return a Bearer challenge.
    bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")

    async def authenticated(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> AccessToken:
        access = await verifier.verify_token(credentials.credentials) if credentials else None
        if access is None:
            raise HTTPException(401, "Access token required", headers={"WWW-Authenticate": "Bearer"})
        return access

    def require_planner(access: Annotated[AccessToken, Depends(authenticated)]) -> None:
        # A valid Reader token can access stock but lacks permission to plan a restock.
        if not verifier.may_plan(access):
            raise HTTPException(403, "Use Planner with Inventory.Plan")

    @app.get("/health")
    def health() -> dict[str, str]:
        """Check that the worker is running without requiring an interactive login."""
        return {"status": "ok"}

    @app.get("/api/session")
    def session(response: Response, access: Annotated[AccessToken, Depends(authenticated)]) -> Session:
        """Inspect the verified claims without displaying the token or user."""
        response.headers["Cache-Control"] = "no-store"
        return Session.summarize(access)

    @app.exception_handler(UnknownSku)
    async def unknown_sku(request: Request, exc: UnknownSku) -> JSONResponse:
        return JSONResponse({"detail": "Unknown SKU"}, status_code=404)

    # Route dependencies keep security arguments out of the shared functions' MCP schemas.
    app.get("/api/stock/{sku}", dependencies=[Depends(authenticated)])(get_stock)
    app.get("/api/plan/{sku}", dependencies=[Depends(require_planner)])(plan_restock)

    # FastAPI dependencies do not run on MCP requests. Protect the whole transport,
    # then use a per-tool check for both discovery and direct calls.
    mcp = app.mcp(auth=verifier.provider())

    def planner_access(ctx: AuthContext) -> bool:
        return verifier.may_plan(ctx.token)

    mcp.tool(get_stock)
    mcp.tool(plan_restock, auth=planner_access)

    @mcp.resource("stockroom://catalog", mime_type="application/json")
    def catalog() -> list[dict[str, str | int]]:
        """Every product and its available stock."""
        return [item.model_dump() for item in CATALOG.values()]

    @mcp.prompt
    def stock_check(sku: Sku) -> str:
        """Ask the assistant to check inventory without placing an order."""
        return f"Use get_stock to report the available quantity for {sku}."

    return app
