# Changelog

## 0.26.3.2
- Versão numérica de quatro partes (`0.26.3.2`), equivalente à revisão
  `0.26.3-2`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 0.26.3-2
- Imagem pronta no GHCR (`ghcr.io/tiheat/yamtrack`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 0.26.3-1
- Opção `steam_api_key` (opcional, mascarada na UI) para a importação da Steam.

## 0.26.3
- Primeira versão: Yamtrack 0.26.3 com Redis embutido, SQLite e `SECRET_KEY`
  persistidos em `/data`, e opções `urls`, `registration` e `tmdb_lang`.
