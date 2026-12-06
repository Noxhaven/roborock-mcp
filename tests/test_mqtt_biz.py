import json

from eufy_mcp.mqtt_device import MqttVacuumDevice
from eufy_mcp.vendor.robovac_mqtt.proto.cloud import stream_pb2
from eufy_mcp.vendor.robovac_mqtt.utils import encode_varint


def _biz_map_payload(rooms: dict[int, str]) -> bytes:
    backup = stream_pb2.MapBackup()
    backup.map.id = 6
    backup.map.info.width = 100
    backup.map.info.height = 100
    backup.map.info.resolution = 5
    pixels = bytes([1] * 10000)
    backup.map.pixels = pixels
    backup.map.pixel_size = len(pixels)
    for rid, name in rooms.items():
        room = backup.room_params.rooms.add()
        room.id = rid
        room.name = name
    raw = backup.SerializeToString()
    hex_data = (encode_varint(len(raw)) + raw).hex()
    return json.dumps({"payload": {"data": {"channel_id": 1, "data": hex_data}}}).encode()


def test_biz_map_stream_updates_rooms_without_crashing():
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    dev._handle_biz_sync(_biz_map_payload({7: "Room A", 3: "Room B"}))
    assert dev.state.rooms == [{"id": 3, "name": "Room B"}, {"id": 7, "name": "Room A"}]


def test_biz_small_or_malformed_payload_is_ignored():
    dev = MqttVacuumDevice({"deviceId": "X", "deviceModel": "T2351"}, {}, "udid")
    dev._handle_biz_sync(b"not-json")
    dev._handle_biz_sync(json.dumps({"payload": {"data": {"channel_id": 1, "data": "00"}}}).encode())
    assert dev.state.rooms == []
