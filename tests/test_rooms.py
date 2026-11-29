from eufy_mcp.rooms import RoomMapping, resolve_room_names

def test_fuzzy_room_match():
    rooms = [RoomMapping(3, "Kitchen"), RoomMapping(4, "Living Room")]
    ids, err = resolve_room_names(["kitchen", "living room"], rooms)
    assert err == []
    assert ids == [3, 4]
