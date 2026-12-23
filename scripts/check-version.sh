#!/usr/bin/env bash
# Todo add-on cuja imagem muda (scripts/changed-addons.sh) precisa de:
#   - version nova, maior e numerica no config.yaml (x.y.z ou x.y.z.N): e a
#     tag da imagem publicada, e uma tag ja publicada nunca e sobrescrita;
#   - secao "## <version>" no CHANGELOG.md.
# O sufixo "-N" (ex.: 2.11.0-2) e proibido: o HA le como pre-release semver e
# desabilita o botao de atualizar do add-on.
# BASE como em scripts/changed-addons.sh.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

base_ref=${BASE:-origin/main}
base=$(git merge-base "$base_ref" HEAD)
status=0

fail() {
  local file=$1 msg=$2
  if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
    echo "::error file=${file}::${msg}"
  else
    echo "ERRO ${file}: ${msg}" >&2
  fi
  status=1
}

addons=$(scripts/changed-addons.sh)
if [[ -z "$addons" ]]; then
  echo "Nenhum add-on alterado."
  exit 0
fi

for addon in $addons; do
  config="${addon}/config.yaml"
  new=$(yq -r '.version' "$config")

  if [[ ! "$new" =~ ^[0-9]+(\.[0-9]+)*$ ]]; then
    fail "$config" "version ${new} precisa ser numerica (x.y.z ou x.y.z.N): sufixo '-N' e lido pelo HA como pre-release semver e desabilita a atualizacao"
  fi

  if old=$(git show "${base}:${config}" 2>/dev/null | yq -r '.version'); then
    if [[ "$new" == "$old" ]]; then
      fail "$config" "${addon} mudou, mas a version continua ${old}: suba a version"
    elif [[ "$(printf '%s\n%s\n' "$old" "$new" | sort -V | tail -n 1)" != "$new" ]]; then
      fail "$config" "version ${new} nao e maior que a anterior (${old})"
    fi
  else
    old="(novo)"
  fi

  version_re=${new//./\\.}
  if ! grep -qE "^## ${version_re}( |$)" "${addon}/CHANGELOG.md" 2>/dev/null; then
    fail "${addon}/CHANGELOG.md" "falta a secao '## ${new}' no CHANGELOG.md"
  fi

  echo "${addon}: ${old} -> ${new}"
done

exit "$status"
