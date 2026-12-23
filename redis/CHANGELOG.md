# Changelog

## 8.12.2.3
- Versão numérica de quatro partes (`8.12.2.3`), equivalente à revisão
  `8.12.2-3`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 8.12.2-3
- Imagem pronta no GHCR (`ghcr.io/tiheat/redis`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 8.12.2-2
- Ícone e logo do add-on (símbolo da Redis do Simple Icons, CC0).

## 8.12.2-1
- O log de início mostrava `persistence` em branco quando a opção estava
  desligada (o comportamento já estava certo).

## 8.12.2
- Primeira versão: Redis 8.12.2 (imagem oficial, com os módulos de busca,
  JSON, bloom e timeseries), só na rede interna dos add-ons
  (`08ac8ee6-redis:6379`), com senha gerada automaticamente quando não
  informada, limite de memória com descarte de chaves e persistência opcional
  em `/data`.
