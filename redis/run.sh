#!/bin/sh
# Writes redis.conf from the add-on options and hands over to the image's
# entrypoint, which drops to the redis user and loads the bundled modules
# (search, JSON, bloom, timeseries).
set -e

OPTIONS=/data/options.json
DATA_DIR=/data/redis
CONF_DIR=/tmp/redis
CONF=$CONF_DIR/redis.conf

# Missing (optional) options print as an empty string; `//` would also blank
# out a false boolean.
option() {
  jq -r --arg k "$1" '.[$k] | if . == null then "" else tostring end' "$OPTIONS"
}

PASSWORD=$(option password)
if [ -z "$PASSWORD" ]; then
  if [ ! -s /data/password ]; then
    (umask 077; tr -dc 'A-Za-z0-9' </dev/urandom | head -c 40 >/data/password)
    echo "[redis] generated password: $(cat /data/password)"
    echo "[redis] (saved in the add-on; set password in the options to choose your own)"
  fi
  PASSWORD=$(cat /data/password)
fi
case "$PASSWORD" in
  *[[:space:]\"\\]*) echo "[redis] password cannot contain spaces, quotes or backslashes" >&2; exit 1 ;;
esac

mkdir -p "$DATA_DIR" "$CONF_DIR"

if [ "$(option persistence)" = "true" ]; then
  PERSISTENCE="appendonly yes
appendfsync everysec
save 3600 1 300 100 60 10000"
else
  PERSISTENCE="appendonly no
save \"\""
  # Left over from when persistence was on; Redis would load it on start.
  rm -rf "${DATA_DIR:?}"/*
fi

# The image's entrypoint only fixes permissions when the data dir holds nothing
# but Redis files, so the config lives outside /data and both are handed to
# the redis user here.
cat >"$CONF" <<CONF
bind * -::*
port 6379
protected-mode yes
requirepass "$PASSWORD"
dir $DATA_DIR
maxmemory $(option maxmemory)
maxmemory-policy $(option maxmemory_policy)
$PERSISTENCE
CONF
chown -R redis:redis "$DATA_DIR" "$CONF_DIR"
chmod 700 "$DATA_DIR" "$CONF_DIR"
chmod 600 "$CONF"

echo "[redis] maxmemory $(option maxmemory) ($(option maxmemory_policy)), persistence $(option persistence)"
exec docker-entrypoint.sh redis-server "$CONF"
