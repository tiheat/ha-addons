# Changelog

## 1.113.3-2
- Corrige a atualização para 1.113.3-1, que não iniciava ("expected a URL"):
  `public_url` e `sso_issuer` não têm mais valor padrão vazio.

## 1.113.3-1
- Login da interface por OpenID Connect (ex.: Authelia), com PKCE: opções
  `public_url`, `sso_issuer`, `sso_client_id` e `sso_client_secret`.

## 1.113.3
- Primeira versão: LiteLLM 1.113.3 com Postgres 17 embutido (chaves virtuais,
  modelos cadastrados na interface e histórico de gastos em `/data`), modelos
  e credenciais dos provedores gerenciados pela interface e master key gerada
  automaticamente quando não informada.
