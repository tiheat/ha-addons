# Changelog

## 1.3.0
- Dispatcharr 0.35.1 (era 0.34.1).

## 1.2.3
- Imagem pronta no GHCR (`ghcr.io/tiheat/dispatcharr`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 1.2.2
- Imagem base fixada em `dispatcharr:0.34.1` (o mesmo digest do `latest`
  atual) em vez de `latest`: a mesma versão sempre gera a mesma imagem.

## 1.2.1
- Add trusted proxies for internal environments

## 1.2.0
- `webui` habilitando o botão "Abrir interface web".
- `icon.png` e `logo.png` a partir da marca oficial do projeto.

## 1.1.0
- Descrição reescrita e `url` para o repositório do projeto.
- `watchdog: tcp://[HOST]:[PORT:9191]`.
- `DISPATCHARR_TRUSTED_PROXIES`, `UWSGI_WORKERS` e `CELERY_MAX_WORKERS`
  documentados no Dockerfile.
- Opção de fechar a porta do host documentada no `config.yaml`.

## 1.0.0
- Primeira versão: Dispatcharr all-in-one como add-on local.
