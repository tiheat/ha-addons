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

## Opções

| Opção | Para que serve |
| --- | --- |
| `master_key` | Chave de administrador (`sk-...`). Vazia, uma é gerada no primeiro início e aparece no log do add-on. |
| `ui_username` / `ui_password` | Login da interface. Vazios, usuário `admin` e senha igual à master key. |
| `public_url` | Endereço público do LiteLLM (ex.: `https://litellm.home.tieuil.com.br`). Necessário para o SSO. |
| `sso_issuer` | Endereço do provedor OIDC (ex.: `https://auth.home.tieuil.com.br`). |
| `sso_client_id` / `sso_client_secret` | Cliente cadastrado no provedor. Com `sso_client_id` vazio, o SSO fica desligado. |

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

## Ollama no nitro5

O firewall do nitro5 (regra `ollama-lan`) só libera o IP do Home Assistant;
como o add-on sai pelo IP do host, ele já é aceito. Os pedidos passam pela fila
de GPU de lá, então rodam um de cada vez.

## Atualizando o Postgres

O banco é criado pela versão do Postgres da imagem (17). Se uma versão futura
do add-on trocar a versão principal do Postgres, o add-on recusa iniciar com o
banco antigo em vez de corrompê-lo; nesse caso será preciso exportar e
importar os dados (`pg_dump`/`psql`).
