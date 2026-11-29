from __future__ import annotations

from typing import Literal

from roborock.data.v1.v1_clean_modes import CleanRoutes, VacuumModes, WaterModes
from roborock.device_features import DeviceFeatures
from roborock.data.v1.v1_clean_modes import (
    CleaningMode,
    get_clean_modes,
    get_clean_routes,
    get_water_modes,
)

SuctionLabel = Literal["quiet", "balanced", "turbo", "max"]
WaterLabel = Literal["off", "low", "mild", "medium", "high"]
MopRouteLabel = Literal["fast", "standard", "deep"]
CleanModeLabel = Literal["vacuum", "mop", "vacuum_and_mop"]

SUCTION_LABELS: tuple[SuctionLabel, ...] = ("quiet", "balanced", "turbo", "max")
WATER_LABELS: tuple[WaterLabel, ...] = ("off", "low", "mild", "medium", "high")
MOP_ROUTE_LABELS: tuple[MopRouteLabel, ...] = ("fast", "standard", "deep")
CLEAN_MODE_LABELS: tuple[CleanModeLabel, ...] = ("vacuum", "mop", "vacuum_and_mop")

_SUCTION_MAP: dict[SuctionLabel, VacuumModes] = {
    "quiet": VacuumModes.QUIET,
    "balanced": VacuumModes.BALANCED,
    "turbo": VacuumModes.TURBO,
    "max": VacuumModes.MAX,
}

_WATER_ALIASES: dict[WaterLabel, tuple[WaterModes, ...]] = {
    "off": (WaterModes.OFF,),
    "low": (WaterModes.LOW, WaterModes.PURE_WATER_FLOW_SMALL),
    "mild": (WaterModes.MILD, WaterModes.PURE_WATER_FLOW_GENTLE),
    "medium": (WaterModes.MEDIUM, WaterModes.STANDARD, WaterModes.PURE_WATER_FLOW_MIDDLE),
    "high": (WaterModes.HIGH, WaterModes.INTENSE, WaterModes.PURE_WATER_SUPER_BEGIN),
}

_MOP_ROUTE_MAP: dict[MopRouteLabel, CleanRoutes] = {
    "fast": CleanRoutes.FAST,
    "standard": CleanRoutes.STANDARD,
    "deep": CleanRoutes.DEEP,
}


class ValidationError(ValueError):
    pass


def validate_repeat(repeat: int) -> int:
    if repeat < 1 or repeat > 3:
        raise ValidationError("repeat must be between 1 and 3")
    return repeat


def parse_clean_mode_label(mode: str) -> CleaningMode:
    normalized = mode.strip().lower().replace("-", "_")
    if normalized == "vacuum_and_mop" or normalized == "vac_and_mop":
        return CleaningMode.VAC_AND_MOP
    if normalized == "vacuum":
        return CleaningMode.VACUUM
    if normalized == "mop":
        return CleaningMode.MOP
    raise ValidationError(f"mode must be one of: {', '.join(CLEAN_MODE_LABELS)}")


def suction_to_vacuum_mode(label: SuctionLabel, features: DeviceFeatures) -> VacuumModes:
    if label not in SUCTION_LABELS:
        raise ValidationError(f"suction must be one of: {', '.join(SUCTION_LABELS)}")
    target = _SUCTION_MAP[label]
    supported = get_clean_modes(features)
    if target not in supported:
        raise ValidationError(f"Suction level {label!r} is not supported on this model")
    return target


def water_to_water_mode(label: WaterLabel, features: DeviceFeatures) -> WaterModes:
    if label not in WATER_LABELS:
        raise ValidationError(f"water must be one of: {', '.join(WATER_LABELS)}")
    supported = get_water_modes(features)
    for candidate in _WATER_ALIASES[label]:
        if candidate in supported:
            return candidate
    raise ValidationError(f"Water level {label!r} is not supported on this model")


def mop_route_to_clean_route(label: MopRouteLabel, features: DeviceFeatures, region: str = "us") -> CleanRoutes:
    if label not in MOP_ROUTE_LABELS:
        raise ValidationError(f"mop_route must be one of: {', '.join(MOP_ROUTE_LABELS)}")
    target = _MOP_ROUTE_MAP[label]
    supported = get_clean_routes(features, region)
    if target not in supported:
        if label == "deep" and CleanRoutes.DEEP_PLUS in supported:
            return CleanRoutes.DEEP_PLUS
        raise ValidationError(f"Mop route {label!r} is not supported on this model")
    return target


def suction_code(label: SuctionLabel) -> int:
    return _SUCTION_MAP[label].code


def water_code_for_label(label: WaterLabel, features: DeviceFeatures) -> int:
    return water_to_water_mode(label, features).code


def mop_route_code_for_label(label: MopRouteLabel, features: DeviceFeatures, region: str = "us") -> int:
    return mop_route_to_clean_route(label, features, region).code