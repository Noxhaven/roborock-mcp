from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from roborock.data import NamedRoomMapping
from roborock.data.v1.v1_clean_modes import (
    CleanRoutes,
    CleaningMode,
    VacuumModes,
    WaterModes,
    get_cleaning_mode_options,
)
from roborock.data.v1.v1_code_mappings import RoborockStateCode
from roborock.data.v1.v1_containers import MAIN_BRUSH_REPLACE_TIME, FILTER_REPLACE_TIME, SIDE_BRUSH_REPLACE_TIME, SENSOR_DIRTY_REPLACE_TIME
from roborock.devices.device import RoborockDevice
from roborock.devices.device_manager import DeviceManager, UserParams, create_device_manager
from roborock.exceptions import RoborockException, RoborockUnsupportedFeature
from roborock.roborock_typing import RoborockCommand

from roborock_mcp.auth_store import AuthError, StoredAuth, load_auth
from roborock_mcp.enums import (
    CleanModeLabel,
    MopRouteLabel,
    SuctionLabel,
    ValidationError,
    WaterLabel,
    mop_route_to_clean_route,
    parse_clean_mode_label,
    suction_to_vacuum_mode,
    validate_repeat,
    water_to_water_mode,
)
from roborock_mcp.rooms import RoomMapping, resolve_room_names


class NotSupportedError(Exception):
    pass


@dataclass
class DeviceSummary:
    duid: str
    name: str
    model: str
    protocol: str
    connected: bool
    local: bool


class RoborockController:
    """Thin async wrapper around python-roborock with friendly errors."""

    def __init__(self, stored: StoredAuth) -> None:
        self._stored = stored
        self._manager: DeviceManager | None = None
        self._device_id = os.environ.get("ROBOROCK_DEVICE_ID")

    @classmethod
    def from_auth_file(cls) -> RoborockController:
        return cls(load_auth())

    async def _manager_get(self) -> DeviceManager:
        if self._manager is None:
            params = UserParams(
                username=self._stored.email,
                user_data=self._stored.user_data,
                base_url=self._stored.base_url,
            )
            self._manager = await create_device_manager(params, prefer_cache=True)
        return self._manager

    async def _pick_device(self) -> RoborockDevice:
        manager = await self._manager_get()
        devices = await manager.get_devices()
        if not devices:
            raise RoborockException("No Roborock devices on this account")
        if self._device_id:
            for dev in devices:
                if dev.duid == self._device_id:
                    await dev.start_connect()
                    return dev
            raise RoborockException(f"Device id {self._device_id!r} not found on account")
        for dev in devices:
            if dev.v1_properties or dev.b01_q10_properties or dev.b01_q7_properties:
                await dev.start_connect()
                return dev
        dev = devices[0]
        await dev.start_connect()
        return dev

    async def close(self) -> None:
        if self._manager:
            await self._manager.close()
            self._manager = None

    def _require_v1(self, device: RoborockDevice):
        if not device.v1_properties:
            raise NotSupportedError(
                f"This command needs the V1 vacuum API. Device {device.name!r} uses a different protocol "
                f"({device.product.model}). Room cleaning and most dock features work on standard robot vacuums."
            )
        return device.v1_properties

    async def list_devices(self) -> list[dict[str, Any]]:
        manager = await self._manager_get()
        devices = await manager.get_devices()
        out: list[dict[str, Any]] = []
        for d in devices:
            protocol = "v1" if d.v1_properties else "b01" if (d.b01_q10_properties or d.b01_q7_properties) else "other"
            out.append(
                {
                    "duid": d.duid,
                    "name": d.name,
                    "model": d.product.model,
                    "protocol": protocol,
                    "connected": d.is_connected,
                    "local_connection": d.is_local_connected,
                }
            )
        return out

    async def get_status(self) -> dict[str, Any]:
        device = await self._pick_device()
        if device.v1_properties:
            props = device.v1_properties
            await props.status.refresh()
            st = props.status
            state = None
            if st.state is not None:
                try:
                    state = RoborockStateCode(st.state).name
                except ValueError:
                    state = str(st.state)
            err_name = getattr(st.error_code, "name", None) if st.error_code is not None else None
            dock_err = getattr(st, "dock_error_status", None)
            dock_name = getattr(dock_err, "name", None) if dock_err is not None else None
            return {
                "device_id": device.duid,
                "name": device.name,
                "model": device.product.model,
                "connection": "local" if device.is_local_connected else "cloud",
                "state": state,
                "battery_percent": st.battery,
                "error_code": int(st.error_code) if st.error_code is not None else None,
                "error_name": err_name,
                "dock_error": dock_name,
                "cleaning_mode": st.current_cleaning_mode_name,
                "fan_power": st.fan_speed_name,
                "water_level": st.water_mode_name,
                "mop_route": st.mop_route_name,
                "in_cleaning": st.in_cleaning,
                "in_returning": st.in_returning,
                "in_charging": st.in_charging,
                "in_docking": getattr(st, "in_docking", None),
            }
        if device.b01_q10_properties:
            trait = device.b01_q10_properties.status
            await trait.refresh()
            return {"device_id": device.duid, "name": device.name, "model": device.product.model, "status": str(trait)}
        if device.b01_q7_properties:
            return {"device_id": device.duid, "name": device.name, "model": device.product.model, "protocol": "b01_q7"}
        raise NotSupportedError("Status is not implemented for this device type yet")

    def _room_mappings(self, rooms: list[NamedRoomMapping]) -> list[RoomMapping]:
        result: list[RoomMapping] = []
        for room in rooms:
            name = room.name or f"Room {room.segment_id}"
            result.append(RoomMapping(segment_id=room.segment_id, name=name))
        return result

    async def list_rooms(self) -> list[dict[str, Any]]:
        device = await self._pick_device()
        props = self._require_v1(device)
        await props.rooms.refresh()
        rooms = props.rooms.rooms or []
        return [
            {"segment_id": r.segment_id, "name": r.name or f"Room {r.segment_id}", "iot_id": r.iot_id}
            for r in rooms
        ]

    async def get_consumables(self) -> dict[str, Any]:
        device = await self._pick_device()
        props = self._require_v1(device)
        await props.consumables.refresh()
        c = props.consumables

        def pack(hours_used: int | None, hours_left: int | None, max_hours: int) -> dict[str, Any]:
            pct = None
            if hours_used is not None:
                pct = max(0, min(100, round(100 * (1 - hours_used / max_hours))))
            return {
                "hours_used": hours_used,
                "hours_left": hours_left,
                "percent_remaining": pct,
            }

        return {
            "main_brush": pack(c.main_brush_work_time, c.main_brush_time_left, MAIN_BRUSH_REPLACE_TIME),
            "side_brush": pack(c.side_brush_work_time, c.side_brush_time_left, SIDE_BRUSH_REPLACE_TIME),
            "filter": pack(c.filter_work_time, c.filter_time_left, FILTER_REPLACE_TIME),
            "sensors": pack(c.sensor_dirty_time, c.sensor_time_left, SENSOR_DIRTY_REPLACE_TIME),
            "mop_roller": pack(c.moproller_work_time, c.mop_roller_time_left, 360),
        }

    async def start(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_START)
            return "Cleaning started"
        if device.b01_q10_properties:
            await device.b01_q10_properties.vacuum.start_clean()
            return "Cleaning started"
        if device.b01_q7_properties:
            await device.b01_q7_properties.start_clean()
            return "Cleaning started"
        raise NotSupportedError("Start is not supported on this device type")

    async def stop(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_STOP)
            return "Cleaning stopped"
        if device.b01_q10_properties:
            await device.b01_q10_properties.vacuum.stop_clean()
            return "Cleaning stopped"
        if device.b01_q7_properties:
            await device.b01_q7_properties.stop_clean()
            return "Cleaning stopped"
        raise NotSupportedError("Stop is not supported on this device type")

    async def pause(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_PAUSE)
            return "Cleaning paused"
        if device.b01_q10_properties:
            await device.b01_q10_properties.vacuum.pause_clean()
            return "Cleaning paused"
        if device.b01_q7_properties:
            await device.b01_q7_properties.pause_clean()
            return "Cleaning paused"
        raise NotSupportedError("Pause is not supported on this device type")

    async def resume(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_START)
            return "Cleaning resumed"
        if device.b01_q10_properties:
            await device.b01_q10_properties.vacuum.resume_clean()
            return "Cleaning resumed"
        if device.b01_q7_properties:
            await device.b01_q7_properties.start_clean()
            return "Cleaning resumed (B01 Q7 uses start to continue)"
        raise NotSupportedError("Resume is not supported on this device type")

    async def return_to_dock(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_CHARGE)
            return "Returning to dock"
        if device.b01_q10_properties:
            await device.b01_q10_properties.vacuum.return_home()
            return "Returning to dock"
        if device.b01_q7_properties:
            await device.b01_q7_properties.return_home()
            return "Returning to dock"
        raise NotSupportedError("Return to dock is not supported on this device type")

    async def spot_clean(self) -> str:
        device = await self._pick_device()
        if device.v1_properties:
            await device.v1_properties.command.send(RoborockCommand.APP_SPOT)
            return "Spot cleaning started"
        raise NotSupportedError("Spot clean is not supported on this model")

    async def empty_dustbin(self) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        if not props.dust_collection:
            raise NotSupportedError("Auto-empty dustbin is not supported on this model (no self-empty dock)")
        await props.dust_collection.start_dust_collection()
        return "Dock dust collection started"

    async def wash_mops(self) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        if not props.wash_towel_mode:
            raise NotSupportedError("Mop washing at the dock is not supported on this model")
        await props.wash_towel_mode.start_wash()
        return "Mop wash started"

    async def _set_motor_modes(
        self,
        props,
        *,
        fan: VacuumModes | None = None,
        water: WaterModes | None = None,
        route: CleanRoutes | None = None,
    ) -> None:
        await props.status.refresh()
        st = props.status
        features = props.device_features
        params: dict[str, int] = {}
        if fan is not None:
            params["fan_power"] = fan.code
        elif st.fan_power is not None:
            params["fan_power"] = int(st.fan_power)
        if water is not None:
            params["water_box_mode"] = water.code
        elif st.water_box_mode is not None:
            params["water_box_mode"] = int(st.water_box_mode)
        if features.is_clean_route_setting_supported:
            if route is not None:
                params["mop_mode"] = route.code
            elif st.mop_mode is not None:
                params["mop_mode"] = int(st.mop_mode)
        await props.command.send(RoborockCommand.SET_CLEAN_MOTOR_MODE, params=[params])

    async def set_clean_mode(self, mode: CleanModeLabel) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        cleaning = parse_clean_mode_label(mode)
        if cleaning not in get_cleaning_mode_options(props.device_features):
            raise NotSupportedError(f"Cleaning mode {mode!r} is not supported on this model")
        await props.status.set_cleaning_mode(cleaning)
        return f"Cleaning mode set to {mode}"

    async def set_suction(self, suction: SuctionLabel) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        fan = suction_to_vacuum_mode(suction, props.device_features)
        await self._set_motor_modes(props, fan=fan)
        return f"Suction set to {suction}"

    async def set_mop_water(self, water: WaterLabel) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        mode = water_to_water_mode(water, props.device_features)
        await self._set_motor_modes(props, water=mode)
        return f"Mop water set to {water}"

    async def set_mop_route(self, route: MopRouteLabel) -> str:
        device = await self._pick_device()
        props = self._require_v1(device)
        region = self._stored.user_data.region or "us"
        route_mode = mop_route_to_clean_route(route, props.device_features, region)
        await self._set_motor_modes(props, route=route_mode)
        return f"Mop route set to {route}"

    async def clean_rooms(
        self,
        room_names: list[str],
        *,
        repeat: int = 1,
        mode: str | None = None,
        suction: SuctionLabel | None = None,
        water: WaterLabel | None = None,
        mop_route: MopRouteLabel | None = None,
    ) -> str:
        validate_repeat(repeat)
        device = await self._pick_device()
        props = self._require_v1(device)
        await props.rooms.refresh()
        named = props.rooms.rooms or []
        mapping = self._room_mappings(named)
        segment_ids, errors = resolve_room_names(room_names, mapping)
        if errors:
            raise ValidationError("; ".join(errors))
        if not segment_ids:
            raise ValidationError("No rooms matched")

        if mode:
            await self.set_clean_mode(mode)  # type: ignore[arg-type]
        if suction:
            await self.set_suction(suction)
        if water:
            await self.set_mop_water(water)
        if mop_route:
            await self.set_mop_route(mop_route)

        customize = props.customize_clean_mode
        segment_params: list[dict[str, Any]] = [{"segments": segment_ids}]
        if repeat > 1:
            segment_params = [{"segments": segment_ids, "repeat": repeat}]
        if repeat > 1 and customize and (suction or water or mop_route):
            features = props.device_features
            region = self._stored.user_data.region or "us"
            fan = suction_to_vacuum_mode(suction, features) if suction else None
            water_mode = water_to_water_mode(water, features) if water else None
            route_mode = mop_route_to_clean_route(mop_route, features, region) if mop_route else None
            for seg in segment_ids:
                await customize.set_segment_clean_mode(
                    seg,
                    fan_power=fan,
                    water_box_mode=water_mode,
                    mop_mode=route_mode,
                    repeat=repeat,
                )
        await props.command.send(RoborockCommand.APP_SEGMENT_CLEAN, params=segment_params)
        return f"Cleaning rooms: {', '.join(room_names)}"