from roborock_mcp.rooms import RoomMapping, normalize_room_name, resolve_room_names


def test_normalize_room_name():
    assert normalize_room_name("  Kitchen ") == "kitchen"


def test_exact_and_fuzzy_match():
    rooms = [
        RoomMapping(1, "Kitchen"),
        RoomMapping(2, "Living Room"),
        RoomMapping(3, "Bedroom"),
    ]
    ids, errors = resolve_room_names(["kitchen", "livng room"], rooms)
    assert errors == []
    assert ids == [1, 2]


def test_unknown_room_lists_valid_names():
    rooms = [RoomMapping(1, "Kitchen")]
    ids, errors = resolve_room_names(["garage"], rooms)
    assert ids == []
    assert len(errors) == 1
    assert "Kitchen" in errors[0]