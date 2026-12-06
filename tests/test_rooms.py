from eufy_mcp.rooms import RoomMapping, resolve_room_names

def test_fuzzy_room_match():
    rooms = [RoomMapping(3, "Room A"), RoomMapping(4, "Room B")]
    ids, err = resolve_room_names(["room a", "room b"], rooms)
    assert err == []
    assert ids == [3, 4]
