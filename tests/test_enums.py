import pytest
from types import SimpleNamespace

from roborock_mcp.enums import (
    ValidationError,
    mop_route_code_for_label,
    suction_code,
    validate_repeat,
    water_code_for_label,
)


def test_validate_repeat():
    assert validate_repeat(1) == 1
    with pytest.raises(ValidationError):
        validate_repeat(0)
    with pytest.raises(ValidationError):
        validate_repeat(4)


def test_suction_codes():
    assert suction_code("quiet") == 101
    assert suction_code("balanced") == 102
    assert suction_code("turbo") == 103
    assert suction_code("max") == 104


def _legacy_mop_features():
    return SimpleNamespace(
        is_water_slide_mode_supported=False,
        is_mop_shake_module_supported=False,
        is_custom_water_box_distance_supported=False,
        is_mop_shake_water_max_supported=False,
        is_smart_clean_mode_set_supported=False,
        is_customized_clean_supported=False,
        is_clean_route_setting_supported=True,
        is_none_pure_clean_mop_with_max_plus=False,
        is_clean_efficiency_supported=False,
        is_corner_clean_mode_supported=False,
        is_clean_route_deep_slow_plus_supported=False,
    )


def test_water_mapping_legacy_mop():
    assert water_code_for_label("off", _legacy_mop_features()) == 200
    assert water_code_for_label("medium", _legacy_mop_features()) in (202,)


def test_mop_route_standard(monkeypatch):
    features = _legacy_mop_features()
    from roborock.data.v1.v1_clean_modes import CleanRoutes

    monkeypatch.setattr(
        "roborock_mcp.enums.get_clean_routes",
        lambda f, region: [CleanRoutes.FAST, CleanRoutes.STANDARD, CleanRoutes.DEEP],
    )
    assert mop_route_code_for_label("standard", features) == 300