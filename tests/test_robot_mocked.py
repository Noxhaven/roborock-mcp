from unittest.mock import AsyncMock, MagicMock
import pytest
from eufy_mcp.robot import EufyController

@pytest.mark.asyncio
async def test_wash_mops():
    hub = MagicMock()
    dev = MagicMock()
    dev.build_device_command.return_value = {}
    dev.send_command = AsyncMock()
    hub.get_device = AsyncMock(return_value=dev)
    await EufyController(hub).wash_mops()
    dev.build_device_command.assert_called_with("go_selfcleaning")
