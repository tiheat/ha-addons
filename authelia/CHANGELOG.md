# Changelog

## 4.39.28.3
- Versão numérica de quatro partes (`4.39.28.3`), equivalente à revisão
  `4.39.28-3`: o Home Assistant lê sufixos `-N` como pré-release semver e
  desabilita o botão de atualizar. O conteúdo da imagem não muda.

## 4.39.28-3
- Imagem pronta no GHCR (`ghcr.io/tiheat/authelia`), publicada pelo CI: o Home
  Assistant baixa a imagem em vez de compilar o add-on no host.

## 4.39.28-2

- Provedor OpenID Connect: quando o `configuration.yml` tem a seção
  `identity_providers`, o add-on gera `secrets/oidc_hmac` e
  `secrets/oidc_jwks.pem` e liga o filtro de template para a chave de
  assinatura ser lida do arquivo.

## 4.39.28-1

- Senha do notificador SMTP lida de `secrets/smtp_password`, quando o arquivo
  existir.

## 4.39.28

- Primeira versao: Authelia 4.39.28 com login por passkey, usuarios em
  arquivo, SQLite e segredos gerados na primeira inicializacao.
