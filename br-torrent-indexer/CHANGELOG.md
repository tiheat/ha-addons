# Changelog

## 1.0.5
- Builder `golang:1.27` (era 1.24).
- O código do torrent-indexer vem por `ADD` de git em vez de `git clone` +
  consulta à API REST do GitHub, que sem token às vezes devolvia 403 na CI.

## 1.0.4
- Imagem pronta no GHCR (`ghcr.io/tiheat/br-torrent-indexer`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 1.0.3
- Imagem final fixada em `alpine:3.25` (a mesma do `latest` atual) em vez de
  `alpine:latest`.

## 1.0.2
- Versão anterior a este changelog.
