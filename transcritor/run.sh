#!/usr/bin/env bash
# Ativa o ambiente do mise (config de sistema em /etc/mise) e sobe o pacote
# transcritor do venv criado no build (/app/.venv).
set -euo pipefail

eval "$(mise env -s bash -C /)"
exec /app/.venv/bin/python -m transcritor "$@"
