#!/bin/bash
# Keeps `openchamber serve` running in the foreground on port 3000. It starts
# its bundled OpenCode server on 127.0.0.1, which runs Claude Code (`claude`)
# for the claude-agent provider. Runs as the user picked by run.sh.
cd /data/workspace || exit 1

# Tools from the system mise config (/etc/mise/config.toml), for OpenChamber,
# OpenCode, the terminal and every command the agents run.
eval "$(mise env -s bash -C /)"

while true; do
  if ! claude auth status >/dev/null 2>&1; then
    echo "[openchamber] Claude Code is not logged in. Open a terminal in OpenChamber, or from the HA host (ssh):"
    echo "[openchamber]   sudo docker exec -it -u openchamber \$(sudo docker ps -qf name=_openchamber) mise exec -- claude auth login"
    echo "[openchamber] then connect 'Claude Agent' in OpenChamber (Settings > Providers)."
  fi

  echo "[openchamber] starting openchamber $(openchamber --version 2>/dev/null) on :3000"
  openchamber serve --foreground --port 3000 </dev/null
  rc=$?
  echo "[openchamber] openchamber exited with code $rc; restarting in 10s"
  sleep 10
done
