#!/bin/bash
# Prepares the persistent home/workspace, writes the managed OpenCode config
# for the selected mode and hands over to supervise.sh, which keeps
# `openchamber serve` (with its bundled OpenCode server) running.
#
# Controlled mode: everything runs as the unprivileged `openchamber` user
# (uid 1000) with a clean environment (no SUPERVISOR_TOKEN). /homeassistant,
# /addon_configs and /share are root-owned, so it can read but not write
# them. The managed OpenCode policies in /etc/opencode are a second layer:
# they cover OpenCode's own file tools, not what a shell command does.
# Free mode: runs as root with the Supervisor token.
set -euo pipefail

OPTIONS=/data/options.json
opt() { jq -r --arg k "$1" '.[$k] // empty' "$OPTIONS"; }
log() { echo "[openchamber] $*"; }

# jq comes from mise; the environment of the build isn't active here yet.
eval "$(mise env -s bash -C /)"

CONTROLLED=$(opt controlled_mode)
MEDIA_ACCESS=$(opt media_access)
UI_PASSWORD=$(opt ui_password)
TRUSTED_PROXIES=$(opt trusted_proxies)
PUBLIC_URL=$(opt public_url)

HOME_DIR=/data/home
WORKSPACE=/data/workspace
SYSTEM_DIR=/etc/opencode
JWT_FILE=/data/opencode_jwt_secret

if [ -z "$UI_PASSWORD" ]; then
  log "ui_password is empty: set it in the add-on configuration and restart."
  exec sleep infinity
fi

mkdir -p "$HOME_DIR/.config/opencode" "$WORKSPACE"

# Signs the UI sign-in tokens; kept so sign-ins survive restarts.
if [ ! -s "$JWT_FILE" ]; then
  (umask 077 && head -c 48 /dev/urandom | base64 | tr -d '\n' >"$JWT_FILE")
fi
chmod 600 "$JWT_FILE"

# User config, written once: Claude Code (claude.ai login) as the default
# model and as web search. Afterwards it belongs to the user (Settings).
USER_CONFIG="$HOME_DIR/.config/opencode/opencode.json"
if [ ! -e "$USER_CONFIG" ] && [ ! -e "${USER_CONFIG}c" ]; then
  cat >"$USER_CONFIG" <<'EOF'
{
  "$schema": "https://opencode.ai/config.json",
  "model": "claude-agent/opus",
  "websearch": { "provider": "claude-agent" }
}
EOF
fi

# Files root created while in free mode go back to the unprivileged user, so
# the logins and the repos keep working after switching modes.
chown -R openchamber:openchamber "$HOME_DIR" "$WORKSPACE"
chmod 700 "$HOME_DIR"

# Managed (system) OpenCode config: users and projects can't override it.
# One `tool.use` resource per line; turned into deny policies below.
if [ "$CONTROLLED" = "true" ]; then
  MODE_TEXT="CONTROLADO: usuario sem privilegios, somente leitura de /homeassistant, /addon_configs e /share; sem token do Supervisor."
  DENY="edit:/homeassistant/*
edit:/config/*
edit:/addon_configs/*
edit:/share/*
edit:/media/*
read:/homeassistant/secrets.yaml
read:/config/secrets.yaml"
else
  MODE_TEXT="LIVRE: root, leitura e escrita em /homeassistant, /addon_configs e /share, com SUPERVISOR_TOKEN (CLI \`ha\` e API do Supervisor/Core)."
  DENY=""
fi

# /media is always mounted (the Supervisor map can't follow an option), so
# media_access only toggles OpenCode's policies; the shell can still reach it.
if [ "$MEDIA_ACCESS" = "true" ]; then
  MEDIA_TEXT="- /media: midia do Home Assistant (gravacoes do Frigate etc.), com o mesmo acesso das pastas acima."
else
  MEDIA_TEXT="- /media: montada, mas bloqueada pela opcao \`media_access\` (desligada). Nao acesse /media, nem pelo shell."
  DENY="$DENY
read:/media/*
edit:/media/*"
fi

mkdir -p "$SYSTEM_DIR"
printf '%s\n' "$DENY" | jq -R 'select(length > 0)' | jq -s '{
  "$schema": "https://opencode.ai/config.json",
  update: "disable",
  instructions: ["/etc/opencode/AGENTS.md"],
  policies: (
    [{action: "experimental.server.pair", resource: "*", effect: "deny"}]
    + (unique | map({action: "tool.use", resource: ., effect: "deny"}))
  )
}' >"$SYSTEM_DIR/opencode.json"

cat >"$SYSTEM_DIR/AGENTS.md" <<EOF
# Ambiente: add-on OpenChamber do Home Assistant

Modo atual: $MODE_TEXT
O modo so muda pela opcao \`controlled_mode\` do add-on (feita pelo usuario na UI
do Home Assistant, seguida de restart). Nao tente contornar o modo controlado.

- /homeassistant: configuracao do Home Assistant (configuration.yaml, .storage).
- /addon_configs: configuracoes dos add-ons.
- /share: pasta compartilhada do Home Assistant.
$MEDIA_TEXT
- /data/workspace: pasta de trabalho persistente (clone repositorios aqui).
- Ferramentas vem do mise (\`/etc/mise/config.toml\`); um \`mise.toml\` no projeto soma as dele (\`mise install\` grava em \$HOME).
- No modo livre, \`ha\` (CLI do Supervisor) e \`curl -H "Authorization: Bearer \$SUPERVISOR_TOKEN" http://supervisor/core/api/...\` acessam o Home Assistant.
- Sempre valide a configuracao (\`ha core check\`) antes de reiniciar o Core.
- \`docker\` (e \`docker compose\`): Docker do host, so no modo livre e com o modo de protecao do add-on desligado. Os containers do Home Assistant e dos add-ons (prefixos \`homeassistant\`, \`hassio_\`, \`addon_\`) sao gerenciados pelo Supervisor: prefira \`ha\` para eles.
- \`adb\`: por rede (\`adb connect <ip>:5555\`) em qualquer modo; por USB so no modo livre. As chaves ficam em \$HOME/.android.
EOF
chmod 755 "$SYSTEM_DIR"
chmod 644 "$SYSTEM_DIR/opencode.json" "$SYSTEM_DIR/AGENTS.md"

BASE_ENV=(
  "HOME=$HOME_DIR"
  "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
  "TZ=${TZ:-UTC}" "LANG=C.UTF-8" "TERM=xterm-256color"
  "SHELL=/bin/bash" "OPENCHAMBER_TERMINAL_SHELL=/bin/bash"
  "MISE_SYSTEM_PACKAGES_SUDO=false"
  "DISABLE_AUTOUPDATER=1" "DISABLE_UPDATES=1" "DO_NOT_TRACK=1"
  "OPENCHAMBER_HOST=0.0.0.0"
  "OPENCHAMBER_UI_PASSWORD=$UI_PASSWORD"
  "OPENCODE_JWT_SECRET=$(cat "$JWT_FILE")"
)
[ -n "$TRUSTED_PROXIES" ] && BASE_ENV+=("OPENCHAMBER_TRUSTED_PROXIES=$TRUSTED_PROXIES")
[ -n "$PUBLIC_URL" ] && BASE_ENV+=("OPENCHAMBER_LAN_URL=$PUBLIC_URL")

# The Docker socket is root on the host, so controlled mode must not reach it.
if [ "$CONTROLLED" = "true" ] && [ -S /run/docker.sock ] &&
  gosu openchamber test -w /run/docker.sock; then
  log "WARNING: /run/docker.sock is writable by 'openchamber' in controlled mode"
fi

if [ "$CONTROLLED" = "true" ]; then
  log "controlled mode: running as 'openchamber' (read-only configs, no Supervisor token)"
  exec env -i "${BASE_ENV[@]}" USER=openchamber gosu openchamber /usr/local/bin/supervise.sh
else
  log "FREE mode: running as root with write access and the Supervisor token"
  exec env -i "${BASE_ENV[@]}" USER=root SUPERVISOR_TOKEN="${SUPERVISOR_TOKEN:-}" /usr/local/bin/supervise.sh
fi
