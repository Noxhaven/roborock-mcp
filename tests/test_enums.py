import pytest
from eufy_mcp.enums import ValidationError, parse_suction, validate_repeat

def test_suction_maps_balanced_to_standard():
    assert parse_suction("balanced") == "Standard"

def test_repeat_bounds():
    validate_repeat(2)
    with pytest.raises(ValidationError):
        validate_repeat(4)
