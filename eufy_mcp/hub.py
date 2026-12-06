from __future__ import annotations

import asyncio
import logging
import os
import random
import string
from typing import Any

import aiohttp

from eufy_mcp.auth_store import AuthError, StoredAuth, load_auth, save_auth
from eufy_mcp.mqtt_device import MqttVacuumDevice, NotSupportedError
from eufy_mcp.vendor.robovac_mqtt.api.cloud import EufyLogin, EufyLoginError

_LOGGER = logging.getLogger(__name__)


class EufyHub:
    def __init__(self) -> None:
        self._stored: StoredAuth | None = None
        self._login: EufyLogin | None = None
        self._session: aiohttp.ClientSession | None = None
        self._devices: dict[str, MqttVacuumDevice] = {}
        self._device_id = os.environ.get("EUFY_DEVICE_ID")
        self._login_lock = asyncio.Lock()
        self._device_lock = asyncio.Lock()

    async def _session_get(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def _password(self, stored: StoredAuth) -> str:
        if stored.password:
            return stored.password
        env = os.environ.get("EUFY_PASSWORD")
        if env:
            return env
        raise AuthError(
            "No password available. Log in again with `eufy-mcp auth login` "
            "or set EUFY_PASSWORD for automatic session refresh."
        )

    async def _ensure_login(self) -> EufyLogin:
        if self._login and self._login.mqtt_credentials:
            return self._login
        async with self._login_lock:
            if self._login and self._login.mqtt_credentials:
                return self._login
            stored = self._stored or load_auth()
            self._stored = stored
            session = await self._session_get()
            login = EufyLogin(stored.email, self._password(stored), stored.openudid, websession=session)
            try:
                await login.init()
            except EufyLoginError as exc:
                raise AuthError(f"Eufy login failed: {exc}") from exc
            if not login.mqtt_credentials:
                raise AuthError(
                    "No MQTT credentials for this account. The X10 Pro Omni needs the Eufy Clean "
                    "MQTT (AIoT) path — check the app account and region."
                )
            self._login = login
            save_auth(
                stored.email,
                openudid=stored.openudid,
                session=login.eufyApi.session or stored.session,
                mqtt=login.mqtt_credentials,
                password=stored.password,
            )
            return login

    async def list_device_infos(self) -> list[dict[str, Any]]:
        login = await self._ensure_login()
        out: list[dict[str, Any]] = []
        for info in login.mqtt_devices:
            out.append(
                {
                    "device_id": info.get("deviceId"),
                    "name": info.get("deviceName"),
                    "model": info.get("deviceModel"),
                    "protocol": info.get("apiType", "novel"),
                    "mqtt": True,
                }
            )
        for info in login.cloud_devices:
            out.append(
                {
                    "device_id": info.get("deviceId"),
                    "name": info.get("deviceName"),
                    "model": info.get("deviceModel"),
                    "protocol": "legacy/cloud",
                    "mqtt": False,
                }
            )
        return out

    async def get_device(self) -> MqttVacuumDevice:
        login = await self._ensure_login()
        mqtt_devs = [d for d in login.mqtt_devices if d.get("mqtt", True)]
        if not mqtt_devs:
            raise NotSupportedError(
                "No MQTT Eufy vacuums on this account. The X10 Pro Omni (T2351) should appear as an MQTT device."
            )
        info = None
        if self._device_id:
            for d in mqtt_devs:
                if d.get("deviceId") == self._device_id:
                    info = d
                    break
            if not info:
                raise AuthError(f"Device id {self._device_id!r} not found")
        else:
            for d in mqtt_devs:
                if "T2351" in str(d.get("deviceModel", "")):
                    info = d
                    break
            info = info or mqtt_devs[0]
        device_id = info["deviceId"]
        async with self._device_lock:
            if device_id not in self._devices:
                creds = login.mqtt_credentials
                assert creds is not None
                dev = MqttVacuumDevice(info, creds, login.openudid)
                await dev.connect()
                self._devices[device_id] = dev
            return self._devices[device_id]

    async def close(self) -> None:
        for dev in self._devices.values():
            await dev.disconnect()
        self._devices.clear()
        if self._session and not self._session.closed:
            await self._session.close()

    @staticmethod
    async def login_and_save(email: str, password: str, *, openudid: str | None = None) -> str:
        ouid = openudid or "".join(random.choices(string.hexdigits, k=32))
        async with aiohttp.ClientSession() as session:
            login = EufyLogin(email, password, ouid, websession=session)
            await login.init()
            if not login.mqtt_credentials:
                raise AuthError("Login succeeded but no MQTT credentials — robot may not be on this account.")
            path = save_auth(
                email,
                openudid=ouid,
                session=login.eufyApi.session or {},
                mqtt=login.mqtt_credentials,
                password=password,
            )
            return str(path)