from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from roborock.data import UserData

DEFAULT_AUTH_FILE = Path.home() / ".config" / "roborock-mcp" / "auth.json"


class AuthError(Exception):
    pass


def auth_file_path() -> Path:
    raw = os.environ.get("ROBOROCK_AUTH_FILE")
    return Path(raw) if raw else DEFAULT_AUTH_FILE


@dataclass
class StoredAuth:
    email: str
    user_data: UserData
    base_url: str | None = None


def save_auth(email: str, user_data: UserData, *, base_url: str | None = None, path: Path | None = None) -> Path:
    target = path or auth_file_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = {
        "email": email,
        "user_data": user_data.as_dict(),
        "base_url": base_url,
    }
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    target.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return target


def load_auth(path: Path | None = None) -> StoredAuth:
    target = path or auth_file_path()
    if not target.is_file():
        raise AuthError(
            f"No saved Roborock login at {target}. "
            "Run `roborock-mcp auth request-code --email YOU@example.com` then `roborock-mcp auth login`."
        )
    try:
        payload: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuthError(f"Auth file is not valid JSON: {target}") from exc
    email = payload.get("email")
    user_blob = payload.get("user_data")
    if not email or not isinstance(user_blob, dict):
        raise AuthError(f"Auth file is missing email or user_data: {target}")
    try:
        user_data = UserData.from_dict(user_blob)
    except Exception as exc:
        raise AuthError(f"Could not read user data from {target}") from exc
    base_url = payload.get("base_url")
    return StoredAuth(email=str(email), user_data=user_data, base_url=base_url if base_url else None)