from __future__ import annotations

import json
import os
import secrets
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_AUTH_FILE = Path.home() / ".config" / "eufy-mcp" / "auth.json"


class AuthError(Exception):
    pass


def auth_file_path() -> Path:
    raw = os.environ.get("EUFY_AUTH_FILE") or os.environ.get("ROBOROCK_AUTH_FILE")
    return Path(raw) if raw else DEFAULT_AUTH_FILE


def generate_openudid() -> str:
    return secrets.token_hex(16)


@dataclass
class StoredAuth:
    email: str
    openudid: str
    session: dict[str, Any]
    mqtt: dict[str, Any] | None
    password: str | None = None


def save_auth(
    email: str,
    *,
    openudid: str,
    session: dict[str, Any],
    mqtt: dict[str, Any] | None,
    password: str | None = None,
    path: Path | None = None,
) -> Path:
    target = path or auth_file_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = {
        "email": email,
        "openudid": openudid,
        "session": session,
        "mqtt": mqtt,
    }
    if password:
        payload["password"] = password
    serialized = json.dumps(payload, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return target


def load_auth(path: Path | None = None) -> StoredAuth:
    target = path or auth_file_path()
    if not target.is_file():
        raise AuthError(
            f"No saved Eufy login at {target}. "
            "Run: eufy-mcp auth login --email YOU@example.com"
        )
    try:
        payload: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuthError(f"Auth file is not valid JSON: {target}") from exc
    email = payload.get("email")
    openudid = payload.get("openudid")
    session = payload.get("session")
    if not email or not openudid or not isinstance(session, dict):
        raise AuthError(f"Auth file is missing email, openudid, or session: {target}")
    mqtt = payload.get("mqtt")
    return StoredAuth(
        email=str(email),
        openudid=str(openudid),
        session=session,
        mqtt=mqtt if isinstance(mqtt, dict) else None,
        password=payload.get("password"),
    )