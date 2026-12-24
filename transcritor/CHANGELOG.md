# Changelog

## 0.1.2
- mise v2026.12.16 na imagem (era v2026.12.11).

## 0.1.1
- Cada fala em `transcritor/falas_semana` agora traz `id` (event_id do Frigate)
  e `url` (`<frigate_ui_url>/explore?event_id=<id>`), permitindo linkar direto
  para o evento no Frigate; `transcritor/fala` tambem recebeu `id` e `url`.
- Nova opcao `frigate_ui_url` (padrao `https://frigate.home.tieuil.com.br`)
  para configurar a URL publica da interface do Frigate usada nos links.

## 0.1.0
- Primeira versão do add-on Transcritor: substitui o serviço antigo do nitro5
  que transcrevia eventos `speech` do Frigate e publicava sensores MQTT.
- Poll dos eventos `speech` finalizados do Frigate (com paginação e catch-up
  por `ingest_after` no SQLite), extração de áudio MP3 16 kHz mono com
  `ffmpeg` e `silenceremove` (fallback para o clipe original), transcrição e
  resumo/fofoca pelo LiteLLM (`transcricao` e `falas-llm`), com retry para
  rede/429/5xx e `extra_headers` de sessão no chat.
- Deduplicação por similaridade (`difflib`), descarte de vazios/alucinações
  conhecidas, resumo diário em `summary_time` e Fofoca do Portão em
  `fofoca_time` (edição local sem LLM quando o dia anterior não teve falas).
- Contrato MQTT preservado: discovery em
  `homeassistant/sensor/transcritor/*/config` (device `transcritor_nitro5`),
  tópicos `transcritor/status`, `transcritor/fala`, `transcritor/falas_semana`,
  `transcritor/resumo`, `transcritor/resumos` e `transcritor/fofoca`, QoS 1 e
  retain; descoberta do broker pelo Supervisor quando `mqtt_host` fica vazio.
- `shadow_mode` para rodar sem MQTT, banco em `/data/transcritor.db`, backup
  `cold`, `services: [mqtt:want]` e opções com defaults pela UI.
