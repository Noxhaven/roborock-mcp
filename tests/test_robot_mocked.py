from unittest.mock import AsyncMock, MagicMock

import pytest

from eufy_mcp.mqtt_device import MqttVacuumDevice
from eufy_mcp.robot import EufyController


def _controller(*, activity: str = "idle") -> tuple[EufyController, MqttVacuumDevice]:
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    dev.state.activity = activity
    dev.send_command = AsyncMock()  # type: ignore[method-assign]
    hub = MagicMock()
    hub.get_device = AsyncMock(return_value=dev)
    return EufyController(hub), dev


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "activity,method,args",
    [
        ("idle", "start", ()),
        ("paused", "start", ()),
        ("cleaning", "stop", ()),
        ("cleaning", "pause", ()),
        ("idle", "resume", ()),
        ("paused", "resume", ()),
        ("idle", "return_to_dock", ()),
        ("idle", "spot_clean", ()),
        ("docked", "empty_dustbin", ()),
        ("docked", "wash_mops", ()),
        ("idle", "set_clean_mode", ("vacuum",)),
        ("idle", "set_suction", ("turbo",)),
        ("idle", "set_mop_water", ("off",)),
        ("idle", "set_mop_water", ("low",)),
        ("idle", "set_mop_route", ("deep",)),
    ],
)
async def test_every_controller_action_builds_non_empty_protocol_payload(activity, method, args):
    ctl, dev = _controller(activity=activity)
    await getattr(ctl, method)(*args)
    dev.send_command.assert_awaited_once()
    (payload,) = dev.send_command.await_args.args
    assert isinstance(payload, dict) and payload


def test_build_device_command_rejects_wrong_kwarg_name():
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    with pytest.raises(TypeError, match=r"cleaning_mode.*clean_mode"):
        dev.build_device_command("set_cleaning_mode", cleaning_mode="vacuum")  # type: ignore[call-overload]


def test_build_device_command_rejects_unknown_command():
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    with pytest.raises(ValueError, match="Unknown device command"):
        dev.build_device_command("nonexistent_cmd")  # type: ignore[call-overload]


def test_build_device_command_rejects_empty_payload():
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    with pytest.raises(ValueError, match="empty payload"):
        dev.build_device_command("set_cleaning_mode", clean_mode="not-a-mode")
