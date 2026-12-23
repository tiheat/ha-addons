# tiheat Home Assistant Add-ons

Custom Home Assistant add-ons, previously kept as local add-ons in `/addons`.

| Add-on | Folder | Upstream |
| --- | --- | --- |
| Torrent Indexer (with bundled Redis) | [`br-torrent-indexer`](br-torrent-indexer) | [felipemarinho97/torrent-indexer](https://github.com/felipemarinho97/torrent-indexer) |
| Dispatcharr | [`dispatcharr`](dispatcharr) | [Dispatcharr/Dispatcharr](https://github.com/Dispatcharr/Dispatcharr) |
| EPG Grabber (XMLTV) | [`epg-grabber`](epg-grabber) | [iptv-org/epg](https://github.com/iptv-org/epg) |
| Authelia (SSO com passkey) | [`authelia`](authelia) | [authelia/authelia](https://github.com/authelia/authelia) |
| LLDAP (usuarios e grupos) | [`lldap`](lldap) | [lldap/lldap](https://github.com/lldap/lldap) |
| Yamtrack (rastreador de mídia) | [`yamtrack`](yamtrack) | [FuzzyGrim/Yamtrack](https://github.com/FuzzyGrim/Yamtrack) |
| Lingarr (tradução de legendas) | [`lingarr`](lingarr) | [lingarr-translate/lingarr](https://github.com/lingarr-translate/lingarr) |
| Tagarr (etiqueta pt-BR em MKVs) | [`tagarr`](tagarr) | [MKVToolNix](https://mkvtoolnix.download) |
| Cleanuparr (limpeza de downloads, com acesso a `/media`) | [`cleanuparr`](cleanuparr) | [Cleanuparr/Cleanuparr](https://github.com/Cleanuparr/Cleanuparr) |
| Claude Code (Remote Control, modo controlado) | [`claude-code`](claude-code) | [code.claude.com](https://code.claude.com/docs) |
| OpenChamber (OpenCode com Claude Code, modo controlado, atrás do Authelia) | [`openchamber`](openchamber) | [openchamber/openchamber](https://github.com/openchamber/openchamber) |
| LiteLLM (gateway de IA com Postgres embutido) | [`litellm`](litellm) | [BerriAI/litellm](https://github.com/BerriAI/litellm) |
| Open WebUI (chat com LiteLLM e ComfyUI, login pelo Authelia) | [`open-webui`](open-webui) | [open-webui/open-webui](https://github.com/open-webui/open-webui) |
| Redis (cache para o LiteLLM e outros add-ons) | [`redis`](redis) | [redis/redis](https://github.com/redis/redis) |
| Transcritor (falas do Frigate, resumo e Fofoca via LiteLLM) | [`transcritor`](transcritor) | — |

## Installation

[![Add repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Ftiheat%2Fha-addons)

Or: **Settings → Add-ons → Add-on Store → ⋮ → Repositories** and add
`https://github.com/tiheat/ha-addons`.

Home Assistant pulls each add-on as a prebuilt image from `ghcr.io/tiheat/<folder>` (amd64 and
aarch64), built by CI from the folder's `Dockerfile`. Bump `version` in the add-on's `config.yaml`
to make Home Assistant offer the update: it is also the image tag. Use numeric versions only
(`2.11.0.2`, not `2.11.0-2`): the Home Assistant update entity reads `-N` as a semver pre-release
and disables the update button, even though Supervisor offers the update.

Publish the image before the version bump reaches `main` (**Actions → Builder → Run workflow** on
the pull request branch, with *publish*), so Home Assistant never offers a version it cannot pull.
The build on `main` skips tags that already exist.

Every version that reaches `main` gets a [GitHub release](https://github.com/tiheat/ha-addons/releases)
tagged `<folder>@<version>` (e.g. `litellm@1.113.3.4`), on the commit where it entered
`config.yaml`, with its `CHANGELOG.md` section as notes. Versions bumped twice in one pull request
go into the next release's notes. After the build, CI creates the releases that are missing; the
current version of an add-on is only released once its image is on GHCR, and anything left behind
is created on the next push.

CI's `GITHUB_TOKEN` cannot tag a commit whose `.github/workflows` differ from the ones on `main`
(GitHub answers HTTP 403, *Resource not accessible by integration*). Releases on the pushed commit
are fine, but one left behind is not recovered by CI once a later push changes the workflows: run
`mise run release:sync --apply` locally, with a `gh` token that has the `workflow` scope.

## Development

Tools and checks come from [`mise.toml`](mise.toml); CI runs the same tasks.

| Command | What it checks |
| --- | --- |
| `mise run lint` | `shellcheck`, `hadolint` and BuildKit's `docker buildx build --check` on the changed add-ons (or `mise run lint redis`); all of them when the lint setup changes |
| `mise run lint:config` | every `config.yaml` and `repository.yaml` against the schema of the Supervisor pinned in `mise.toml`, plus duplicate keys; Supervisor deprecation notices are warnings |
| `mise run fmt` / `fmt:check` | formats the YAML that Home Assistant and GitHub read ([`.yamlfmt`](.yamlfmt)) / fails if one is not formatted |
| `mise run check:version` | every changed add-on has a higher `version` and a `## <version>` entry in its `CHANGELOG.md` |
| `mise run lint:actions` | `actionlint` on the workflows, `shellcheck` on `scripts/` |
| `mise run release:sync` | lists the GitHub releases missing for versions on `main` (`--apply` creates them) |

Docs and icons (`*.md`, `icon.png`, `logo.png`) do not count as a change: Home Assistant reads them
from the repository, not from the image.

[`builder.yaml`](.github/workflows/builder.yaml) builds the changed add-ons for amd64 and aarch64 on
every pull request. On `main` it publishes `ghcr.io/tiheat/<folder>` for the add-ons whose
`config.yaml` has `image`, and never overwrites a tag that already exists. Run it by hand
(**Actions → Builder → Run workflow**) to build or publish a single add-on.
