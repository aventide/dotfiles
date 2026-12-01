#!/bin/sh
# Launches the TickTick MCP server for Claude Code. Credentials come from the
# Bitwarden item "TickTick API" via rbw, so nothing secret is stored on disk:
#   username            = TickTick Client ID
#   password            = TickTick Client Secret
#   custom field access_token = OAuth access token (expires every 180 days)
set -eu

item="${TICKTICK_RBW_ITEM:-TickTick API}"
package="@alexarevalo.ai/mcp-server-ticktick@1.2.0"

fail() {
  echo "ticktick-mcp: $*" >&2
  exit 1
}

command -v rbw >/dev/null 2>&1 || fail "rbw is not installed"
command -v npx >/dev/null 2>&1 || fail "npx (Node.js) is not installed"

read_field() {
  rbw get ${1:+--field "$1"} "$item" 2>/dev/null ||
    fail "could not read ${1:-password} of Bitwarden item '$item'; run 'rbw unlock' and check the item"
}

TICKTICK_CLIENT_ID=$(read_field username)
TICKTICK_CLIENT_SECRET=$(read_field "")
TICKTICK_ACCESS_TOKEN=$(read_field access_token)
export TICKTICK_CLIENT_ID TICKTICK_CLIENT_SECRET TICKTICK_ACCESS_TOKEN

exec npx -y "$package"
