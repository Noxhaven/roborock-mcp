import json
import stat
from pathlib import Path

import pytest

from roborock.data import RRiot, Reference, UserData

from roborock_mcp.auth_store import AuthError, load_auth, save_auth


def _sample_user() -> UserData:
    return UserData(
        rriot=RRiot(u="u", s="s", h="h", k="k", r=Reference(r="r", a="https://example.com", m="m", l="l")),
        uid=1,
        token="tok",
        region="us",
    )


def test_save_and_load_roundtrip(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ROBOROCK_AUTH_FILE", str(tmp_path / "auth.json"))
    save_auth("user@test.com", _sample_user())
    path = tmp_path / "auth.json"
    assert path.exists()
    assert (path.stat().st_mode & 0o777) == 0o600
    loaded = load_auth()
    assert loaded.email == "user@test.com"
    assert loaded.user_data.token == "tok"


def test_load_missing_file(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ROBOROCK_AUTH_FILE", str(tmp_path / "missing.json"))
    with pytest.raises(AuthError):
        load_auth()


def test_load_invalid_json(tmp_path: Path, monkeypatch):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setenv("ROBOROCK_AUTH_FILE", str(path))
    with pytest.raises(AuthError):
        load_auth()