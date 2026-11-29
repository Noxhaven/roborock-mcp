from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from roborock_mcp.auth_store import AuthError
from roborock_mcp.enums import ValidationError
from roborock_mcp.http_auth import BearerTokenMiddleware, required_mcp_token
from roborock_mcp.robot import NotSupportedError, RoborockController

_controller: RoborockController | None = None


def _get_controller() -> RoborockController:
    global _controller
    if _controller is None:
        _controller = RoborockController.from_auth_file()
    return _controller


def _tool_error(exc: Exception) -> str:
    if isinstance(exc, AuthError):
        return str(exc)
    if isinstance(exc, NotSupportedError):
        return str(exc)
    if isinstance(exc, ValidationError):
        return str(exc)
    return f"Roborock error: {exc}"


mcp = MCPServer("roborock")


@mcp.tool()
async def get_status() -> dict[str, Any]:
    """Robot state, battery, errors, cleaning mode, and dock/charging indicators."""
    try:
        return await _get_controller().get_status()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def list_devices() -> list[dict[str, Any]] | dict[str, str]:
    try:
        return await _get_controller().list_devices()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def list_rooms() -> list[dict[str, Any]] | dict[str, str]:
    """Room names and segment ids from the current map."""
    try:
        return await _get_controller().list_rooms()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def get_consumables() -> dict[str, Any]:
    """Brush, filter, sensor, and mop roller wear (percent remaining and hours left)."""
    try:
        return await _get_controller().get_consumables()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def start() -> str:
    """Start a full-home clean."""
    try:
        return await _get_controller().start()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def stop() -> str:
    """Stop cleaning."""
    try:
        return await _get_controller().stop()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def pause() -> str:
    """Pause the current cleaning job."""
    try:
        return await _get_controller().pause()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def resume() -> str:
    """Resume after a pause."""
    try:
        return await _get_controller().resume()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def return_to_dock() -> str:
    """Send the robot back to the charging dock."""
    try:
        return await _get_controller().return_to_dock()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def clean_rooms(
    room_names: list[str],
    repeat: int = 1,
    mode: str | None = None,
    suction: str | None = None,
    water: str | None = None,
    mop_route: str | None = None,
) -> str:
    """Clean specific rooms by name. Names are matched case-insensitively with fuzzy fallback.

    repeat: 1-3. mode: vacuum | mop | vacuum_and_mop.
    suction: quiet | balanced | turbo | max.
    water: off | low | mild | medium | high.
    mop_route: fast | standard | deep.
    """
    try:
        return await _get_controller().clean_rooms(
            room_names,
            repeat=repeat,
            mode=mode,
            suction=suction,  # type: ignore[arg-type]
            water=water,  # type: ignore[arg-type]
            mop_route=mop_route,  # type: ignore[arg-type]
        )
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_clean_mode(mode: str) -> str:
    """Set high-level cleaning mode: vacuum, mop, or vacuum_and_mop."""
    try:
        return await _get_controller().set_clean_mode(mode)  # type: ignore[arg-type]
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_suction(suction: str) -> str:
    """Set fan suction: quiet, balanced, turbo, or max."""
    try:
        return await _get_controller().set_suction(suction)  # type: ignore[arg-type]
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_mop_water(water: str) -> str:
    """Set mopping water flow: off, low, mild, medium, or high."""
    try:
        return await _get_controller().set_mop_water(water)  # type: ignore[arg-type]
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_mop_route(mop_route: str) -> str:
    """Set mopping path style: fast, standard, or deep."""
    try:
        return await _get_controller().set_mop_route(mop_route)  # type: ignore[arg-type]
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def spot_clean() -> str:
    """Spot clean around the robot's current position."""
    try:
        return await _get_controller().spot_clean()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def empty_dustbin() -> str:
    """Run dock auto-empty / dust collection (requires a compatible dock)."""
    try:
        return await _get_controller().empty_dustbin()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def wash_mops() -> str:
    """Start mop washing at the dock."""
    try:
        return await _get_controller().wash_mops()
    except Exception as exc:
        return _tool_error(exc)


def main_stdio() -> None:
    mcp.run(transport="stdio")


def main_http() -> None:
    import asyncio

    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8000"))

    async def _run() -> None:
        token = required_mcp_token()
        path = os.environ.get("MCP_HTTP_PATH", "/mcp")
        app = mcp.streamable_http_app(streamable_http_path=path, json_response=True, stateless_http=True, host=host)
        app.add_middleware(BearerTokenMiddleware, token=token)
        import uvicorn

        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        server = uvicorn.Server(config)
        await server.serve()

    asyncio.run(_run())


if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "http")
    if transport == "stdio":
        main_stdio()
    else:
        main_http()