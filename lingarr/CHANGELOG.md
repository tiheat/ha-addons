# Changelog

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
