import stat
from types import SimpleNamespace

import pytest

from eufy_mcp.auth_store import generate_openudid, load_auth, save_auth
from eufy_mcp.hub import EufyHub


def test_auth_roundtrip_and_mode_600(tmp_path, monkeypatch):
    auth_file = tmp_path / "auth.json"
    monkeypatch.setenv("EUFY_AUTH_FILE", str(auth_file))
    save_auth("a@b.com", openudid="abcd" * 8, session={"t": "1"}, mqtt={"user_id": "1"}, password="x")
    assert load_auth().email == "a@b.com"
    assert stat.S_IMODE(auth_file.stat().st_mode) == 0o600


def test_generate_openudid_is_32_hex_chars():
    first = generate_openudid()
    second = generate_openudid()
    assert len(first) == 32
    int(first, 16)
    assert first != second


@pytest.mark.asyncio
async def test_hub_login_and_save_reuses_generate_openudid(tmp_path, monkeypatch):
    monkeypatch.setenv("EUFY_AUTH_FILE", str(tmp_path / "auth.json"))
    monkeypatch.setattr("eufy_mcp.hub.generate_openudid", lambda: "f" * 32)

    class FakeLogin:
        def __init__(self, email, password, openudid, websession=None):
            self.openudid = openudid
            self.mqtt_credentials = {"user_id": "1"}
            self.eufyApi = SimpleNamespace(session={"t": "1"})

        async def init(self):
            pass

    monkeypatch.setattr("eufy_mcp.hub.EufyLogin", FakeLogin)
    await EufyHub.login_and_save("a@b.com", "pw")
    assert load_auth().openudid == "f" * 32
