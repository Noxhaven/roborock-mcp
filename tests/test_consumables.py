from eufy_mcp.consumables import build_consumables_report
from eufy_mcp.vendor.robovac_mqtt.models import AccessoryState


def test_t2351_consumables_hours_and_percent_left():
  """Made-up usage: 40 h on brushes/filter/sensors, 30 h mop (ACCESSORY_MAX_LIFE table)."""
  state = AccessoryState(
    main_brush_usage=40,
    side_brush_usage=40,
    filter_usage=40,
    sensor_usage=40,
    mop_usage=30,
  )
  report = build_consumables_report(state, "T2351")
  assert report["main_brush"] == {"hours_used": 40, "life_hours": 360, "percent_left": 89}
  assert report["side_brush"] == {"hours_used": 40, "life_hours": 180, "percent_left": 78}
  assert report["filter"] == {"hours_used": 40, "life_hours": 360, "percent_left": 89}
  assert report["sensors"] == {"hours_used": 40, "life_hours": 60, "percent_left": 33}
  assert report["mop"] == {"hours_used": 30, "life_hours": 180, "percent_left": 83}


def test_percent_never_negative_over_worn():
  report = build_consumables_report(
    AccessoryState(main_brush_usage=400),
    "T2351",
  )
  assert report["main_brush"]["percent_left"] == 0
