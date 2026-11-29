from __future__ import annotations

import difflib
import re
from dataclasses import dataclass


def normalize_room_name(name: str) -> str:
    folded = name.casefold().strip()
    return re.sub(r"\s+", " ", folded)


@dataclass(frozen=True)
class RoomMapping:
    segment_id: int
    name: str


def build_room_index(rooms: list[RoomMapping]) -> dict[str, RoomMapping]:
    index: dict[str, RoomMapping] = {}
    for room in rooms:
        index[normalize_room_name(room.name)] = room
    return index


def resolve_room_names(
    requested: list[str],
    rooms: list[RoomMapping],
    *,
    cutoff: float = 0.55,
) -> tuple[list[int], list[str]]:
    """Map room names (fuzzy) to segment ids. Returns (segment_ids, errors)."""
    index = build_room_index(rooms)
    valid_names = sorted({room.name for room in rooms})
    segments: list[int] = []
    errors: list[str] = []

    for raw in requested:
        key = normalize_room_name(raw)
        if key in index:
            segments.append(index[key].segment_id)
            continue
        if not valid_names:
            errors.append(f"No rooms found on the robot map. Could not match {raw!r}.")
            continue
        matches = difflib.get_close_matches(raw, valid_names, n=3, cutoff=cutoff)
        if len(matches) == 1:
            segments.append(index[normalize_room_name(matches[0])].segment_id)
            continue
        if matches:
            errors.append(
                f"Room name {raw!r} is ambiguous. Did you mean one of: {', '.join(matches)}? "
                f"All valid names: {', '.join(valid_names)}"
            )
        else:
            errors.append(
                f"Room name {raw!r} not found. Valid names: {', '.join(valid_names)}"
            )

    return segments, errors