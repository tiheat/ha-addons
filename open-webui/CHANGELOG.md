# Changelog

## 0.14.0-3
- O ID de cada conversa vai para o LiteLLM no cabeçalho
  `X-OpenWebUI-Session-Id`, que ele repassa como sessão ao provedor. Sem
  isso, os modelos do OpenCode Go recusavam os pedidos (`MissingSessionID`).
  Junto vão os cabeçalhos `X-OpenWebUI-User-*` (nome, id, e-mail e papel).

## 0.14.0-2
- Instalação nova com ComfyUI já vem com o workflow de texto para imagem (SD
  1.5, dpmpp_2m/karras, cfg 7, prompt negativo padrão) e o mapeamento dos
  nós. Sem o mapeamento, o Open WebUI não punha o prompt nem o modelo no
  workflow e a tela de admin não listava o modelo.

## 0.14.0-1
- Com `public_url` preenchido, o CORS só aceita esse endereço (antes, qualquer
  origem).

## 0.14.0
- Primeira versão: Open WebUI 0.14.0 (imagem slim) com dados em `/data`, login
  só pelo provedor OpenID Connect (papéis pelos grupos), e LiteLLM e ComfyUI
  configurados no primeiro início.
