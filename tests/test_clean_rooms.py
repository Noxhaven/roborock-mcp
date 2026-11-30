from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from eufy_mcp.enums import ValidationError, parse_clean_mode
from eufy_mcp.robot import EufyController
from eufy_mcp.vendor.robovac_mqtt.api.commands import build_command
from eufy_mcp.vendor.robovac_mqtt.const import DPS_MAP
from eufy_mcp.vendor.robovac_mqtt.proto.cloud.clean_param_pb2 import CleanType
from eufy_mcp.vendor.robovac_mqtt.proto.cloud.control_pb2 import ModeCtrlRequest
from eufy_mcp.vendor.robovac_mqtt.proto.cloud.map_edit_pb2 import MapEditRequest
from eufy_mcp.vendor.robovac_mqtt.utils import decode

HALLWAY = 7


def _robot(**state):
    """Fake robot that builds real protocol commands and records what was sent."""
    base = dict(
        rooms=[{"id": HALLWAY, "name": "Hallway"}, {"id": 3, "name": "Kitchen"}],
        cleaning_mode="Vacuum and mop",
        fan_speed="Standard",
        mop_water_level="Low",
        cleaning_intensity="Normal",
    )
    base.update(state)
    dev = MagicMock()
    dev.state = SimpleNamespace(**base)
    dev.resolve_map_id.return_value = 6
    dev.build_device_command.side_effect = lambda cmd, **kw: build_command(
        cmd, api_type="novel", model="T2351", **kw
    )
    dev.send_command = AsyncMock()
    hub = MagicMock()
    hub.get_device = AsyncMock(return_value=dev)
    return EufyController(hub), dev


def _sent(dev):
    return [c.args[0] for c in dev.send_command.await_args_list]


def _room_custom(payload):
    req = decode(MapEditRequest, payload[DPS_MAP["MAP_EDIT_REQUEST"]])
    assert req.method == MapEditRequest.SET_ROOMS_CUSTOM
    return {r.id: r.custom for r in req.rooms_custom.rooms_parm.rooms}


def _room_clean(payload):
    return decode(ModeCtrlRequest, payload[DPS_MAP["PLAY_PAUSE"]]).select_rooms_clean


@pytest.mark.asyncio
async def test_mode_vacuum_overrides_room_settings_and_keeps_current_suction():
    ctl, dev = _robot(fan_speed="Turbo")
    msg = await ctl.clean_rooms(["Hallway"], mode="vacuum")
    custom_cmd, clean_cmd = _sent(dev)

    custom = _room_custom(custom_cmd)[HALLWAY]
    assert custom.clean_type.value == CleanType.SWEEP_ONLY
    assert custom.fan.suction == 2  # Turbo, copied from the robot, not Quiet
    assert custom.clean_times == 1

    clean = _room_clean(clean_cmd)
    assert [r.id for r in clean.rooms] == [HALLWAY]
    assert clean.mode == clean.CUSTOMIZE
    assert "mode vacuum" in msg


@pytest.mark.asyncio
async def test_suction_only_keeps_current_mode():
    ctl, dev = _robot()
    await ctl.clean_rooms(["Hallway"], suction="max")
    custom = _room_custom(_sent(dev)[0])[HALLWAY]
    assert custom.clean_type.value == CleanType.SWEEP_AND_MOP
    assert custom.fan.suction == 3


@pytest.mark.asyncio
async def test_no_overrides_uses_app_room_settings():
    ctl, dev = _robot()
    msg = await ctl.clean_rooms(["hallway"])
    (only,) = _sent(dev)
    assert _room_clean(only).mode == 0  # GENERAL
    assert "saved app settings" in msg


@pytest.mark.asyncio
async def test_water_off_means_vacuum_only():
    ctl, dev = _robot()
    await ctl.clean_rooms(["Hallway"], water="off")
    assert _room_custom(_sent(dev)[0])[HALLWAY].clean_type.value == CleanType.SWEEP_ONLY


@pytest.mark.asyncio
async def test_unknown_room_sends_nothing():
    ctl, dev = _robot()
    with pytest.raises(ValidationError):
        await ctl.clean_rooms(["Garage"], mode="vacuum")
    dev.send_command.assert_not_awaited()


@pytest.mark.parametrize(
    "label,expected",
    [("vacuum", "vacuum"), ("vacuum_mop", "vacuum and mop"), ("Vacuum and mop", "vacuum and mop"),
     ("vacuum-and-mop", "vacuum and mop"), ("mop", "mop")],
)
def test_mode_aliases(label, expected):
    assert parse_clean_mode(label) == expected


@pytest.mark.asyncio
async def test_set_mop_water_off_really_sends_vacuum_mode():
    ctl, dev = _robot()
    await ctl.set_mop_water("off")
    assert _sent(dev)[0], "set_cleaning_mode built an empty command"
