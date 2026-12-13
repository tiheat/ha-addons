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

1. o nome da faixa indica Brasil (`Brasil`, `Brazil`, `PT-BR`, `pob` ou `BR` como palavra isolada, ex.: `Portuguese [BR]`); ou
2. é uma legenda da Crunchyroll, que só distribui português do Brasil; ou
3. outra faixa do mesmo arquivo é explicitamente pt-BR (ex.: áudio
   `PT-BR AAC 2.0`).

Faixas com qualquer sinal de português de Portugal no nome (`Portugal`, `PT-PT`,
`Europe`) nunca são alteradas, e a regra 3 não vale para arquivos que tenham uma
faixa assim. Português genérico sem nenhuma pista também fica como está.

## Legenda inglesa limpa para o Lingarr

Nos arquivos que continuam sem áudio e sem legenda pt-BR, o Tagarr também
prepara a origem da tradução: extrai a melhor legenda inglesa de texto (não
forçada, sem "Signs/Songs", de preferência sem honoríficos) com o `mkvextract`
para `<vídeo>.en.ass` ou `.srt`. O Lingarr, quando encontra esse arquivo, não
extrai a faixa inglesa de novo.

Legendas `.ass` de fansub animam letreiros quadro a quadro: um episódio de 400
falas pode ter 58 mil linhas, e o Lingarr traduziria cada uma. Antes de gravar,
o Tagarr remove as linhas de efeito: desenhos, linhas sem texto, linhas com menos
de 150 ms, linhas de até 2 caracteres com menos de 0,5 s, estilos inteiros de
efeito (200+ linhas com mediana de até 3 caracteres, como dígitos animados e
karaokê sílaba por sílaba) e camadas repetidas da mesma fala. As falas e a
tradução das músicas ficam. Só legendas com pelo menos `clean_min_lines` linhas
são limpas.

Na varredura manual, `.en.ass` grandes que já existam (extraídos antes pelo
Lingarr, por exemplo) também são limpos; o original fica em `.en.ass.orig`.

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
| `extract_english` | Extrai a legenda inglesa limpa nos arquivos sem pt-BR (padrão ligado). |
| `clean_min_lines` | Número mínimo de linhas para limpar uma legenda `.ass` (padrão 1500). |
| `dry_run` | Só registra no log o que seria alterado, sem tocar nos arquivos. |
