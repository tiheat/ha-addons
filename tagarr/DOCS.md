# Tagarr

Muitos releases brasileiros (e a Crunchyroll) gravam legendas e áudios em
português do Brasil só como `por` / `pt`, português genérico. Bazarr, Lingarr e
Jellyfin entendem isso como português de Portugal: o Bazarr marca o episódio
como "sem pt-BR" e o Lingarr gasta GPU traduzindo do inglês uma legenda que já
existe.

O Tagarr reescreve só o cabeçalho do MKV com o `mkvpropedit` (segundos, sem
remux nem recodificar): marca como `pt-BR` as faixas em português genérico e
acrescenta "(Brasil)" ao nome delas quando há evidência clara de que são
brasileiras. O nome é necessário porque o `ffprobe` usado pelo Bazarr ignora o
campo de idioma `pt-BR` do Matroska e só enxerga `por`; Bazarr e Lingarr
reconhecem o pt-BR pelo nome da faixa (Brasil, Brazil). Faixas que já estão como
`pt-BR` mas sem "Brasil" no nome também ganham o "(Brasil)".

As regras para considerar uma faixa genérica como brasileira:

1. o nome da faixa indica Brasil (`Brasil`, `Brazil`, `PT-BR`, `pob`); ou
2. é uma legenda da Crunchyroll, que só distribui português do Brasil; ou
3. outra faixa do mesmo arquivo é explicitamente pt-BR (ex.: áudio
   `PT-BR AAC 2.0`).

Faixas com qualquer sinal de português de Portugal no nome (`Portugal`, `PT-PT`,
`Europe`) nunca são alteradas, e a regra 3 não vale para arquivos que tenham uma
faixa assim. Português genérico sem nenhuma pista também fica como está.

## Webhook no Sonarr e no Radarr

Em **Settings → Connect → + → Webhook**:

- URL: `http://08ac8ee6-tagarr:8787/webhook`
- Método: `POST`
- Eventos: **On Import** e **On Upgrade**

Depois de corrigir um arquivo, o Tagarr pede ao Bazarr para reler o disco da
série ou do filme (opções `bazarr_url` e `bazarr_api_key`), e o pt-BR passa a
contar na hora. O Lingarr percebe que o arquivo mudou na próxima rodada.

## Corrigir a biblioteca existente

- Uma vez: ligue `scan_on_start` com as pastas em `scan_paths`, reinicie o
  add-on e desligue de novo depois da varredura (acompanhe no log).
- Ou peça a varredura de uma pasta a partir de outro add-on:
  `curl -X POST http://08ac8ee6-tagarr:8787/scan -d '{"path": "/media/series/Anime"}'`

A varredura lê só o cabeçalho de cada MKV, mas numa pasta de rede grande leva
alguns minutos.

## Opções

| Opção | Para que serve |
| --- | --- |
| `bazarr_url` / `bazarr_api_key` | Endereço interno e chave de API do Bazarr (Settings → General), para pedir a releitura do disco depois de corrigir um arquivo. Vazios, o Bazarr só percebe na próxima varredura dele. |
| `scan_on_start` | Varre as pastas de `scan_paths` a cada início do add-on. |
| `scan_paths` | Pastas (ou arquivos) varridas pelo `scan_on_start`. |
| `dry_run` | Só registra no log o que seria alterado, sem tocar nos arquivos. |
