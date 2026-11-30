# eufy-mcp

Control your **eufy Clean** robot (e.g. **X10 Pro Omni T2351**) from an AI chat client via MCP. Uses cloud **MQTT + protobuf** (the same stack as the [jeppesens/eufy-clean](https://github.com/jeppesens/eufy-clean) Home Assistant integration, vendored at a pinned commit). Works from a **remote Linux server** without home LAN access.

## Requirements

- Python **3.11+**
- Eufy Clean app account (email + password)
- `MCP_AUTH_TOKEN` for HTTP mode

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

Docker: `docker build -t eufy-mcp .`

## Sign in

```bash
export EUFY_PASSWORD='your-eufy-clean-password'
eufy-mcp auth login --email you@example.com
# or: echo "$EUFY_PASSWORD" | eufy-mcp auth login --email you@example.com
```

Session file default: `~/.config/eufy-mcp/auth.json` (mode `600`). Override: `EUFY_AUTH_FILE`.

The saved file includes the MQTT certificate bundle and session; password is stored for automatic re-login on expiry (same file permissions). You can omit storing password by clearing that field and setting `EUFY_PASSWORD` in the server environment instead.

## Run

```bash
export MCP_AUTH_TOKEN='long-random-secret'
./run.sh
```

MCP URL: `http://HOST:8000/mcp` with header `Authorization: Bearer YOUR_TOKEN`.

Stdio: `eufy-mcp serve --transport stdio`

## MCP tools

`get_status`, `list_devices`, `list_rooms`, `get_consumables`, `start`, `stop`, `pause`, `resume`, `return_to_dock`, `clean_rooms`, `set_clean_mode`, `set_suction`, `set_mop_water`, `set_mop_route`, `spot_clean`, `empty_dustbin`, `wash_mops`

Suction **balanced** maps to eufy **Standard**. Unsupported features return a plain message.

### Cleaning rooms

```bash
./call.sh clean_rooms '{"room_names":["Hallway"]}'                    # use the room's app settings
./call.sh clean_rooms '{"room_names":["Hallway"],"mode":"vacuum"}'    # vacuum only, no mopping
./call.sh clean_rooms '{"room_names":["Hallway","Kitchen"],"mode":"vacuum_mop","suction":"turbo","water":"medium","repeat":2}'
```

- `room_names` (alias `rooms`): names from `list_rooms`, fuzzy matched.
- `mode`: `vacuum` | `mop` | `vacuum_mop`; `suction`: `quiet` | `balanced` | `turbo` | `max`;
  `water`: `off` | `low` | `medium` | `high`; `mop_route`: `fast` | `standard` | `deep`; `repeat`: 1–3.
- The X10 always uses each room's own settings for a room clean, so `set_clean_mode` / `set_suction`
  do not change room cleans. Pass `mode` / `suction` to `clean_rooms` instead. Any override is sent as a
  full per-room setting (unset fields copy the robot's current defaults) and is saved as that room's
  setting in the eufy app.

Optional: `EUFY_DEVICE_ID` if you have multiple robots.

## Vendored library

Protocol code from `jeppesens/eufy-clean` commit in `eufy_mcp/vendor/robovac_mqtt/VENDOR_COMMIT.txt`.

## Tests

```bash
pytest
```