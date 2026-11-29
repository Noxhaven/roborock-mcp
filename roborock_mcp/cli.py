from __future__ import annotations

import asyncio
import os
import sys

import click

from roborock.web_api import RoborockApiClient

from roborock_mcp.auth_store import auth_file_path, save_auth


def _read_code_from_env_or_stdin(explicit: str | None) -> str:
    if explicit:
        return explicit.strip()
    env_code = os.environ.get("ROBOROCK_LOGIN_CODE")
    if env_code:
        return env_code.strip()
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    raise click.ClickException(
        "No login code provided. Pass --code, set ROBOROCK_LOGIN_CODE, or pipe the code to stdin."
    )


@click.group()
def main() -> None:
    """Roborock MCP — sign in and run the vacuum control server."""


@main.group()
def auth() -> None:
    """Log in to your Roborock cloud account (email verification code)."""


@auth.command("request-code")
@click.option("--email", required=True, help="Roborock app account email")
def request_code(email: str) -> None:
    """Ask Roborock to email you a login code."""

    async def _run() -> None:
        client = RoborockApiClient(username=email)
        try:
            await client.request_code_v4()
        except Exception:
            await client.request_code()
        click.echo(f"Roborock sent a login code to {email}.")

    asyncio.run(_run())


@auth.command("login")
@click.option("--email", required=True, help="Same email used for request-code")
@click.option("--code", default=None, help="Verification code from email (omit to use env or stdin)")
def login(email: str, code: str | None) -> None:
    """Save your session after entering the email code."""

    async def _run() -> None:
        login_code = _read_code_from_env_or_stdin(code)
        client = RoborockApiClient(username=email)
        try:
            user_data = await client.code_login_v4(login_code)
        except Exception:
            user_data = await client.code_login(login_code)
        path = save_auth(email, user_data)
        click.echo(f"Saved Roborock login to {path} (mode 600). Set ROBOROCK_AUTH_FILE to override.")

    asyncio.run(_run())


@main.command("serve")
@click.option("--transport", type=click.Choice(["stdio", "http"]), default=None, help="MCP transport")
def serve(transport: str | None) -> None:
    """Run the MCP server (stdio or streamable HTTP)."""
    chosen = transport or os.environ.get("MCP_TRANSPORT", "http")
    if chosen == "stdio":
        from roborock_mcp.server import main_stdio

        main_stdio()
    else:
        from roborock_mcp.server import main_http

        main_http()


if __name__ == "__main__":
    main()