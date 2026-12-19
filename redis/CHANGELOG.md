# Changelog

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
