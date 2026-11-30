from eufy_mcp.consumables import build_consumables_report
from eufy_mcp.vendor.robovac_mqtt.models import AccessoryState


def test_t2351_consumables_hours_from_field_reading():
  """Live X10-style reading: 95 h on brushes/filter/sensors, 35 h mop (ACCESSORY_MAX_LIFE table)."""
  state = AccessoryState(
    main_brush_usage=95,
    side_brush_usage=95,
    filter_usage=95,
    sensor_usage=95,
    mop_usage=35,
  )
  report = build_consumables_report(state, "T2351")
  assert report["main_brush"] == {"hours_used": 95, "life_hours": 360, "percent_left": 74}
  assert report["side_brush"] == {"hours_used": 95, "life_hours": 180, "percent_left": 47}
  assert report["filter"] == {"hours_used": 95, "life_hours": 360, "percent_left": 74}
  assert report["sensors"] == {"hours_used": 95, "life_hours": 60, "percent_left": 0}
  assert report["mop"] == {"hours_used": 35, "life_hours": 180, "percent_left": 81}


def test_percent_never_negative_over_worn():
  report = build_consumables_report(
    AccessoryState(main_brush_usage=400),
    "T2351",
  )
  assert report["main_brush"]["percent_left"] == 0