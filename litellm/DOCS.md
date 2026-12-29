# LiteLLM

Empacota o [LiteLLM](https://github.com/BerriAI/litellm) — gateway que junta
vários provedores de IA atrás de uma API única compatível com OpenAI — como
add-on, a partir da imagem oficial `ghcr.io/berriai/litellm`, com o Postgres
dentro do mesmo container.

O LiteLLM não roda modelos: ele recebe o pedido e repassa para o provedor
(nuvem) ou para um Ollama na rede. Os clientes (OpenCode, Open WebUI, Continue,
Cline, Aider…) apontam para ele e cada um recebe a própria chave virtual.

## Onde ficam os dados

Tudo no volume persistente `/data` do add-on, incluído nos backups do Home
Assistant (o add-on para durante o backup para o banco sair consistente):

| Caminho | Conteúdo |
| --- | --- |
| `/data/postgres` | Banco Postgres 17 (chaves virtuais, modelos da interface, gastos) |
| `/data/master_key` | Master key gerada automaticamente (só se `master_key` estiver vazia) |
| `/data/salt_key` | Chave que criptografa as credenciais salvas no banco. Não apague: sem ela as credenciais cadastradas pela interface ficam ilegíveis |
| `/data/github_copilot` | Login do GitHub Copilot (token de acesso) |

## Opções

| Opção | Para que serve |
| --- | --- |
| `master_key` | Chave de administrador (`sk-...`). Vazia, uma é gerada no primeiro início e aparece no log do add-on. |
| `ui_username` / `ui_password` | Login da interface. Vazios, usuário `admin` e senha igual à master key. |
| `public_url` | Endereço público do LiteLLM (ex.: `https://litellm.home.tieuil.com.br`). Necessário para o SSO. |
| `sso_issuer` | Endereço do provedor OIDC (ex.: `https://auth.home.tieuil.com.br`). |
| `sso_client_id` / `sso_client_secret` | Cliente cadastrado no provedor. Com `sso_client_id` vazio, o SSO fica desligado. |
| `mcp_stdio` | Deixa o LiteLLM rodar servidores MCP stdio (ex.: o `play-console-mcp` da imagem). Desligado por padrão. |
| `mcp_trusted_redirect_origins` | Hosts de clientes web que podem receber o retorno do OAuth dos servidores MCP (ex.: `openchamber.home.tieuil.com.br`, ou `*.home.tieuil.com.br`). Localhost e o `public_url` já são aceitos. Só HTTPS. |

Modelos e chaves dos provedores não ficam nas opções: são cadastrados na
interface e guardados no banco (as chaves criptografadas com a `salt_key`).

Assinaturas do Claude (Pro/Max) não funcionam aqui: o Claude entra só com
chave de API do Console. Pelos termos da Anthropic, o login da assinatura é
para o Claude Code e os apps da própria Anthropic.

## Primeiro uso

1. Inicie o add-on e pegue a master key no log (ou use a que você definiu).
2. Abra `http://<host>:4000/ui` e entre.
3. Em **Models → LLM Credentials**, cadastre a chave de cada provedor uma vez.
4. Em **Models → Add Model**, adicione os modelos escolhendo o provedor e a
   credencial. Para o Ollama do nitro5, use o provedor Ollama com a base
   `http://192.168.31.219:11434`. Dá para usar wildcard (ex.: `anthropic/*`)
   para liberar todos os modelos de um provedor de uma vez.
5. Em **Virtual Keys**, crie uma chave por app (dá para limitar modelos e
   orçamento por chave).
6. Teste:

   ```bash
   curl http://<host>:4000/v1/chat/completions \
     -H "Authorization: Bearer sk-<chave-virtual>" \
     -H "Content-Type: application/json" \
     -d '{"model": "ollama/qwen3:4b", "messages": [{"role": "user", "content": "oi"}]}'
   ```

## Login com Authelia (SSO)

1. No Authelia, cadastre o cliente `litellm` (veja a seção de OpenID Connect
   no DOCS do add-on do Authelia) com o redirect
   `<public_url>/sso/callback`.
2. Preencha `public_url`, `sso_issuer`, `sso_client_id` e `sso_client_secret`
   e reinicie. A interface passa a mostrar o login pelo Authelia.
3. Quem entra pelo SSO é criado como usuário comum. Para virar admin, um
   admin muda o papel em **Internal Users** (ou com a master key:
   `POST /user/update` com `{"user_id": "<usuario>", "user_role": "proxy_admin"}`).

Com o SSO ligado, o login da interface por usuário e senha (inclusive com a
master key) fica desligado e a tela de login vai direto para o provedor. Se o
provedor estiver fora do ar, esvazie `sso_client_id` e reinicie: o login por
senha volta. A master key continua valendo na API.

A versão gratuita do LiteLLM cria no máximo 5 usuários pelo SSO.

## Usando no OpenCode

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "litellm": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "LiteLLM",
      "options": {
        "baseURL": "http://<host>:4000/v1",
        "apiKey": "sk-<chave-virtual>"
      },
      "models": {
        "anthropic/claude-sonnet-5-5": {},
        "ollama/qwen3:4b": {}
      }
    }
  }
}
```

## Servidores MCP com conta por usuário

Padrão para MCP remotos com OAuth próprio (Cloudflare e afins): cada cliente
autentica com a própria conta no serviço e o LiteLLM só controla o acesso e
registra quem usou o quê. O token do serviço não fica guardado no LiteLLM.

Cadastre o servidor (UI em **MCP Servers** ou `POST`/`PUT /v1/mcp/server` com a
master key) com:

- `url`: endpoint oficial do MCP; `transport`: `http`
- `auth_type`: `oauth_delegate`
- `dcr_bridge`: `true`
- `credentials.client_id` / `credentials.client_secret`: um cliente OAuth
  registrado no serviço com o redirect `<public_url>/callback`. Se o serviço
  aceitar registro dinâmico, faça `POST <issuer>/register` com
  `{"redirect_uris": ["<public_url>/callback"], "grant_types":
  ["authorization_code","refresh_token"], "token_endpoint_auth_method":
  "client_secret_post"}`.
- `credentials.scopes`: só os escopos que vai usar. O `PUT` troca o bloco
  `credentials` inteiro, então mande `client_id`, `client_secret` e `scopes`
  juntos.

Sem esse cliente, o LiteLLM repassa o registro de cada cliente direto ao
serviço (modo "relay"). Aí o login no LiteLLM é pulado e o serviço devolve o
`iss` dele ao cliente, que recusa com "Issuer mismatch (RFC 9207)". Com o
cliente compartilhado, a volta passa pelo `/callback` do LiteLLM. O segredo
de um registro dinâmico pode vencer (o da Cloudflare dura ~90 dias); quando
vencer, registre de novo e atualize o servidor.

Limite os escopos. A lista de escopos concedidos vai cifrada dentro da
credencial que o cliente manda no `Authorization` de cada chamada; o LiteLLM
recusa credenciais acima de 12 KB ("the upstream token is too large to seal")
e o Nginx Proxy Manager recusa linhas de cabeçalho acima de 8 KB. Na
Cloudflare, aprovar todos os 405 escopos (~8 KB de lista) estoura os dois;
fique por volta de 150 escopos no máximo. Os clientes que não pedem escopo
(OpenCode, OpenChamber) recebem os de `credentials.scopes`; na tela de
consentimento do serviço, não acrescente outros.

Fluxo: o cliente conecta em `<public_url>/<servidor>/mcp`, recebe 401 e abre o
navegador. A pessoa entra no LiteLLM (SSO), depois no serviço, escolhe a conta
e autoriza. O cliente guarda uma credencial que junta as duas identidades.
Precisa de `public_url` preenchido e de login no navegador. Cada pessoa usa
um usuário do LiteLLM, e cada cliente pode conectar uma conta diferente.

No OpenCode, sem `headers` (a chave virtual não vai junto):

```json
"cloudflare": {
  "type": "remote",
  "url": "https://<public_url>/cloudflare/mcp"
}
```

Depois autentique: `opencode mcp auth cloudflare` na CLI, ou o botão de
conectar o MCP no OpenChamber. O OpenChamber recebe o retorno do OAuth no
próprio endereço web (`https://<openchamber>/api/mcp/oauth/<servidor>/callback`),
então o host dele precisa estar em `mcp_trusted_redirect_origins`; sem isso o
LiteLLM responde "redirect_uri origin ... does not match the proxy origin".

Em uso: `cloudflare` → `https://mcp.cloudflare.com/mcp` (cliente registrado
em 2026-12-23, segredo vence por volta de 2027-03-23). Escopos: `offline_access`,
`user:read`, `account:read`; DNS e zonas com leitura e escrita (`dns`, `zone`,
`zone-settings`, `zone-dns-settings`, `ssl-and-certificates`, `cache`,
`cache-settings`, `page-rules`, `transform-rules`, `zone-transform-rules`);
analytics e logs só leitura (`analytics`, `account-analytics`, `logs`,
`zone-observability`).

Em uso: `sentry` → `https://mcp.sentry.dev/mcp` (sentry.io; cliente registrado
em 2026-12-23, segredo vence por volta de 2027-03-23). Escopos: todos os 9
que o servidor oferece (`org:read`, `project:write`, `team:write`,
`event:write`, `alerts:write`, `dashboard:read`/`write`,
`saved_query:read`/`write`).

## MCP com conta compartilhada (Play Console)

Quando o serviço não tem OAuth por usuário, o servidor MCP usa uma credencial
só (a sua) e o LiteLLM controla quem chega nele. O servidor fica sem
`allow_all_keys`, e só os times ou chaves que você liberar enxergam as
ferramentas.

O Google Play Console não tem MCP oficial. A imagem traz o
[`play-console-mcp`](https://github.com/OrellBuehler/play-console-mcp)
(`/usr/local/bin/play-console-mcp`), que roda como stdio dentro do add-on:

1. Ligue `mcp_stdio` e reinicie.
2. No Google Cloud, habilite a Google Play Android Developer API e a Google
   Play Developer Reporting API, crie uma conta de serviço e baixe a chave
   JSON. No Play Console, em **Users and permissions**, convide o e-mail da
   conta de serviço com as permissões das ferramentas que vai usar.
3. Salve a chave em `/addon_configs/08ac8ee6_litellm/play-console/service-account.json`
   (`/config/play-console/service-account.json` dentro do add-on).
4. Cadastre o servidor `play_console` (transport `stdio`, command
   `/usr/local/bin/play-console-mcp`) com `env`:
   `GOOGLE_SERVICE_ACCOUNT_KEY_PATH=/config/play-console/service-account.json`,
   `GOOGLE_PLAY_PACKAGE_NAME=<pacote>` e, para escrita,
   `GOOGLE_PLAY_ALLOW_WRITES=true`. `GOOGLE_PLAY_ALLOW_DESTRUCTIVE` (uploads,
   reembolsos, exclusões, usuários) fica desligado.
5. Crie um time (ex.: `play-console`) com permissão só para esse servidor e
   coloque nele as chaves que podem usar.

No OpenCode, a chave do time vai no header:

```json
"play_console": {
  "type": "remote",
  "url": "https://<public_url>/play_console/mcp",
  "headers": { "x-litellm-api-key": "Bearer {file:~/.config/opencode/secrets/<chave>}" }
}
```

Em uso: `play_console` com o pacote `com.tiago.lume`, leitura e escrita, time
`play-console`.

## Ollama no nitro5

O firewall do nitro5 (regra `ollama-lan`) só libera o IP do Home Assistant;
como o add-on sai pelo IP do host, ele já é aceito. Os pedidos passam pela fila
de GPU de lá, então rodam um de cada vez.

## Atualizando o Postgres

O banco é criado pela versão do Postgres da imagem (17). Se uma versão futura
do add-on trocar a versão principal do Postgres, o add-on recusa iniciar com o
banco antigo em vez de corrompê-lo; nesse caso será preciso exportar e
importar os dados (`pg_dump`/`psql`).
