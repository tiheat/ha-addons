#!/bin/sh
# Starts the bundled Postgres and runs the LiteLLM proxy (API + admin UI on
# port 4000). On stop, LiteLLM goes down first and Postgres last, so no write
# is cut in half.
set -e

OPTIONS=/data/options.json
PGDATA=/data/postgres
PG_USER=65532:65532
PG_MAJOR=17

option() {
  python -c 'import json,sys; v=json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if v is None else v)' "$OPTIONS" "$1"
}

export_if_set() {
  value=$(option "$2")
  if [ -n "$value" ]; then
    export "$1=$value"
  fi
}

new_key() {
  python -c 'import secrets; print("sk-" + secrets.token_hex(32))'
}

# --- Keys -------------------------------------------------------------------
# The salt key encrypts provider credentials saved in the database; it is
# generated once and must never change, or those credentials become unreadable.
if [ ! -s /data/salt_key ]; then
  new_key > /data/salt_key
fi
LITELLM_SALT_KEY=$(cat /data/salt_key)

LITELLM_MASTER_KEY=$(option master_key)
case "$LITELLM_MASTER_KEY" in
  ""|sk-*) ;;
  *) echo "[litellm] master_key must start with sk-" >&2; exit 1 ;;
esac
if [ -z "$LITELLM_MASTER_KEY" ]; then
  if [ ! -s /data/master_key ]; then
    new_key > /data/master_key
    echo "[litellm] generated master key: $(cat /data/master_key)"
    echo "[litellm] (saved in the add-on; set master_key in the options to choose your own)"
  fi
  LITELLM_MASTER_KEY=$(cat /data/master_key)
fi
export LITELLM_SALT_KEY LITELLM_MASTER_KEY

export_if_set UI_USERNAME ui_username
export_if_set UI_PASSWORD ui_password

# --- SSO (OpenID Connect) -----------------------------------------------------
# Endpoint paths follow Authelia's (/api/oidc/...); PKCE is always on.
PUBLIC_URL=$(option public_url)
SSO_ISSUER=$(option sso_issuer)
SSO_CLIENT_ID=$(option sso_client_id)
if [ -n "$SSO_CLIENT_ID" ]; then
  if [ -z "$PUBLIC_URL" ] || [ -z "$SSO_ISSUER" ] || [ -z "$(option sso_client_secret)" ]; then
    echo "[litellm] SSO needs public_url, sso_issuer and sso_client_secret" >&2
    exit 1
  fi
  SSO_ISSUER=${SSO_ISSUER%/}
  export PROXY_BASE_URL=${PUBLIC_URL%/}
  export GENERIC_CLIENT_ID="$SSO_CLIENT_ID"
  export GENERIC_CLIENT_SECRET="$(option sso_client_secret)"
  export GENERIC_AUTHORIZATION_ENDPOINT="$SSO_ISSUER/api/oidc/authorization"
  export GENERIC_TOKEN_ENDPOINT="$SSO_ISSUER/api/oidc/token"
  export GENERIC_USERINFO_ENDPOINT="$SSO_ISSUER/api/oidc/userinfo"
  export GENERIC_SCOPE="openid email profile groups"
  export GENERIC_CLIENT_USE_PKCE=true
  echo "[litellm] SSO on: $SSO_ISSUER (client $SSO_CLIENT_ID), callback $PROXY_BASE_URL/sso/callback"
elif [ -n "$PUBLIC_URL" ]; then
  export PROXY_BASE_URL=${PUBLIC_URL%/}
fi

# --- MCP OAuth -----------------------------------------------------------------
# Web clients on other hosts (e.g. OpenChamber) that may receive the OAuth
# redirect of an MCP server; LiteLLM reads the list only from the environment.
MCP_TRUSTED_REDIRECT_ORIGINS=$(python -c 'import json,sys; print(",".join(o.strip() for o in json.load(open(sys.argv[1])).get("mcp_trusted_redirect_origins") or [] if o.strip()))' "$OPTIONS")
if [ -n "$MCP_TRUSTED_REDIRECT_ORIGINS" ]; then
  export MCP_TRUSTED_REDIRECT_ORIGINS
  echo "[litellm] MCP OAuth redirect origins: $MCP_TRUSTED_REDIRECT_ORIGINS"
fi

# stdio MCP servers (e.g. the bundled play-console-mcp) only start when the
# proxy process has this flag; LiteLLM ignores it in config.yaml or the database.
if [ "$(option mcp_stdio)" = "True" ]; then
  export LITELLM_ENABLE_MCP_STDIO=true
  # LiteLLM only runs allowlisted stdio commands (npx, uvx, python...), matched
  # by basename; add the binaries bundled in the image.
  export LITELLM_MCP_STDIO_EXTRA_COMMANDS="play-console-mcp${LITELLM_MCP_STDIO_EXTRA_COMMANDS:+,$LITELLM_MCP_STDIO_EXTRA_COMMANDS}"
  echo "[litellm] stdio MCP servers enabled"
fi

# --- GitHub Copilot -------------------------------------------------------------
# LiteLLM saves the device-code login under $HOME, which is lost whenever the
# container is recreated (every add-on update); keep it in the add-on volume.
export GITHUB_COPILOT_TOKEN_DIR=/data/github_copilot
mkdir -p "$GITHUB_COPILOT_TOKEN_DIR"
chmod 700 "$GITHUB_COPILOT_TOKEN_DIR"

# --- Postgres -----------------------------------------------------------------
if [ -s "$PGDATA/PG_VERSION" ] && [ "$(cat "$PGDATA/PG_VERSION")" != "$PG_MAJOR" ]; then
  echo "[litellm] database in $PGDATA is Postgres $(cat "$PGDATA/PG_VERSION"), this image runs $PG_MAJOR; see DOCS.md" >&2
  exit 1
fi
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  echo "[litellm] creating database in $PGDATA"
  mkdir -p "$PGDATA"
  chown "$PG_USER" "$PGDATA"
  su-exec "$PG_USER" initdb -D "$PGDATA" -U litellm --auth=trust --encoding=UTF8 >/dev/null
fi
# A restore from backup can bring the files back with another owner.
chown -R "$PG_USER" "$PGDATA"
chmod 700 "$PGDATA"

su-exec "$PG_USER" postgres -D "$PGDATA" \
  -c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp &
PG_PID=$!

until pg_isready -q -h 127.0.0.1 -U litellm; do
  if ! kill -0 "$PG_PID" 2>/dev/null; then
    echo "[litellm] Postgres failed to start" >&2
    exit 1
  fi
  sleep 1
done
if ! psql -h 127.0.0.1 -U litellm -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'litellm'" | grep -q 1; then
  createdb -h 127.0.0.1 -U litellm litellm
fi
export DATABASE_URL=postgresql://litellm@127.0.0.1:5432/litellm

# --- LiteLLM ------------------------------------------------------------------
/app/docker-entrypoint.sh --config /litellm.yaml --port 4000 &
LITELLM_PID=$!

stop() {
  kill -TERM "$LITELLM_PID" 2>/dev/null || true
  wait "$LITELLM_PID" 2>/dev/null || true
  # SIGINT = Postgres "fast" shutdown: ends sessions and writes a checkpoint.
  kill -INT "$PG_PID" 2>/dev/null || true
  wait "$PG_PID" 2>/dev/null || true
  exit "${1:-0}"
}
trap stop TERM INT

# If either process dies on its own, take the other one down too, so the
# Supervisor watchdog restarts the add-on.
while kill -0 "$LITELLM_PID" 2>/dev/null && kill -0 "$PG_PID" 2>/dev/null; do
  sleep 5 &
  wait $! || true
done
echo "[litellm] a process exited unexpectedly, stopping" >&2
stop 1
