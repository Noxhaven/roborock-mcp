from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from eufy_mcp.vendor.robovac_mqtt.api.client import EufyCleanClient
from eufy_mcp.vendor.robovac_mqtt.api.commands import build_command
from eufy_mcp.vendor.robovac_mqtt.api.legacy_commands import build_legacy_command
from eufy_mcp.vendor.robovac_mqtt.api.legacy_parser import update_state_legacy
from eufy_mcp.vendor.robovac_mqtt.api.map_stream import parse_biz_protocol41, try_extract_map_data
from eufy_mcp.vendor.robovac_mqtt.api.parser import update_state
from eufy_mcp.vendor.robovac_mqtt.models import VacuumState

_LOGGER = logging.getLogger(__name__)


class NotSupportedError(Exception):
    pass


class MqttVacuumDevice:
    """Cloud MQTT session for one Eufy Clean robot (novel/scalar protocol)."""

    def __init__(
        self,
        device_info: dict[str, Any],
        creds: dict[str, Any],
        openudid: str,
    ) -> None:
        self.device_id = device_info["deviceId"]
        self.device_model = device_info["deviceModel"]
        self.device_name = device_info.get("deviceName") or device_info["deviceId"]
        self.api_type: str = device_info.get("apiType", "novel")
        self._openudid = openudid
        self._creds = creds
        self.state = VacuumState(device_model=self.device_model, api_type=self.api_type)
        if dps := device_info.get("dps"):
            self.state, _ = self._parse_dps(dps)
        self._client: EufyCleanClient | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._state_event = asyncio.Event()
        self._state_event.set()

    def _parse_dps(self, dps: dict[str, Any]) -> tuple[VacuumState, dict[str, Any]]:
        if self.api_type == "legacy":
            return update_state_legacy(self.state, dps)
        return update_state(self.state, dps)

    def resolve_map_id(self) -> int:
        return self.state.map_id or 1

    def build_device_command(self, command: str, **kwargs: Any) -> dict[str, Any]:
        if self.api_type == "legacy":
            return build_legacy_command(command, **kwargs)
        kwargs.setdefault("model", self.device_model)
        return build_command(command, api_type=self.api_type, **kwargs)

    async def connect(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._client = EufyCleanClient(
            device_id=self.device_id,
            user_id=self._creds["user_id"],
            app_name=self._creds["app_name"],
            thing_name=self._creds["thing_name"],
            access_key="",
            ticket="",
            openudid=self._openudid,
            certificate_pem=self._creds["certificate_pem"],
            private_key=self._creds["private_key"],
            device_model=self.device_model,
            endpoint=self._creds["endpoint_addr"],
        )

        self._client.set_on_message(self._handle_mqtt_sync)
        self._client.set_on_biz_message(self._handle_biz_sync)
        await self._client.connect()

    async def disconnect(self) -> None:
        if self._client:
            await self._client.disconnect()
            self._client = None

    def _handle_mqtt_sync(self, payload: bytes) -> None:
        try:
            parsed = json.loads(payload.decode("utf-8", errors="replace"))
            payload_data = parsed.get("payload", {})
            if isinstance(payload_data, str):
                payload_data = json.loads(payload_data)
            if dps := payload_data.get("data"):
                self.state, _ = self._parse_dps(dps)
                self._state_event.set()
        except Exception as exc:
            _LOGGER.warning("MQTT parse error: %s", exc)

    def _handle_biz_sync(self, payload: bytes) -> None:
        result = parse_biz_protocol41(payload)
        if not result:
            return
        _channel_id, hex_data = result
        if len(hex_data) < 15000:
            return
        map_data = try_extract_map_data(hex_data)
        if not map_data or not map_data.room_names:
            return
        rooms = [
            {"id": rid, "name": name or f"Room {rid}"}
            for rid, name in sorted(map_data.room_names.items())
        ]
        if rooms != self.state.rooms:
            self.state.rooms = rooms
            if map_data.map_id:
                self.state.map_id = map_data.map_id
            self._state_event.set()

    async def wait_state(self, timeout: float = 15.0) -> None:
        self._state_event.clear()
        try:
            async with asyncio.timeout(timeout):
                await self._state_event.wait()
        except TimeoutError:
            pass

    async def send_command(self, command_dict: dict[str, Any]) -> None:
        if not self._client:
            raise RuntimeError("MQTT not connected")
        await self._client.send_command(command_dict)