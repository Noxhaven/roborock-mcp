import pytest
from eufy_mcp.enums import (
    CANONICAL_MODES,
    CANONICAL_MOP_ROUTES,
    CANONICAL_SUCTIONS,
    CANONICAL_WATERS,
    ValidationError,
    parse_clean_mode,
    parse_mop_route,
    parse_suction,
    parse_water,
    validate_repeat,
)

def test_suction_maps_balanced_to_standard():
    assert parse_suction("balanced") == "Standard"

def test_repeat_bounds():
    validate_repeat(2)
    with pytest.raises(ValidationError):
        validate_repeat(4)


@pytest.mark.parametrize("bad", [True, False, 0, -1, 4])
def test_repeat_rejects_booleans_and_out_of_range(bad):
    with pytest.raises(ValidationError):
        validate_repeat(bad)


@pytest.mark.parametrize(
    "parser,canonical",
    [
        (parse_clean_mode, CANONICAL_MODES),
        (parse_suction, CANONICAL_SUCTIONS),
        (parse_water, CANONICAL_WATERS),
        (parse_mop_route, CANONICAL_MOP_ROUTES),
    ],
)
def test_canonical_values_parse_and_appear_in_error(parser, canonical):
    for value in canonical:
        parser(value)
    with pytest.raises(ValidationError) as exc_info:
        parser("invalid-value")
    for value in canonical:
        assert value in str(exc_info.value)
