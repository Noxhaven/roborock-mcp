from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from roborock_mcp.robot import NotSupportedError, RoborockController


@pytest.mark.asyncio
async def test_empty_dustbin_without_trait():
    stored = MagicMock()
    stored.email = "a@b.com"
    stored.user_data.region = "us"
    ctrl = RoborockController(stored)
    device = MagicMock()
    device.name = "Vac"
    device.v1_properties = MagicMock()
    device.v1_properties.dust_collection = None
    with patch.object(ctrl, "_pick_device", AsyncMock(return_value=device)):
        with pytest.raises(NotSupportedError):
            await ctrl.empty_dustbin()