# Lingarr

Empacota o [Lingarr](https://github.com/lingarr-translate/lingarr) — tradutor
automático de legendas integrado ao Sonarr e ao Radarr — como add-on, a partir
da imagem oficial `ghcr.io/lingarr-translate/lingarr`.

O Lingarr só orquestra: lê a legenda que já existe no arquivo (externa ou
embutida no vídeo), manda o texto para um serviço de tradução e grava o
`.srt` traduzido ao lado do vídeo, onde o Bazarr e o Jellyfin o encontram. O
trabalho pesado fica no serviço de tradução — por exemplo um Ollama em outro PC
da rede ou um endpoint compatível com OpenAI como o LiteLLM —, não no host do
Home Assistant.

Não há transcrição de áudio: um vídeo sem nenhuma legenda não é traduzido.

## Onde ficam os dados

Tudo no volume persistente `/data` do add-on, incluído nos backups do Home
Assistant:

| Caminho | Conteúdo |
| --- | --- |
| `/data/lingarr.db` | Banco SQLite (configurações, mídia sincronizada, histórico) |
| `/data/Hangfire.db` | Fila de jobs |
| `/data/keys` | Chaves de criptografia das credenciais salvas |
| `/data/ffmpeg` | ffmpeg/ffprobe baixados pelo Lingarr para extrair legendas embutidas |

## Mídia

A pasta de mídia do Home Assistant é montada em `/media`, o mesmo caminho que o
Sonarr e o Radarr informam; por isso não é preciso configurar mapeamento de
caminhos.

## Opções

| Opção | Para que serve |
| --- | --- |
| `sonarr_url` / `sonarr_api_key` | Endereço interno e chave de API do Sonarr (Settings → General). Vazios, a integração é configurada na interface. |
| `radarr_url` / `radarr_api_key` | O mesmo para o Radarr. |
| `ollama_endpoint` | Endpoint de chat compatível com OpenAI, ex.: `http://192.168.31.219:11434/v1/chat/completions` (Ollama) ou `http://08ac8ee6-litellm:4000/v1/chat/completions` (LiteLLM). Preenchido, a lista de serviços de tradução é recriada a cada início com o `localai` como principal; vazio, os serviços são configurados na interface. |
| `ollama_model` | Modelo usado na tradução (ex.: `qwen3.5:4b`, `translategemma:4b` ou o nome do modelo no LiteLLM). |
| `ollama_api_key` | Chave de API opcional enviada ao endpoint (`LOCAL_AI_API_KEY`), necessária quando ele exige autenticação (ex.: LiteLLM). Vazia, nenhuma chave é enviada. |
| `batch_translation` | Traduz em lotes de falas (JSON). Mais rápido, mas modelos pequenos às vezes devolvem o lote quebrado e o episódio falha; desligado (padrão), traduz uma fala por vez com 2 falas de contexto antes e depois. |
| `concurrent_jobs` | Quantos trabalhos o Lingarr roda ao mesmo tempo (1 a 4, padrão 2). Com 1, a varredura da automação, que extrai as legendas arquivo por arquivo, ocupa a única vaga e as traduções esperam ela terminar. Os pedidos ao serviço de tradução continuam um por vez se ele tiver fila própria. |
| `fallback_google` | Adiciona o Google Translate como reserva, usado quando o serviço de tradução falha (ex.: endpoint fora do ar). |
| `source_language` | Idioma da legenda de origem (padrão `en`). |
| `target_language` | Idioma de destino (padrão `pt-BR`). |

## Primeiro uso

1. Preencha as chaves do Sonarr e do Radarr e o serviço de tradução (Ollama ou
   LiteLLM; no LiteLLM, informe também a API key) e inicie o add-on.
2. Abra `http://<host>:9876`.
3. Em **Settings → Subtitle**, ligue **Extract embedded subtitles** para que o
   Lingarr use as legendas embutidas (na primeira vez ele baixa o ffmpeg,
   cerca de 220 MB). Legendas de imagem (PGS) não são extraídas.
4. Em **Settings → Automation**, ligue a automação e escolha o horário, de
   preferência quando o serviço de tradução estiver ocioso.
