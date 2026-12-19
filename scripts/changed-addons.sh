#!/usr/bin/env bash
# Lista, um por linha, os add-ons (pastas com config.yaml) cuja imagem muda
# entre a base e HEAD. Documentacao e icones nao contam: o Home Assistant le
# esses arquivos direto do repositorio, eles nao entram na imagem.
#
#   BASE=<ref>  base de comparacao (padrao origin/main); usa o merge-base com HEAD.
#               Sem base valida (ex.: zeros do primeiro push), lista todos.
#   --build     lista todos tambem quando os workflows de build mudaram.
#   --lint      lista todos tambem quando a configuracao do lint mudou.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

mode=${1:-}

all_addons() {
  for cfg in */config.yaml; do
    echo "${cfg%/config.yaml}"
  done
}

base_ref=${BASE:-origin/main}
if [[ "$base_ref" =~ ^0+$ ]] || ! base=$(git merge-base "$base_ref" HEAD 2>/dev/null); then
  echo "Sem base para comparar ($base_ref): considerando todos os add-ons." >&2
  all_addons
  exit 0
fi

# Inclui o que ainda nao foi commitado, para rodar antes do commit.
files=$( (git diff --name-only "$base"; git ls-files --others --exclude-standard) | sort -u)

case "$mode" in
  --build) everything='^\.github/workflows/(builder|build-app)\.yaml$' ;;
  --lint) everything='^(scripts/lint-addons\.sh|\.hadolint\.yaml|\.shellcheckrc|mise\.toml)$' ;;
  *) everything='' ;;
esac
if [[ -n "$everything" ]] && grep -qE "$everything" <<<"$files"; then
  all_addons
  exit 0
fi

for addon in $(all_addons); do
  if grep -vqE "^${addon}/([^/]+\.md|icon\.png|logo\.png)$" < <(grep -E "^${addon}/" <<<"$files"); then
    echo "$addon"
  fi
done
