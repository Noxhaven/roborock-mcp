import pytest
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette

from roborock_mcp.http_auth import BearerTokenMiddleware


@pytest.mark.asyncio
async def test_bearer_rejects_missing_token():
    app = Starlette()
    app.add_middleware(BearerTokenMiddleware, token="secret")
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_mcp_lists_tools_over_http(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "test-token")
    from roborock_mcp.server import mcp

    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
    )
    app.add_middleware(BearerTokenMiddleware, token="test-token")
    headers = {
        "authorization": "Bearer test-token",
        "accept": "application/json",
        "content-type": "application/json",
    }
    init_body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1.0"},
        },
    }
    transport = ASGITransport(app=app)
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            init = await client.post("/mcp", headers=headers, json=init_body)
            assert init.status_code == 200
            tools_body = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
            tools = await client.post("/mcp", headers=headers, json=tools_body)
            assert tools.status_code == 200
            data = tools.json()
            names = {t["name"] for t in data["result"]["tools"]}
            assert "get_status" in names
            assert "clean_rooms" in names


@pytest.mark.asyncio
async def test_tool_registry():
    from roborock_mcp.server import mcp

    names = {t.name for t in await mcp.list_tools()}
    assert "empty_dustbin" in names
    assert "wash_mops" in names