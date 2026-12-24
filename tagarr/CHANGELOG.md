# Changelog

## 0.2.3
- Base `alpine:3.25` (era 3.22).

## 0.2.2
- Imagem pronta no GHCR (`ghcr.io/tiheat/tagarr`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 0.2.1
- Reconhece "BR" como palavra isolada no nome de faixas em portugues (ex.:
  `Portuguese [BR]`, `Português (BR)`) como indicacao de pt-BR.

## 0.2.0
- Em arquivos sem audio nem legenda pt-BR, extrai a melhor legenda inglesa de
  texto (mkvextract) para `<video>.en.ass`/`.srt`, ja sem as linhas de efeito
  dos fansubs (letreiros animados quadro a quadro, karaoke silaba por silaba,
  camadas repetidas). O Lingarr usa esse arquivo como origem e nao extrai a faixa
  inteira, que podia ter dezenas de milhares de linhas.
- `.en.ass` grandes ja existentes sao limpos na varredura (original em `.orig`).
- Opcoes `extract_english` e `clean_min_lines`.

## 0.1.1
- Acrescenta "(Brasil)" ao nome das faixas marcadas como pt-BR: o ffprobe do
  Bazarr ignora o idioma BCP47 do Matroska, e Bazarr e Lingarr reconhecem pt-BR
  pelo nome da faixa. Faixas ja `pt-BR` sem "Brasil" no nome tambem sao ajustadas.

## 0.1.0
- Primeira versao: webhook do Sonarr/Radarr e varredura manual que marcam como
  `pt-BR` (mkvpropedit, sem remux) as faixas em portugues generico com evidencia
  de serem brasileiras, e pedem ao Bazarr para reler o disco.
