# roborock-mcp

Control your Roborock vacuum from an AI chat client via MCP. Uses the official Roborock cloud account (email login code) and the [python-roborock](https://github.com/Python-roborock/python-roborock) library.

## Requirements

- Python **3.11+** (3.12 recommended)
- A Roborock account (same email as the mobile app)
- For HTTP mode: a secret `MCP_AUTH_TOKEN` (any long random string)

## Install (Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

Or with Docker: `docker build -t roborock-mcp .`

## Sign in (once per machine)

No secrets go in this repo. Login is stored in a local file (default `~/.config/roborock-mcp/auth.json`, mode `600`).

```bash
roborock-mcp auth request-code --email you@example.com
# Code from email — avoid shell history:
export ROBOROCK_LOGIN_CODE=123456
roborock-mcp auth login --email you@example.com
# Or: echo 123456 | roborock-mcp auth login --email you@example.com
```

Override the path: `export ROBOROCK_AUTH_FILE=/path/to/auth.json`

## Run the server

**Streamable HTTP** (for remote access / Cloudflare tunnel):

```bash
export MCP_AUTH_TOKEN='your-long-random-secret'
export MCP_PORT=8000
./run.sh
# or: roborock-mcp serve --transport http
```

MCP URL: `http://HOST:8000/mcp` with header `Authorization: Bearer YOUR_TOKEN`.

**Stdio** (local editor):

```bash
roborock-mcp serve --transport stdio
```

## Add to a chat client

Point the client at the HTTP MCP endpoint and send the bearer token. Example for a host on your LAN or a tunnel:

- URL: `https://your-tunnel.example.com/mcp`
- Auth: Bearer token = `MCP_AUTH_TOKEN`

## Always-on (systemd example)

```ini
[Unit]
Description=Roborock MCP
After=network-online.target

[Service]
Type=simple
User=roborock
WorkingDirectory=/opt/roborock-mcp
Environment=MCP_AUTH_TOKEN=change-me
Environment=ROBOROCK_AUTH_FILE=/home/roborock/.config/roborock-mcp/auth.json
ExecStart=/opt/roborock-mcp/.venv/bin/roborock-mcp serve --transport http
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Expose securely with [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/do-more-with-tunnels/trycloudflare/) (`cloudflared tunnel --url http://127.0.0.1:8000`) or a named tunnel to the same port.

## MCP tools

Status & map: `get_status`, `list_devices`, `list_rooms`, `get_consumables`

Cleaning: `start`, `stop`, `pause`, `resume`, `return_to_dock`, `clean_rooms`, `spot_clean`

Settings: `set_clean_mode`, `set_suction`, `set_mop_water`, `set_mop_route`

Dock: `empty_dustbin`, `wash_mops` (when the hardware supports them)

Unsupported features return a clear message instead of crashing.

Optional: `ROBOROCK_DEVICE_ID` to target one vacuum if you have several.

## Tests

```bash
pytest
```