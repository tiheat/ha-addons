# Changelog

## 2.12.0
- OpenChamber 2.12.0 (era 2.11.0).
- Claude Code 2.1.357, Bun 1.5.0, CLI `ha` 6.2.0, hadolint 2.17.0 e mise
  v2026.12.16.

## 2.11.0.2
- Versão numérica de quatro partes (`2.11.0.2`), equivalente à revisão
  `2.11.0-2`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 2.11.0-2
- Serena 2.1.0 (`serena`, pelo mise) para usar como MCP de código no
  OpenCode. Os language servers que ele baixa ficam em `/data/home/.serena`.

## 2.11.0-1
- Imagem pronta no GHCR (`ghcr.io/tiheat/openchamber`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 2.11.0
- Primeira versão: OpenChamber 2.11.0 com o servidor do OpenCode embutido,
  na porta 3000 da rede interna dos add-ons, para publicar pelo Nginx Proxy
  Manager atrás do Authelia, com senha própria (`ui_password`).
- Claude Code 2.1.352 como motor do provider Claude Agent (login do
  claude.ai), já como modelo padrão e busca na web no primeiro início.
- Ferramentas em versões fixas pelo mise (`mise.toml`): node, bun, claude,
  rg, fd, jq, yq, gh, ha, docker com compose, python, uv, shellcheck, shfmt,
  hadolint e yamllint. Mais git, ssh e adb do Debian.
- Modo controlado (padrão) e livre, como no add-on Claude Code, com as regras
  do modo como config gerenciada do OpenCode (`/etc/opencode`).
