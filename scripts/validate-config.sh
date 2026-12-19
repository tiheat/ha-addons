#!/usr/bin/env bash
# Valida com o schema do Supervisor o repository.yaml e o config.yaml de todos
# os add-ons (ou dos passados como argumento). Sao poucos e rapidos: assim um
# add-on que ficou invalido numa versao nova do Supervisor aparece logo.
#
#   SUPERVISOR_VERSION  tag do home-assistant/supervisor (padrao no mise.toml)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

version=${SUPERVISOR_VERSION:?defina SUPERVISOR_VERSION (mise.toml)}

if (($#)); then
  addons="$*"
else
  addons=$(for cfg in */config.yaml; do echo "${cfg%/config.yaml}"; done)
fi

files=(repository.yaml)
for addon in $addons; do
  files+=("${addon}/config.yaml")
done

# O pacote do Supervisor nao declara as dependencias no build; elas vem do
# requirements.txt da mesma tag.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "https://raw.githubusercontent.com/home-assistant/supervisor/${version}/requirements.txt" \
  -o "$tmp/requirements.txt"

uv run --quiet --no-project --python 3.14 \
  --with "supervisor @ git+https://github.com/home-assistant/supervisor@${version}" \
  --with-requirements "$tmp/requirements.txt" \
  python -I scripts/validate_config.py "${files[@]}"
