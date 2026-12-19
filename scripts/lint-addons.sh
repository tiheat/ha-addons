#!/usr/bin/env bash
# Roda o shellcheck (avisos e erros) nos scripts, e o hadolint (.hadolint.yaml)
# e as checagens do BuildKit no Dockerfile de cada add-on. Sem argumentos, so
# os add-ons alterados, ou todos quando a configuracao do lint muda
# (scripts/changed-addons.sh --lint): avisos antigos de add-ons que nao mudaram nao
# barram o PR, e sao corrigidos quando o add-on for alterado.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if (($#)); then
  addons="$*"
else
  addons=$(scripts/changed-addons.sh --lint)
fi

if [[ -z "$addons" ]]; then
  echo "Nenhum add-on alterado."
  exit 0
fi

format="tty"
if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
  format=gcc
fi

buildx=true
if ! docker buildx version >/dev/null 2>&1; then
  echo "docker buildx indisponivel: pulando as checagens do BuildKit (a CI roda)." >&2
  buildx=false
fi

status=0
for addon in $addons; do
  if [[ ! -f "${addon}/config.yaml" ]]; then
    echo "${addon} nao e um add-on (sem config.yaml)" >&2
    status=1
    continue
  fi
  echo "== ${addon}"

  scripts=$(find "$addon" -type f -name '*.sh' | sort)
  if [[ -n "$scripts" ]]; then
    # shellcheck disable=SC2086 # nomes de arquivo sem espacos, um por palavra
    shellcheck --severity=warning --format="$format" $scripts || status=1
  fi

  hadolint_format="tty"
  if [[ "$format" == "gcc" ]]; then
    hadolint_format=gnu
  fi
  hadolint --format "$hadolint_format" "${addon}/Dockerfile" || status=1

  # Checagens do proprio BuildKit (ARG nao declarado, CMD fora de JSON, casing
  # do FROM ... AS etc.): analisa o Dockerfile sem compilar.
  if $buildx; then
    docker buildx build --quiet --check "$addon" || status=1
  fi
done

exit "$status"
