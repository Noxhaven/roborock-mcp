from unittest.mock import AsyncMock, MagicMock

import pytest

from eufy_mcp.mqtt_device import MqttVacuumDevice


def _device(connected_states):
    """Device whose broker link reports the given is_connected() values in turn."""
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    dev.CONNECT_TIMEOUT = 0.2
    states = iter(connected_states)
    last = [False]

    def is_connected():
        last[0] = next(states, last[0])
        return last[0]

    client = MagicMock()
    client._mqtt_client.is_connected.side_effect = is_connected
    client.send_command = AsyncMock()
    dev._client = client
    dev.connect = AsyncMock()
    return dev, client


@pytest.mark.asyncio
async def test_waits_for_broker_then_sends():
    dev, client = _device([False, False, True])
    await dev.send_command({"152": "x"})
    client.send_command.assert_awaited_once_with({"152": "x"})
    dev.connect.assert_not_awaited()


@pytest.mark.asyncio
async def test_reconnects_once_when_link_stays_down():
    dev, client = _device([False] * 1000)

    async def reconnect():
        client._mqtt_client.is_connected.side_effect = lambda: True

    dev.connect.side_effect = reconnect
    await dev.send_command({"152": "x"})
    dev.connect.assert_awaited_once()
    client.send_command.assert_awaited_once()


@pytest.mark.asyncio
async def test_fails_loudly_instead_of_dropping_command():
    dev, client = _device([False] * 100000)
    with pytest.raises(ConnectionError):
        await dev.send_command({"152": "x"})
    client.send_command.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_command_is_an_error_not_a_silent_success():
    dev, client = _device([True])
    with pytest.raises(ValueError):
        await dev.send_command({})
    client.send_command.assert_not_awaited()


@pytest.mark.asyncio
async def test_connect_disconnects_previous_client_before_reconnecting(monkeypatch):
    created = []

    def fake_client(**kwargs):
        c = MagicMock()
        c.connect = AsyncMock()
        c.disconnect = AsyncMock()
        created.append(c)
        return c

    monkeypatch.setattr("eufy_mcp.mqtt_device.EufyCleanClient", fake_client)
    creds = {
        "user_id": "u",
        "app_name": "a",
        "thing_name": "t",
        "certificate_pem": "c",
        "private_key": "k",
        "endpoint_addr": "example.invalid",
    }
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, creds, "udid")
    await dev.connect()
    await dev.connect()

    assert len(created) == 2
    created[0].disconnect.assert_awaited_once()
    created[1].connect.assert_awaited_once()

