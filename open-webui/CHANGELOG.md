# Changelog

## 0.14.3
- Open WebUI v0.14.3 (era v0.14.0).

## 0.14.0.6
- Versão numérica de quatro partes (`0.14.0.6`), equivalente à revisão
  `0.14.0-6`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 0.14.0-6
- Dockerfile: o check `SecretsUsedInArgOrEnv` do BuildKit fica desligado.
  `WEBUI_SECRET_KEY_FILE` é o caminho do arquivo da chave, não a chave.
  A imagem não muda.

## 0.14.0-5
- Imagem pronta no GHCR (`ghcr.io/tiheat/open-webui`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 0.14.0-4
- Imagem completa do Open WebUI no lugar da slim. A slim não converte o áudio
  antes de transcrever, e o modo ao vivo grava WebM com o nome
  `recording.wav`: a transcrição pela OpenAI recusava o arquivo ("does not
  support the format"). A completa também traz o modelo de embedding local,
  para busca em documentos e bases de conhecimento.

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
