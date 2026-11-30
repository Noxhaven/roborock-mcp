from __future__ import annotations

from typing import Any

from eufy_mcp.vendor.robovac_mqtt.const import ACCESSORY_MAX_LIFE, MODEL_ACCESSORY_MAX_LIFE
from eufy_mcp.vendor.robovac_mqtt.models import AccessoryState

EUFY_CLEAN_HA_ACCESSORY_MAX_LIFE = ACCESSORY_MAX_LIFE
EUFY_CLEAN_HA_MODEL_ACCESSORY_MAX_LIFE = MODEL_ACCESSORY_MAX_LIFE

CONSUMABLE_LIFE_HOURS_KEYS: dict[str, str] = {
    "main_brush": "main_brush_usage",
    "side_brush": "side_brush_usage",
    "filter": "filter_usage",
    "sensors": "sensor_usage",
    "mop": "mop_usage",
}


def life_hours_table(device_model: str) -> dict[str, int]:
    return EUFY_CLEAN_HA_MODEL_ACCESSORY_MAX_LIFE.get(
        device_model, EUFY_CLEAN_HA_ACCESSORY_MAX_LIFE
    )


def accessory_hours_used(accessories: AccessoryState, life_key: str) -> int:
    return int(getattr(accessories, life_key, 0) or 0)


def percent_life_left(hours_used: int, life_hours: int) -> int:
    if life_hours <= 0:
        return 0
    return max(0, round(100 - (hours_used / life_hours) * 100))


def build_consumables_report(
    accessories: AccessoryState,
    device_model: str,
) -> dict[str, dict[str, Any]]:
    table = life_hours_table(device_model)
    out: dict[str, dict[str, Any]] = {}
    for name, life_key in CONSUMABLE_LIFE_HOURS_KEYS.items():
        life_hours = table.get(life_key)
        if not life_hours:
            continue
        hours_used = accessory_hours_used(accessories, life_key)
        out[name] = {
            "hours_used": hours_used,
            "life_hours": life_hours,
            "percent_left": percent_life_left(hours_used, life_hours),
        }
    return out