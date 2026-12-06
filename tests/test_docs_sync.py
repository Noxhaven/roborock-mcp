import re
from pathlib import Path

import pytest

from eufy_mcp.enums import (
    parse_clean_mode,
    parse_mop_route,
    parse_suction,
    parse_water,
    validate_repeat,
)
from eufy_mcp.server import mcp

README_PATH = Path(__file__).resolve().parents[1] / "README.md"


@pytest.mark.asyncio
async def test_readme_tool_list_matches_registered_mcp_tools():
    readme = README_PATH.read_text(encoding="utf-8")
    match = re.search(r"## MCP tools\s*\n\s*\n([^\n]+)", readme)
    assert match, "README.md must list MCP tools under '## MCP tools'"
    documented = set(re.findall(r"`([a-z_]+)`", match.group(1)))
    registered = {tool.name for tool in await mcp.list_tools()}
    assert documented == registered, (
        f"README.md tool list drifted from server.py: "
        f"only_in_readme={sorted(documented - registered)}, "
        f"only_in_server={sorted(registered - documented)}"
    )


@pytest.mark.asyncio
async def test_enum_setting_tools_expose_descriptions():
    tools = {tool.name: tool for tool in await mcp.list_tools()}
    for name in ("clean_rooms", "set_clean_mode", "set_suction", "set_mop_water", "set_mop_route"):
        desc = (tools[name].description or "").strip()
        assert desc, f"MCP tool {name!r} must have a docstring describing its valid inputs"


def test_readme_cleaning_room_enum_values_are_all_accepted():
    readme = README_PATH.read_text(encoding="utf-8")
    parsers = {
        "mode": parse_clean_mode,
        "suction": parse_suction,
        "water": parse_water,
        "mop_route": parse_mop_route,
    }
    for param, parser in parsers.items():
        match = re.search(rf"`{param}`:\s*([^.;\n]+)", readme)
        assert match, f"README.md missing documented values for `{param}`"
        values = re.findall(r"`([^`]+)`", match.group(1))
        assert values, f"No backticked values found for `{param}` in README.md"
        for value in values:
            parser(value)
    validate_repeat(1)
    validate_repeat(3)
