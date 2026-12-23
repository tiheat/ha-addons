# Changelog

## 1.5.0.4
- Versão numérica de quatro partes (`1.5.0.4`), equivalente à revisão
  `1.5.0-4`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 1.5.0-4
- Opção `ollama_api_key` (padrão vazia): enviada ao endpoint como
  `LOCAL_AI_API_KEY`, permitindo usar um endpoint compatível com OpenAI que
  exige chave, como o LiteLLM (`http://08ac8ee6-litellm:4000/v1/chat/completions`).
  Vazia, o comportamento continua o mesmo (sem chave).

## 1.5.0-3
- Imagem pronta no GHCR (`ghcr.io/tiheat/lingarr`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.
- `run.sh`: aviso do shellcheck silenciado no JSON de `SERVICE_TYPE`.

## 1.5.0-2
- Opção `concurrent_jobs` (padrão 2, antes fixo em 1): a varredura da automação
  deixa de bloquear as traduções enquanto extrai as legendas.

## 1.5.0-1
- Opção `batch_translation` (padrão desligada): a tradução em lotes deixa de ser
  forçada a cada início; desligada, o Lingarr traduz uma fala por vez com
  contexto, o que evita falhas quando o modelo quebra o JSON do lote.

## 1.5.0
- Primeira versão: Lingarr 1.5.0 com SQLite, chaves e ffmpeg persistidos em
  `/data`, mídia do Home Assistant em `/media` e opções para Sonarr, Radarr,
  Ollama (com Google Translate opcional como reserva) e idiomas.
