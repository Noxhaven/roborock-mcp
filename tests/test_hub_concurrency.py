import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from eufy_mcp.auth_store import StoredAuth
from eufy_mcp.hub import EufyHub


@pytest.mark.asyncio
async def test_concurrent_get_device_shares_single_login_and_mqtt_connect(monkeypatch):
    login_started = asyncio.Event()
    release_login = asyncio.Event()
    connect_started = asyncio.Event()
    release_connect = asyncio.Event()
    login_calls = 0
    connect_calls = 0

    class FakeLogin:
        def __init__(self, email, password, openudid, websession=None):
            self.openudid = openudid
            self.mqtt_credentials = None
            self.mqtt_devices = []
            self.cloud_devices = []
            self.eufyApi = SimpleNamespace(session={"t": "1"})

        async def init(self):
            nonlocal login_calls
            login_calls += 1
            login_started.set()
            await release_login.wait()
            self.mqtt_credentials = {"user_id": "u"}
            self.mqtt_devices = [{"deviceId": "D1", "deviceModel": "T2351", "mqtt": True}]

    class FakeDevice:
        def __init__(self, info, creds, openudid):
            self.device_id = info["deviceId"]

        async def connect(self):
            nonlocal connect_calls
            connect_calls += 1
            connect_started.set()
            await release_connect.wait()

        async def disconnect(self):
            pass

    monkeypatch.setattr("eufy_mcp.hub.EufyLogin", FakeLogin)
    monkeypatch.setattr("eufy_mcp.hub.MqttVacuumDevice", FakeDevice)
    monkeypatch.setattr("eufy_mcp.hub.save_auth", MagicMock())
    monkeypatch.setattr(
        "eufy_mcp.hub.load_auth",
        lambda: StoredAuth(email="a@b.com", openudid="0" * 32, session={}, mqtt=None, password="pw"),
    )

    hub = EufyHub()
    t1 = asyncio.create_task(hub.get_device())
    await login_started.wait()
    t2 = asyncio.create_task(hub.get_device())
    await asyncio.sleep(0)
    release_login.set()

    await connect_started.wait()
    await asyncio.sleep(0)
    release_connect.set()

    d1, d2 = await asyncio.gather(t1, t2)
    await hub.close()

    assert d1 is d2
    assert login_calls == 1
    assert connect_calls == 1
