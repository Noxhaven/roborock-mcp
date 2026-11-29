from eufy_mcp.auth_store import load_auth, save_auth

def test_auth_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("EUFY_AUTH_FILE", str(tmp_path / "auth.json"))
    save_auth("a@b.com", openudid="abcd"*8, session={"t":"1"}, mqtt={"user_id":"1"}, password="x")
    assert load_auth().email == "a@b.com"
