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
    index = build_room_index(rooms)
    valid_names = sorted({room.name for room in rooms})
    normalized_keys = sorted(index)
    segments: list[int] = []
    seen_segments: set[int] = set()
    errors: list[str] = []

    def _add(segment_id: int) -> None:
        if segment_id not in seen_segments:
            seen_segments.add(segment_id)
            segments.append(segment_id)

    for raw in requested:
        key = normalize_room_name(raw)
        if key in index:
            _add(index[key].segment_id)
            continue
        if not valid_names:
            errors.append(
                f"No rooms on the robot map yet (wait for MQTT map data or run a clean in the app). "
                f"Could not match {raw!r}."
            )
            continue
        matched_keys = difflib.get_close_matches(key, normalized_keys, n=3, cutoff=cutoff)
        if len(matched_keys) == 1:
            _add(index[matched_keys[0]].segment_id)
            continue
        if matched_keys:
            display = [index[m].name for m in matched_keys]
            errors.append(
                f"Room name {raw!r} is ambiguous. Did you mean: {', '.join(display)}? "
                f"Valid names: {', '.join(valid_names)}"
            )
        else:
            errors.append(f"Room name {raw!r} not found. Valid names: {', '.join(valid_names)}")

    return segments, errors