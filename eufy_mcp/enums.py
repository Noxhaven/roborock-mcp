from __future__ import annotations

import re
from typing import Literal

SuctionLabel = Literal["quiet", "balanced", "turbo", "max"]
WaterLabel = Literal["off", "low", "mild", "medium", "high"]
MopRouteLabel = Literal["fast", "standard", "deep"]
CleanModeLabel = Literal["vacuum", "mop", "vacuum_and_mop"]

SUCTION_TO_EUFY = {
    "quiet": "Quiet",
    "balanced": "Standard",
    "turbo": "Turbo",
    "max": "Max",
}

WATER_TO_EUFY = {
    "off": None,
    "low": "low",
    "mild": "low",
    "medium": "medium",
    "high": "high",
}

INTENSITY_TO_EUFY = {
    "fast": "quick",
    "standard": "normal",
    "deep": "narrow",
}

MODE_TO_EUFY = {
    "vacuum": "vacuum",
    "mop": "mop",
    "vacuum_and_mop": "vacuum and mop",
}


class ValidationError(ValueError):
    pass


def validate_repeat(repeat: int) -> int:
    if repeat < 1 or repeat > 3:
        raise ValidationError("repeat must be between 1 and 3")
    return repeat


def parse_suction(label: str) -> str:
    key = label.strip().lower()
    if key not in SUCTION_TO_EUFY:
        raise ValidationError("suction must be one of: quiet, balanced, turbo, max")
    return SUCTION_TO_EUFY[key]


def parse_water(label: str) -> str | None:
    key = label.strip().lower()
    if key not in WATER_TO_EUFY:
        raise ValidationError("water must be one of: off, low, mild, medium, high")
    return WATER_TO_EUFY[key]


def parse_mop_route(label: str) -> str:
    key = label.strip().lower()
    if key not in INTENSITY_TO_EUFY:
        raise ValidationError("mop_route must be one of: fast, standard, deep")
    return INTENSITY_TO_EUFY[key]


CLEAN_MODE_ALIASES = {
    "vacuum": "vacuum",
    "vacuum_only": "vacuum",
    "sweep": "vacuum",
    "mop": "mop",
    "mop_only": "mop",
    "vacuum_and_mop": "vacuum_and_mop",
    "vacuum_mop": "vacuum_and_mop",
    "sweep_and_mop": "vacuum_and_mop",
}


def parse_clean_mode(label: str) -> str:
    norm = re.sub(r"[\s\-]+", "_", label.strip().lower())
    key = CLEAN_MODE_ALIASES.get(norm)
    if key is None:
        raise ValidationError("mode must be one of: vacuum, mop, vacuum_mop")
    return MODE_TO_EUFY[key]
