from __future__ import annotations

import asyncio
import getpass
import os
import sys

import click

from eufy_mcp.auth_store import auth_file_path, generate_openudid
from eufy_mcp.hub import EufyHub


def _read_password(explicit: str | None) -> str:
    if explicit:
        return explicit
    env = os.environ.get("EUFY_PASSWORD")
    if env:
        return env
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    return getpass.getpass("Eufy account password: ")


@click.group()
def main() -> None:
    """Eufy Clean MCP — control X10 Pro Omni and other MQTT Eufy vacuums."""


@main.group()
def auth() -> None:
    """Sign in with your Eufy Clean app email and password."""


@auth.command("login")
@click.option("--email", required=True, help="Eufy Clean app account email")
@click.option("--password", default=None, help="Password (omit: use EUFY_PASSWORD or stdin)")
@click.option("--openudid", default=None, help="Fixed device id (optional; random if omitted)")
def login(email: str, password: str | None, openudid: str | None) -> None:
    """Log in and save the cloud MQTT session locally (chmod 600)."""

    async def _run() -> None:
        pw = _read_password(password)
        ouid = openudid or generate_openudid()
        path = await EufyHub.login_and_save(email, pw, openudid=ouid)
        click.echo(f"Saved Eufy session to {path}")
        click.echo(f"Set EUFY_AUTH_FILE to override the default {auth_file_path()}")

    asyncio.run(_run())


@main.command("serve")
@click.option("--transport", type=click.Choice(["stdio", "http"]), default=None)
def serve(transport: str | None) -> None:
    chosen = transport or os.environ.get("MCP_TRANSPORT", "http")
    if chosen == "stdio":
        from eufy_mcp.server import main_stdio

        main_stdio()
    else:
        from eufy_mcp.server import main_http

        main_http()


if __name__ == "__main__":
    main()