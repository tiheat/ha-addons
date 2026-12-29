# Changelog

## 1.115.0.1
- O login do GitHub Copilot fica em `/data/github_copilot`
  (`GITHUB_COPILOT_TOKEN_DIR`). Antes ficava dentro do container e se perdia a
  cada atualização do add-on.

## 1.115.0
- LiteLLM v1.115.0 (era v1.113.3).

## 1.113.3.6
- Com `mcp_stdio` ligado, o `play-console-mcp` entra na lista de comandos stdio
  permitidos do LiteLLM (`LITELLM_MCP_STDIO_EXTRA_COMMANDS`). Sem isso o
  cadastro do servidor falhava com "not in the allowed commands list".

## 1.113.3.5
- Inclui o `play-console-mcp` 0.8.1 (MCP do Google Play Console, stdio) em
  `/usr/local/bin/play-console-mcp`, com o SHA256 da release conferido no build.
- Opção `mcp_stdio`: liga `LITELLM_ENABLE_MCP_STDIO` para o LiteLLM rodar
  servidores MCP stdio. Desligada por padrão.
- `/config` mapeado (`/addon_configs/<add-on>` no host) para arquivos lidos
  pelos servidores MCP, como a chave da conta de serviço do Play Console.

## 1.113.3.4
- Opção `mcp_trusted_redirect_origins`: hosts de clientes web (ex.: o
  OpenChamber) que podem receber o retorno do OAuth dos servidores MCP
  (`MCP_TRUSTED_REDIRECT_ORIGINS` do LiteLLM).
- DOCS: padrão para servidores MCP com conta por usuário (`oauth_delegate` +
  DCR bridge), com o exemplo da Cloudflare.

## 1.113.3.3
- Versão numérica de quatro partes (`1.113.3.3`), equivalente à revisão
  `1.113.3-3`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 1.113.3-3
- Imagem pronta no GHCR (`ghcr.io/tiheat/litellm`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 1.113.3-2
- Corrige a atualização para 1.113.3-1, que não iniciava ("expected a URL"):
  `public_url` e `sso_issuer` não têm mais valor padrão vazio.
- Com o SSO ligado, a interface só aceita login pelo provedor (o login com
  usuário e senha/master key é desligado) e a tela de login redireciona direto
  para ele. A master key continua valendo na API.

## 1.113.3-1
- Login da interface por OpenID Connect (ex.: Authelia), com PKCE: opções
  `public_url`, `sso_issuer`, `sso_client_id` e `sso_client_secret`.

## 1.113.3
- Primeira versão: LiteLLM 1.113.3 com Postgres 17 embutido (chaves virtuais,
  modelos cadastrados na interface e histórico de gastos em `/data`), modelos
  e credenciais dos provedores gerenciados pela interface e master key gerada
  automaticamente quando não informada.
