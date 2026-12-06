import pytest
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from eufy_mcp.http_auth import BearerTokenMiddleware


@pytest.mark.asyncio
async def test_bearer():
    app = Starlette(routes=[Route("/", lambda _req: JSONResponse({"ok": True}))])
    app.add_middleware(BearerTokenMiddleware, token="secret")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as c:
        assert (await c.get("/")).status_code == 401
        assert (await c.get("/", headers={"authorization": "Bearer wrong"})).status_code == 401
        assert (await c.get("/", headers={"authorization": "Bearer secret"})).status_code == 200


@pytest.mark.asyncio
async def test_tools(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "t")
    from eufy_mcp.server import mcp

    app = mcp.streamable_http_app(streamable_http_path="/mcp", json_response=True, stateless_http=True, host="0.0.0.0")
    app.add_middleware(BearerTokenMiddleware, token="t")
    h = {"authorization": "Bearer t", "accept": "application/json", "content-type": "application/json"}
    async with app.router.lifespan_context(app), AsyncClient(
        transport=ASGITransport(app=app), base_url="http://127.0.0.1"
    ) as c:
        await c.post(
            "/mcp",
            headers=h,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "t", "version": "1"},
                },
            },
        )
        r = await c.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        assert "clean_rooms" in {t["name"] for t in r.json()["result"]["tools"]}
