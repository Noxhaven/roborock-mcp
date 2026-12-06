from __future__ import annotations

import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from eufy_mcp.auth_store import AuthError
from eufy_mcp.enums import ValidationError
from eufy_mcp.http_auth import BearerTokenMiddleware, required_mcp_token
from eufy_mcp.mqtt_device import NotSupportedError
from eufy_mcp.robot import EufyController

_controller: EufyController | None = None


def _get_controller() -> EufyController:
    global _controller
    if _controller is None:
        _controller = EufyController()
    return _controller


def _tool_error(exc: Exception) -> str:
    if isinstance(exc, (AuthError, NotSupportedError, ValidationError)):
        return str(exc)
    return f"Eufy error: {exc}"


mcp = MCPServer("eufy-clean")


@mcp.tool()
async def get_status() -> dict[str, Any]:
    """Robot activity, battery, errors, cleaning mode, fan/water levels, and map id."""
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
    """Room names and ids from the current map (MQTT map stream)."""
    try:
        return await _get_controller().list_rooms()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def get_consumables() -> dict[str, Any]:
    """Brush, filter, sensor, and mop wear (percent remaining when reported)."""
    try:
        return await _get_controller().get_consumables()
    except Exception as exc:
        return {"error": _tool_error(exc)}


@mcp.tool()
async def start() -> str:
    try:
        return await _get_controller().start()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def stop() -> str:
    try:
        return await _get_controller().stop()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def pause() -> str:
    try:
        return await _get_controller().pause()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def resume() -> str:
    try:
        return await _get_controller().resume()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def return_to_dock() -> str:
    try:
        return await _get_controller().return_to_dock()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def clean_rooms(
    room_names: list[str] | None = None,
    repeat: int = 1,
    mode: str | None = None,
    suction: str | None = None,
    water: str | None = None,
    mop_route: str | None = None,
    rooms: list[str] | None = None,
) -> str:
    """Clean named rooms now (fuzzy match). Example: {"room_names": ["Room A"], "mode": "vacuum"}.

    room_names: room names from list_rooms ("rooms" is accepted as an alias).
    mode: vacuum | mop | vacuum_mop. suction: quiet | balanced | turbo | max.
    water: off | low | medium | high. mop_route: fast | standard | deep. repeat: 1-3.
    With no mode/suction/water/mop_route the robot uses each room's saved app
    settings. Any of them overrides those settings for this clean (unset ones
    copy the robot's current defaults) and is saved as the rooms' new app settings.
    set_clean_mode does NOT affect room cleans; pass mode here instead.
    """
    names = list(room_names or []) + list(rooms or [])
    try:
        return await _get_controller().clean_rooms(
            names,
            repeat=repeat,
            mode=mode,
            suction=suction,
            water=water,
            mop_route=mop_route,
        )
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_clean_mode(mode: str) -> str:
    """Default mode for whole-home cleans: vacuum | mop | vacuum_mop. Not used by clean_rooms (pass mode there)."""
    try:
        return await _get_controller().set_clean_mode(mode)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_suction(suction: str) -> str:
    """Set suction power: quiet | balanced | turbo | max (balanced maps to Standard)."""
    try:
        return await _get_controller().set_suction(suction)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_mop_water(water: str) -> str:
    """Set mop water level: off | low | medium | high (off switches to vacuum-only)."""
    try:
        return await _get_controller().set_mop_water(water)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def set_mop_route(mop_route: str) -> str:
    """Set cleaning intensity / mop route: fast | standard | deep."""
    try:
        return await _get_controller().set_mop_route(mop_route)
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def spot_clean() -> str:
    try:
        return await _get_controller().spot_clean()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def empty_dustbin() -> str:
    try:
        return await _get_controller().empty_dustbin()
    except Exception as exc:
        return _tool_error(exc)


@mcp.tool()
async def wash_mops() -> str:
    try:
        return await _get_controller().wash_mops()
    except Exception as exc:
        return _tool_error(exc)


def main_stdio() -> None:
    mcp.run(transport="stdio")


def main_http() -> None:
    import asyncio
    import uvicorn

    host = os.environ.get("MCP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_PORT", "8000"))
    token = required_mcp_token()
    path = os.environ.get("MCP_HTTP_PATH", "/mcp")
    app = mcp.streamable_http_app(streamable_http_path=path, json_response=True, stateless_http=True, host=host)
    app.add_middleware(BearerTokenMiddleware, token=token)

    async def _warm_up() -> None:
        # Log in and open the robot's MQTT session at startup, so the first tool
        # call after a restart doesn't pay several seconds of cloud login.
        try:
            await _get_controller().list_rooms()
        except Exception as exc:  # the first tool call will retry and report it
            print(f"eufy warm-up failed: {exc}", flush=True)

    async def _run() -> None:
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        warm = asyncio.create_task(_warm_up())
        try:
            await uvicorn.Server(config).serve()
        finally:
            warm.cancel()

    asyncio.run(_run())


if __name__ == "__main__":
    transport = os.environ.get("MCP_TRANSPORT", "http")
    if transport == "stdio":
        main_stdio()
    else:
        main_http()