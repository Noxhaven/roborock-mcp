from __future__ import annotations

from typing import Any, TypedDict

from eufy_mcp.consumables import build_consumables_report
from eufy_mcp.enums import (
    ValidationError,
    parse_clean_mode,
    parse_mop_route,
    parse_suction,
    parse_water,
    validate_repeat,
)
from eufy_mcp.hub import EufyHub
from eufy_mcp.mqtt_device import MqttVacuumDevice, NotSupportedError
from eufy_mcp.rooms import RoomMapping, resolve_room_names


class RoomOverride(TypedDict):
    clean_mode: str
    fan_speed: str
    water_level: str
    clean_intensity: str
    clean_times: int


class EufyController:
    def __init__(self, hub: EufyHub | None = None) -> None:
        self._hub = hub or EufyHub()

    async def list_devices(self) -> list[dict[str, Any]]:
        return await self._hub.list_device_infos()

    async def close(self) -> None:
        await self._hub.close()

    async def _dev(self) -> MqttVacuumDevice:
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
        return build_consumables_report(dev.state.accessories, dev.device_model)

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
        return (
            f"Default cleaning mode set to {mode} (whole-home cleans). Room cleans use each "
            "room's own settings: pass mode to clean_rooms to override them."
        )

    async def set_suction(self, suction: str) -> str:
        dev = await self._dev()
        fan = parse_suction(suction)
        await dev.send_command(dev.build_device_command("set_fan_speed", fan_speed=fan))
        return f"Suction set to {suction}"

    async def set_mop_water(self, water: str) -> str:
        dev = await self._dev()
        level = parse_water(water)
        if level is None:
            await dev.send_command(dev.build_device_command("set_cleaning_mode", clean_mode="vacuum"))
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
        if not room_names:
            raise ValidationError("room_names must list at least one room")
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

        overrides = room_overrides(
            dev.state, mode=mode, suction=suction, water=water, mop_route=mop_route, repeat=repeat
        )
        if overrides is None:
            await dev.send_command(
                dev.build_device_command("room_clean", room_ids=room_ids, map_id=map_id)
            )
            return f"Cleaning rooms: {', '.join(room_names)} (each room's saved app settings)"

        await dev.send_command(
            dev.build_device_command(
                "set_room_custom",
                room_config=[{"id": rid, **overrides} for rid in room_ids],
                map_id=map_id,
            )
        )
        await dev.send_command(
            dev.build_device_command("room_clean", room_ids=room_ids, map_id=map_id, mode="CUSTOMIZE")
        )
        return (
            f"Cleaning rooms: {', '.join(room_names)} with {describe_overrides(overrides)} "
            "(also saved as these rooms' app settings)"
        )


def room_overrides(
    state: Any,
    *,
    mode: str | None,
    suction: str | None,
    water: str | None,
    mop_route: str | None,
    repeat: int,
) -> RoomOverride | None:
    if mode is None and suction is None and water is None and mop_route is None and repeat == 1:
        return None
    clean_mode = parse_clean_mode(mode) if mode is not None else None
    fan_speed = parse_suction(suction) if suction is not None else str(state.fan_speed or "")
    water_level = None
    if water is not None:
        water_level = parse_water(water)
        if water_level is None:
            if clean_mode not in (None, "vacuum"):
                raise ValidationError("water off only works with mode vacuum")
            clean_mode = "vacuum"
    clean_intensity = (
        parse_mop_route(mop_route)
        if mop_route is not None
        else str(state.cleaning_intensity or "").lower()
    )
    resolved: RoomOverride = {
        "clean_mode": clean_mode or str(state.cleaning_mode or "").lower(),
        "fan_speed": fan_speed,
        "water_level": water_level or str(state.mop_water_level or "").lower(),
        "clean_intensity": clean_intensity,
        "clean_times": repeat,
    }
    missing = [
        k for k in ("clean_mode", "fan_speed", "water_level", "clean_intensity") if not resolved[k]
    ]
    if missing:
        raise ValidationError(
            f"Cannot build complete room override: robot state missing {', '.join(missing)}"
        )
    return resolved


def describe_overrides(o: RoomOverride) -> str:
    text = f"mode {o['clean_mode']}, suction {o['fan_speed']}"
    if o["clean_mode"] != "vacuum":
        text += f", water {o['water_level']}"
    if o["clean_times"] > 1:
        text += f", {o['clean_times']} passes"
    return text
