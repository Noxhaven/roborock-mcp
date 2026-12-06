from eufy_mcp.rooms import RoomMapping, resolve_room_names


def test_fuzzy_room_match():
    rooms = [RoomMapping(3, "Room A"), RoomMapping(4, "Room B")]
    ids, err = resolve_room_names(["room a", "room b"], rooms)
    assert err == []
    assert ids == [3, 4]


def test_fuzzy_match_is_case_and_whitespace_insensitive():
    rooms = [RoomMapping(1, "AB Room"), RoomMapping(2, "Zone X")]
    ids, err = resolve_room_names(["  ab  rom "], rooms)
    assert err == []
    assert ids == [1]


def test_ambiguous_fuzzy_match_reports_display_names():
    rooms = [RoomMapping(1, "Room A"), RoomMapping(2, "Room B")]
    ids, err = resolve_room_names(["rom"], rooms)
    assert ids == []
    assert len(err) == 1
    assert "ambiguous" in err[0]
    assert "Room A" in err[0] and "Room B" in err[0]


def test_duplicate_requested_rooms_are_deduplicated_in_order():
    rooms = [RoomMapping(3, "Room A"), RoomMapping(4, "Room B")]
    ids, err = resolve_room_names(["Room B", "room a", "ROOM B"], rooms)
    assert err == []
    assert ids == [4, 3]
