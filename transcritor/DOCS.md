# Transcritor

O Transcritor escuta os eventos de áudio `speech` do Frigate nas câmeras
configuradas, baixa o clipe, extrai o áudio com `ffmpeg` e transcreve pelo
LiteLLM. Cada fala nova vira estado MQTT e é gravada em um banco SQLite em
`/data`. No fim do dia ele gera um resumo factual e, de manhã, escreve a
"Fofoca do Portão" sobre o dia anterior, publicando tudo em sensores MQTT
compatíveis com o contrato antigo do nitro5.

## Requisitos

- **Frigate** com gravação de áudio nos eventos e o label `speech`
  (por padrão em `http://ccab4aaf-frigate:5000`, configurável em
  `frigate_url`). O add-on usa a API `/api/events` e `/api/events/<id>/clip.mp4`.
- **LiteLLM** acessível (padrão `http://08ac8ee6-litellm:4000`) com:
  - alias `transcricao` (padrão de `stt_model`) apontando para um modelo de
    transcrição, por exemplo `openai/gpt-transcribe`;
  - alias `falas-llm` (padrão de `llm_model`) apontando para um modelo de chat
    usado no resumo diário e na fofoca.
  - `litellm_key`: chave do LiteLLM (obrigatória). As chamadas de chat enviam
    sempre `"extra_headers": {"x-opencode-session": "transcritor"}` no corpo
    JSON, exigido pelos modelos OpenCode Go no LiteLLM.
- **Broker MQTT**: o serviço MQTT do Home Assistant (o add-on declara
  `mqtt:want`). Com `mqtt_host` vazio, host/porta/usuário/senha são
  descobertos pela API do Supervisor (`/services/mqtt`). Também é possível
  preencher `mqtt_host`, `mqtt_port`, `mqtt_username` e `mqtt_password`.
- `ffmpeg` já vem instalado na imagem (áudio AAC mono 16 kHz dos clipes HEVC é
  extraído para MP3 mono 16 kHz; com `trim_silence` aplica `silenceremove`).

## Opções

| Opção | Padrão | Descrição |
| --- | --- | --- |
| `litellm_url` | `http://08ac8ee6-litellm:4000` | URL base do LiteLLM |
| `litellm_key` | vazio (obrigatório) | chave enviada como `Authorization: Bearer` |
| `stt_model` | `transcricao` | alias/modelo para `/v1/audio/transcriptions` |
| `llm_model` | `falas-llm` | alias/modelo para `/v1/chat/completions` |
| `frigate_url` | `http://ccab4aaf-frigate:5000` | URL base do Frigate |
| `frigate_ui_url` | `https://frigate.home.tieuil.com.br` | URL pública da interface do Frigate, usada nos links dos eventos (vazio usa o padrão) |
| `cameras` | `entrada_esquerda,entrada_direita` | câmeras separadas por vírgula |
| `mqtt_host` | vazio | host do MQTT (vazio = descobre pelo Supervisor) |
| `mqtt_port` | `1883` | porta do MQTT |
| `mqtt_username` | vazio | usuário do MQTT |
| `mqtt_password` | vazio | senha do MQTT |
| `timezone` | `America/Bahia` | fuso dos dias, horários e agendamentos |
| `summary_time` | `23:55` | horário local do resumo diário de hoje |
| `fofoca_time` | `08:00` | horário local da fofoca do dia anterior |
| `poll_seconds` | `10` | intervalo do poll no Frigate |
| `initial_lookback_minutes` | `10` | janela inicial (e sobreposição) do poll |
| `dedup_similarity` | `0.82` | similaridade mínima (0–1) para tratar como duplicada |
| `dedup_window_seconds` | `120` | janela de comparação de falas próximas |
| `stt_use_languages` | `true` | `true` envia `languages[]=pt` (gpt-transcribe); `false` envia `language=pt` (compatibilidade com mini-transcribe) |
| `stt_prompt` | vazio | prompt opcional enviado ao STT |
| `trim_silence` | `true` | aplica `silenceremove` no ffmpeg; se falhar, usa o clipe original |
| `shadow_mode` | `false` | processa Frigate/STT e grava no banco, sem conectar nem publicar no MQTT |

## Como funciona

1. A cada `poll_seconds`, busca em `/api/events` os eventos `speech` com clipe
   das câmeras configuradas, paginando quando necessário. Só processa eventos
   finalizados (`end_time` menor que agora − 2 s). O `ingest_after` fica no
   SQLite para pegar o que faltou após um reinício (último sucesso − 5 min,
   com a janela de sobreposição do poll).
2. Baixa o clipe, prepara o áudio com `ffmpeg` (MP3 16 kHz mono, com remoção
   de silêncio se `trim_silence`) e envia ao LiteLLM. Se o `ffmpeg` falhar,
   envia o MP4 original; nada acima de 25 MB é enviado.
3. Texto vazio, só pontuação ou alucinações clássicas em pt-BR ("se inscreva
   no canal", "legendas pela comunidade", "obrigado por assistir") são
   descartados como `empty`.
4. Deduplica contra falas com intervalo sobreposto ou início a até
   `dedup_window_seconds`, normalizando acentos/pontuação e comparando com
   `difflib.SequenceMatcher` (limiar `dedup_similarity`). Duplicadas ficam como
   `duplicate` e não são inseridas nem publicadas.
5. Falhas de rede, 429 e 5xx têm 3 retentativas com backoff e deixam o evento
   para o próximo poll; 4xx permanente marca `error`. Os status ficam na
   tabela `eventos`.
6. O agendador roda em uma thread separada. Com falas no dia, gera o resumo
   diário depois de `summary_time` (JSON do LLM com `{"resumo": "..."}`). Depois
   de `fofoca_time`, gera a fofoca do dia anterior (JSON com `manchete`,
   `chamada`, `materias` e `texto` em markdown). Se o dia anterior não teve
   falas, a fofoca é montada localmente ("Dia parado no portão"), sem LLM. Em
   falha do LLM, tenta de novo no próximo ciclo; no início há catch-up do
   resumo de ontem e da fofoca de ontem se o horário já passou.

## MQTT

Todos os estados e configs de discovery são publicados com `qos=1` e
`retain=true`. O last will em `transcritor/status` é `offline`; ao conectar, o
add-on publica `online` e as configs de discovery em
`homeassistant/sensor/transcritor/<chave>/config` (chaves `resumo_diario`,
`ultima_fala`, `resumos_semana`, `falas_semana` e `fofoca`), com o device
`transcritor_nitro5`.

| Tópico | Payload |
| --- | --- |
| `transcritor/status` | `online` / `offline` |
| `transcritor/fala` | `{"texto": "...", "h": "HH:MM", "cam": "camera", "dia": "YYYY-MM-DD", "id": "event_id", "url": "<frigate_ui_url>/explore?event_id=<event_id>"}` — `id`/`url` omitidos se a fala não tiver `event_id` |
| `transcritor/falas_semana` | `{"total": N, "dias": {"YYYY-MM-DD": [{"h": "HH:MM", "cam": "camera", "t": "...", "id": "event_id", "url": "<frigate_ui_url>/explore?event_id=<event_id>"}]}}` — 7 dias locais (hoje e 6 anteriores, inclusive vazios, em ordem crescente); `id`/`url` omitidos em falas antigas sem `event_id` |
| `transcritor/resumo` | `{"dia": "YYYY-MM-DD", "resumo": "...", "falas": N}` — último resumo gerado |
| `transcritor/resumos` | `{"resumos": [{"dia": "YYYY-MM-DD", "resumo": "...", "falas": N}]}` — últimos 7 dias, dia decrescente |
| `transcritor/fofoca` | `{"dia": "YYYY-MM-DD", "manchete": "...", "chamada": "...", "materias": N, "falas": N, "texto": "..."}` — `dia` é o dia coberto (o anterior) |

No dashboard, use `attributes.dias` do sensor `falas_semana` para listar as falas
e abrir o evento no Frigate, por exemplo:

```yaml
type: markdown
content: >
  {% for f in state_attr('sensor.falas_semana', 'dias')[now().date()|string] %}
  [{{ f.h }} {{ f.cam }}: {{ f.t }}]({{ f.url }})
  {% endfor %}
```

O link é montado com `frigate_ui_url` + `/explore?event_id=<id url-encoded>`
(ex.: `https://frigate.home.tieuil.com.br/explore?event_id=1797869961.257696-gye61s`).

## Dados e backup

O banco SQLite fica em `/data/transcritor.db` (tabelas `eventos`, `falas`,
`resumos`, `fofocas` e `meta`) e acompanha o backup normal do add-on; o
add-on usa `backup: cold`, então ele para durante o backup para o banco sair
consistente. Para diagnosticar sem publicar no MQTT, use `shadow_mode: true`
(grava no banco e registra os publishes suprimidos no log). O banco local e o
binário do ffmpeg podem ser trocados em testes pelas variáveis
`TRANSCTITOR_DB` e `TRANSCTITOR_FFMPEG_BIN`, e `TRANSCTITOR_OPTIONS` aponta
para outro arquivo de opções; `python -m transcritor --once` executa um ciclo
e sai.
