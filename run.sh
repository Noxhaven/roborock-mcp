#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -z "${MCP_AUTH_TOKEN:-}" ]]; then
  echo "Set MCP_AUTH_TOKEN before running." >&2
  exit 1
fi
export MCP_TRANSPORT="${MCP_TRANSPORT:-http}"
export MCP_HOST="${MCP_HOST:-0.0.0.0}"
export MCP_PORT="${MCP_PORT:-8000}"
exec eufy-mcp serve --transport "$MCP_TRANSPORT"