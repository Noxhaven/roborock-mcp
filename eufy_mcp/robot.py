from __future__ import annotations

from typing import Any

from eufy_mcp.enums import (
    ValidationError,
    parse_clean_mode,
    parse_mop_route,
    parse_suction,
    parse_water,
    validate_repeat,
)
from eufy_mcp.hub import EufyHub
from eufy_mcp.mqtt_device import NotSupportedError
from eufy_mcp.rooms import RoomMapping, resolve_room_names
from eufy_mcp.vendor.robovac_mqtt.const import EUFY_CLEAN_NOVEL_CLEAN_SPEED


class EufyController:
    def __init__(self, hub: EufyHub | None = None) -> None:
        self._hub = hub or EufyHub()

    async def list_devices(self) -> list[dict[str, Any]]:
        return await self._hub.list_device_infos()

    async def _dev(self):
        return await self._hub.get_device()

    async def get_status(self) -> dict[str, Any]:
        dev = await self._dev()
        s = dev.state
        return {
            "device_id": dev.device_id,
            "name": dev.device_name,
            "model": dev.device_model,
            "connection": "cloud_mqtt",
            "activity": s.activity,
            "battery_percent": s.battery_level,
            "error_code": s.error_code,
            "error_message": s.error_message or None,
            "charging": s.charging,
            "cleaning_mode": s.cleaning_mode,
            "fan_speed": s.fan_speed,
            "mop_water_level": s.mop_water_level,
            "cleaning_intensity": s.cleaning_intensity,
            "map_id": s.map_id,
            "dock_status": s.dock_status,
            "task_status": s.task_status,
        }

    async def list_rooms(self) -> list[dict[str, Any]]:
        dev = await self._dev()
        rooms = dev.state.rooms
        if not rooms:
            return []
        return [{"room_id": r["id"], "name": r.get("name") or f"Room {r['id']}"} for r in rooms]

    async def get_consumables(self) -> dict[str, Any]:
        dev = await self._dev()
        a = dev.state.accessories

        def pack(used: int) -> dict[str, Any]:
            pct = max(0, min(100, 100 - used)) if used is not None and 0 <= used <= 100 else None
            return {"percent_remaining": pct, "raw_usage": used}

        return {
            "main_brush": pack(a.main_brush_usage),
            "side_brush": pack(a.side_brush_usage),
            "filter": pack(a.filter_usage),
            "sensors": pack(a.sensor_usage),
            "mop": pack(a.mop_usage),
        }

    async def start(self) -> str:
        dev = await self._dev()
        if dev.state.activity == "paused":
            await dev.send_command(dev.build_device_command("play"))
            return "Cleaning resumed"
        await dev.send_command(dev.build_device_command("start_auto"))
        return "Whole-home cleaning started"

    async def stop(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("stop"))
        return "Cleaning stopped"

    async def pause(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("pause"))
        return "Cleaning paused"

    async def resume(self) -> str:
        dev = await self._dev()
        if dev.state.activity != "paused":
            await dev.send_command(dev.build_device_command("start_auto"))
            return "Cleaning started (robot was not paused)"
        await dev.send_command(dev.build_device_command("play"))
        return "Cleaning resumed"

    async def return_to_dock(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("return_to_base"))
        return "Returning to dock"

    async def spot_clean(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("clean_spot"))
        return "Spot cleaning started"

    async def empty_dustbin(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("collect_dust"))
        return "Auto-empty / dust collection started"

    async def wash_mops(self) -> str:
        dev = await self._dev()
        await dev.send_command(dev.build_device_command("go_selfcleaning"))
        return "Mop washing at dock started"

    async def set_clean_mode(self, mode: str) -> str:
        dev = await self._dev()
        eufy_mode = parse_clean_mode(mode)
        await dev.send_command(dev.build_device_command("set_cleaning_mode", clean_mode=eufy_mode))
        return f"Cleaning mode preference set toward {mode}"

    async def set_suction(self, suction: str) -> str:
        dev = await self._dev()
        fan = parse_suction(suction)
        allowed = {s.value for s in EUFY_CLEAN_NOVEL_CLEAN_SPEED}
        if fan not in allowed and dev.api_type == "novel":
            raise ValidationError(f"Suction {suction!r} is not supported on this model")
        await dev.send_command(dev.build_device_command("set_fan_speed", fan_speed=fan))
        return f"Suction set to {suction}"

    async def set_mop_water(self, water: str) -> str:
        dev = await self._dev()
        level = parse_water(water)
        if level is None:
            await dev.send_command(dev.build_device_command("set_cleaning_mode", cleaning_mode="vacuum"))
            return "Water off (vacuum-only mode)"
        await dev.send_command(dev.build_device_command("set_water_level", water_level=level))
        return f"Mop water set to {water}"

    async def set_mop_route(self, mop_route: str) -> str:
        dev = await self._dev()
        intensity = parse_mop_route(mop_route)
        await dev.send_command(
            dev.build_device_command("set_cleaning_intensity", cleaning_intensity=intensity)
        )
        return f"Cleaning intensity set to {mop_route}"

    async def clean_rooms(
        self,
        room_names: list[str],
        *,
        repeat: int = 1,
        mode: str | None = None,
        suction: str | None = None,
        water: str | None = None,
        mop_route: str | None = None,
    ) -> str:
        validate_repeat(repeat)
        dev = await self._dev()
        rooms = dev.state.rooms
        if not rooms:
            raise NotSupportedError(
                "Room list not available yet. Cloud MQTT needs map/room data from the robot "
                "(run a clean once in the app, or wait a minute after connect)."
            )
        mapping = [RoomMapping(r["id"], r.get("name") or f"Room {r['id']}") for r in rooms]
        room_ids, errors = resolve_room_names(room_names, mapping)
        if errors:
            raise ValidationError("; ".join(errors))
        map_id = dev.resolve_map_id()

        custom_kwargs: dict[str, Any] = {}
        if suction:
            custom_kwargs["fan_speed"] = parse_suction(suction)
        if water:
            wl = parse_water(water)
            if wl:
                custom_kwargs["water_level"] = wl
            elif mode is None:
                custom_kwargs["clean_mode"] = "vacuum"
        if mode:
            custom_kwargs["clean_mode"] = parse_clean_mode(mode)
        if mop_route:
            custom_kwargs["clean_intensity"] = parse_mop_route(mop_route)
        if repeat > 1:
            custom_kwargs["clean_times"] = repeat

        if custom_kwargs:
            await dev.send_command(
                dev.build_device_command(
                    "set_room_custom",
                    room_config=room_ids,
                    map_id=map_id,
                    **custom_kwargs,
                )
            )
            await dev.send_command(
                dev.build_device_command("room_clean", room_ids=room_ids, map_id=map_id, mode="CUSTOMIZE")
            )
        else:
            await dev.send_command(
                dev.build_device_command("room_clean", room_ids=room_ids, map_id=map_id)
            )
        return f"Cleaning rooms: {', '.join(room_names)}"