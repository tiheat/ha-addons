# Changelog

## 1.5.0-1
- Opção `batch_translation` (padrão desligada): a tradução em lotes deixa de ser
  forçada a cada início; desligada, o Lingarr traduz uma fala por vez com
  contexto, o que evita falhas quando o modelo quebra o JSON do lote.

## 1.5.0
- Primeira versão: Lingarr 1.5.0 com SQLite, chaves e ffmpeg persistidos em
  `/data`, mídia do Home Assistant em `/media` e opções para Sonarr, Radarr,
  Ollama (com Google Translate opcional como reserva) e idiomas.
