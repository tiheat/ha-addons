# Changelog

## 2.11.5
- Cleanuparr 2.11.5 (era 2.11.3).

## 2.11.3.1
- Versão numérica de quatro partes (`2.11.3.1`), equivalente à revisão
  `2.11.3-1`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 2.11.3-1
- Imagem pronta no GHCR (`ghcr.io/tiheat/cleanuparr`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 2.11.3
- Primeira versão: Cleanuparr 2.11.3 a partir da imagem oficial, com dados em
  `/config` (`/addon_configs/08ac8ee6_cleanuparr`) e a mídia do Home Assistant
  montada em `/media`, para que a limpeza de downloads órfãos apague os
  arquivos.
