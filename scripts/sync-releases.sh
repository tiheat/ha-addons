#!/usr/bin/env bash
# Cria no GitHub as releases que faltam, uma por versao de add-on que chegou na
# main: tag "<pasta>@<version>" no commit (first-parent) em que a version entrou
# no config.yaml, titulo "<name> <version>" e notas da secao "## <version>" do
# CHANGELOG.md. Versoes que nunca chegaram na main (subiram duas vezes no mesmo
# PR) entram nas notas da release seguinte.
#
# Serve para o backfill e para a CI: so cria o que ainda nao existe, entao rodar
# de novo nao duplica nada e uma execucao que falhou e recuperada pela proxima.
# As releases sao criadas em ordem cronologica, para a "Latest" do GitHub ficar
# na mais recente.
#
# Limitacao do GITHUB_TOKEN: o GitHub recusa (HTTP 403 "Resource not accessible
# by integration") a tag num commit cujos .github/workflows diferem dos da main
# atual, porque criar essa ref exige a permissao `workflows`, que o token da CI
# nao tem. Na CI a release sai no HEAD do push e funciona; mas uma release que
# ficou para tras (ex.: build falhou) e so e recuperada depois de um push que
# mudou os workflows falha. Nesse caso rode localmente, com um token do gh que
# tenha o escopo `workflow`: mise run release:sync --apply
#
#   --apply          cria as releases (sem ele so lista o que seria criado)
#   --require-image  so cria a release da version atual de um add-on se a imagem
#                    <image>:<version> ja estiver publicada (usado na CI)
#   REF=<ref>        ponta do historico (padrao origin/main)
#   GH_REPO          repositorio do gh, se nao for o do remoto
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

apply=false
require_image=false
for arg in "$@"; do
  case "$arg" in
    --apply) apply=true ;;
    --require-image) require_image=true ;;
    *)
      echo "uso: $0 [--apply] [--require-image]" >&2
      exit 2
      ;;
  esac
done

ref=${REF:-origin/main}
ref_sha=$(git rev-parse --verify "${ref}^{commit}")

notice() {
  if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then
    echo "::notice::$1"
  else
    echo "$1" >&2
  fi
}

version_at() { # <commit> <addon>
  git show "$1:$2/config.yaml" 2>/dev/null | yq -r '.version // ""' || true
}

# Secoes do CHANGELOG da version $2 ate a anterior $3 (exclusiva; vazia = ate o
# fim). Uma secao so: o corpo. Varias: cada uma com o titulo "### <version>".
release_notes() { # <changelog> <version> <prev>
  awk -v ver="$2" -v prev="$3" '
    /^## / {
      v = $2
      if (on && v == prev) { on = 0; done = 1 }
      if (!on && !done && v == ver) on = 1
      if (on) { n++; title[n] = v; next }
    }
    on { body[n] = body[n] $0 "\n" }
    END {
      if (n == 0) { print "Sem entrada no CHANGELOG.md."; exit }
      for (i = 1; i <= n; i++) {
        text = body[i]
        sub(/^\n+/, "", text); sub(/\n+$/, "", text)
        if (n == 1) { print text; exit }
        printf "%s### %s\n\n%s\n", (i > 1 ? "\n" : ""), title[i], text
      }
    }
  ' <<<"$1"
}

# Versoes na ordem em que chegaram na main: "<commit> <addon> <version> <anterior>".
declare -A seen last
entries=()
while read -r commit parent; do
  if [[ -n "$parent" ]]; then
    files=$(git diff --name-only "$parent" "$commit" -- '*/config.yaml')
  else
    files=$(git ls-tree --name-only -r "$commit" | grep -E '^[^/]+/config\.yaml$' || true)
  fi
  for file in $files; do
    [[ "$file" =~ ^[^/]+/config\.yaml$ ]] || continue
    addon=${file%/config.yaml}
    new=$(version_at "$commit" "$addon")
    old=""
    [[ -n "$parent" ]] && old=$(version_at "$parent" "$addon")
    if [[ -z "$new" || "$new" == "$old" || -n "${seen[$addon@$new]:-}" ]]; then
      continue
    fi
    seen[$addon@$new]=1
    entries+=("$commit $addon $new ${last[$addon]:-}")
    last[$addon]=$new
  done
done < <(git rev-list --first-parent --reverse --parents "$ref_sha" | awk '{print $1, $2}')

declare -A released
while read -r tag; do
  [[ -n "$tag" ]] && released[$tag]=1
done < <(gh release list --limit 1000 --json tagName --jq '.[].tagName')

created=0
for entry in "${entries[@]}"; do
  read -r commit addon version prev <<<"$entry"
  tag="${addon}@${version}"
  [[ -n "${released[$tag]:-}" ]] && continue

  if [[ "$require_image" == "true" && "$version" == "$(version_at "$ref_sha" "$addon")" ]]; then
    image=$(git show "$ref_sha:$addon/config.yaml" | yq -r '.image // ""')
    if [[ -z "$image" ]] || ! docker manifest inspect "${image}:${version}" >/dev/null 2>&1; then
      notice "${tag}: imagem ${image:-?}:${version} nao publicada, release fica para a proxima execucao"
      continue
    fi
  fi

  name=$(git show "$ref_sha:$addon/config.yaml" | yq -r '.name // ""')
  changelog=$(git show "$ref_sha:$addon/CHANGELOG.md" 2>/dev/null || true)
  notes=$(release_notes "$changelog" "$version" "$prev")

  echo "${tag} -> $(git rev-parse --short "$commit") $(git log -1 --format=%as "$commit")${prev:+ (anterior: ${prev})}"
  if [[ "$apply" == "true" ]]; then
    if ! gh release create "$tag" --target "$commit" --title "${name:-$addon} ${version}" \
      --notes "$notes" >/dev/null; then
      msg="${tag}: nao foi possivel criar a release. Se foi HTTP 403, o commit tem workflows diferentes dos da main e o GITHUB_TOKEN nao pode criar a tag: rode 'mise run release:sync --apply' localmente com um token do gh com escopo workflow"
      if [[ "${GITHUB_ACTIONS:-}" == "true" ]]; then echo "::error::${msg}"; else echo "ERRO ${msg}" >&2; fi
      exit 1
    fi
  else
    sed 's/^/    /' <<<"$notes"
  fi
  created=$((created + 1))
done

if [[ "$apply" == "true" ]]; then
  echo "Releases criadas: ${created}"
else
  echo "Releases a criar: ${created} (dry-run; --apply para criar)"
fi
