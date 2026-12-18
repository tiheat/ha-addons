# Redis

Empacota o [Redis](https://github.com/redis/redis) como add-on, a partir da
imagem oficial `redis:alpine`, para servir de cache aos outros add-ons (o
primeiro uso é o cache de respostas do LiteLLM). A imagem do Redis 8 já traz
os módulos de busca (inclusive vetorial), JSON, bloom e timeseries, carregados
automaticamente.

## Acesso

Por padrão nada é publicado no host: o Redis só responde na rede interna dos
add-ons, em `08ac8ee6-redis:6379`, sempre com senha. Para acessar de fora do
Home Assistant, defina uma porta na aba **Rede** do add-on.

## Opções

| Opção | Para que serve |
| --- | --- |
| `password` | Senha do Redis (usuário `default`). Vazia, uma é gerada no primeiro início, guardada em `/data/password` e mostrada no log. Sem espaços, aspas ou barra invertida. |
| `maxmemory` | Limite de memória (`256mb`, `1gb`...; `0` = sem limite). |
| `maxmemory_policy` | O que sai quando o limite é atingido. `allkeys-lru` (padrão) descarta as chaves menos usadas, o certo para cache; `noeviction` passa a recusar escritas. |
| `persistence` | Ligada, grava os dados em `/data/redis` (AOF) e os recupera no restart. Desligada (padrão), o Redis começa vazio a cada início e os arquivos antigos são apagados. |

## Cache no LiteLLM

1. Inicie o add-on e pegue a senha no log (ou use a que você definiu).
2. Na interface do LiteLLM, abra **Caching → Cache Settings** e preencha:
   - tipo **Redis**
   - host `08ac8ee6-redis`
   - porta `6379`
   - a senha
3. Use **Test Connection** e salve. A configuração fica no banco do LiteLLM;
   a aba **Cache Health** mostra a conexão.

Com o cache ligado, um pedido idêntico a outro já respondido (mesmo modelo,
mensagens e parâmetros) volta do Redis sem ir ao provedor nem gastar. O tempo
de vida de cada resposta é definido nas mesmas configurações (TTL). O cache
semântico (`redis-semantic`), que reaproveita respostas de perguntas
parecidas, funciona com este Redis porque a busca vetorial já vem na imagem,
mas precisa de um modelo de embeddings cadastrado no LiteLLM.

## Onde ficam os dados

| Caminho | Conteúdo |
| --- | --- |
| `/data/password` | Senha gerada automaticamente (só se `password` estiver vazia) |
| `/data/redis` | Dados gravados, quando `persistence` está ligada |
