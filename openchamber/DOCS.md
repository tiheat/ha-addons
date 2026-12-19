# OpenChamber

Roda o [OpenChamber](https://docs.openchamber.dev), a interface web do
[OpenCode](https://opencode.ai), sempre ligado no Home Assistant. O OpenChamber
sobe o servidor do OpenCode que vem embutido nele, e o OpenCode usa o
[Claude Code](https://code.claude.com/docs) como motor pelo provider
[Claude Agent](https://opencode.ai/docs/claude-agent/): as chamadas ao modelo
saem do `claude` instalado aqui, com o login do claude.ai, e o OpenCode cuida
das ferramentas, permissões, subagentes e compactação.

A interface responde só na rede interna dos add-ons
(`http://08ac8ee6-openchamber:3000`) e é publicada pelo Nginx Proxy Manager,
atrás do Authelia. Não há ingress: o OpenChamber não funciona em subcaminho.

## Requisitos

- Assinatura do claude.ai (Pro, Max, Team ou Enterprise) ou outra forma de
  login do Claude Code.
- Nginx Proxy Manager e Authelia (add-on deste repositório) para publicar a
  interface.

## Primeiro uso

1. Instale o add-on, defina `ui_password` e inicie. Sem senha o add-on não
   sobe o OpenChamber e avisa no log.
2. Crie o proxy host no Nginx Proxy Manager (abaixo) e abra o endereço. Entre
   pelo Authelia e depois com a `ui_password` (marque "trust this device"
   para não pedir de novo por 7 dias).
3. Faça o login do Claude Code uma vez. Pelo terminal do OpenChamber:

   ```bash
   claude auth login
   ```

   Ou pelo SSH do host:

   ```bash
   sudo docker exec -it -u openchamber $(sudo docker ps -qf name=_openchamber) mise exec -- claude auth login
   ```

   Abra a URL exibida, autorize e cole o código de volta.
4. No OpenChamber, conecte **Claude Agent** (Settings → Providers, ou `/connect`).
   O primeiro início já deixa `claude-agent/opus` como modelo padrão e o
   WebSearch do Claude Code como busca na web
   (`/data/home/.config/opencode/opencode.json`, editável depois).

O login fica em `/data/home/.claude` e sobrevive a reinícios e atualizações.
Se expirar, repita o passo 3.

## Nginx Proxy Manager e Authelia

Proxy host novo:

- **Details**: domínio (ex.: `openchamber.example.com`), scheme `http`,
  forward hostname `08ac8ee6-openchamber`, porta `3000`, **Websockets Support**
  e **Block Common Exploits** ligados. Sem access list.
- **SSL**: o certificado de sempre, com **Force SSL** e HTTP/2.
- **Advanced**:

  ```nginx
  resolver 127.0.0.11 valid=10s ipv6=off;
  include /config/nginx/snippets/authelia.conf;

  location / {
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $http_connection;
    proxy_http_version 1.1;

    # Eventos em tempo real (SSE) e terminal: sem buffer e sem timeout curto.
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
    client_max_body_size 100m;

    include conf.d/include/proxy.conf;
  }
  ```

O snippet do Authelia é o mesmo dos outros hosts protegidos. No Authelia o
host novo cai na regra de `admins` (`*.<domínio>`); não abra para outros grupos,
porque quem entra no OpenChamber tem um terminal no add-on.

A `ui_password` continua obrigatória mesmo atrás do Authelia: a porta 3000 não
é publicada no host, mas qualquer add-on da rede interna a alcança direto, sem
passar pelo proxy. `trusted_proxies` (padrão `172.30.32.0/23`, a rede interna
dos add-ons) faz o OpenChamber ler o IP real do `X-Forwarded-For`, então o
limite de tentativas de senha vale por cliente e não para todos de uma vez.

Só o navegador é suportado: o app móvel e o OpenChamber de outra máquina
(Machines) não passam pelo login do Authelia.

## Modo controlado

| | Controlado (`controlled_mode: true`, padrão) | Livre (`controlled_mode: false`) |
| --- | --- | --- |
| Usuário do processo | `openchamber` (uid 1000) | `root` |
| `/homeassistant`, `/addon_configs`, `/share` | Somente leitura | Leitura e escrita |
| `/media` (com `media_access: true`) | Somente leitura | Leitura e escrita |
| Token do Supervisor (CLI `ha`, API do Core) | Não recebe | Recebe |
| `/data/workspace` (repositórios) | Leitura e escrita | Leitura e escrita |

Tudo (OpenChamber, OpenCode, Claude Code e o terminal) roda com o usuário do
modo. A trava do modo controlado é do sistema operacional: os arquivos
montados pertencem ao root com permissão 644, o processo roda sem privilégios,
sem binários setuid e com a senha do root bloqueada.

Por cima disso o add-on grava a config **gerenciada** do OpenCode
(`/etc/opencode/opencode.json`), que usuário e projetos não sobrescrevem:
políticas `tool.use` negam edição em `/homeassistant`, `/addon_configs`,
`/share` e `/media` e leitura de `secrets.yaml`, e um `AGENTS.md` explica o
modo atual ao agente. Essas políticas valem para as ferramentas de arquivo do
OpenCode, não para comandos de shell: no modo controlado o agente ainda **lê**
a configuração pelo shell, inclusive `secrets.yaml`.

Trocar de modo: mude a opção e reinicie. Arquivos criados pelo root no modo
livre dentro de `/data` voltam para o usuário `openchamber` no próximo início.

## Opções

| Opção | Para que serve |
| --- | --- |
| `controlled_mode` | Liga/desliga o modo controlado (acima). |
| `media_access` | Libera `/media` (gravações do Frigate etc.). Desligada, as políticas gerenciadas bloqueiam leitura e edição ali; o shell ainda alcança a pasta. |
| `ui_password` | Senha da interface do OpenChamber (obrigatória). |
| `trusted_proxies` | Endereços/CIDRs do proxy reverso, separados por vírgula (padrão `172.30.32.0/23`). |
| `public_url` | Endereço público (ex.: `https://openchamber.example.com`), usado nos links de pareamento e QR codes. |

## Ferramentas (mise)

As ferramentas vêm do [mise](https://mise.jdx.dev), com versões fixas em
[`mise.toml`](mise.toml), instaladas no build em
`/usr/local/share/mise/installs` e ativas para todos os processos (config de
sistema em `/etc/mise/config.toml`):

| Grupo | Ferramentas |
| --- | --- |
| Runtime e servidor | `node` 24, `bun`, `openchamber` (com o OpenCode embutido), `claude` |
| Busca e dados | `rg`, `fd`, `jq`, `yq` |
| Git hosts e HA | `gh`, `ha` (CLI do Supervisor, só no modo livre) |
| Docker | `docker`, `docker compose` |
| Python | `python` 3.13, `uv` (`uvx`) |
| Lint | `shellcheck`, `shfmt`, `hadolint`, `yamllint` |
| MCP | `serena` (MCP de código; configure em `opencode.json` com `serena start-mcp-server --context=ide --project-from-cwd`) |

Do sistema (Debian): `git`, `ssh`, `adb`, `sqlite3`, `curl`.

Um `mise.toml` em um projeto de `/data/workspace` soma as ferramentas dele;
`mise install` grava em `/data/home/.local/share/mise` (persistente). O mise da
imagem não instala nada sozinho (`auto_install` desligado). Para atualizar uma
ferramenta da imagem, troque a versão no `mise.toml` e suba a `version` do
`config.yaml`.

### Docker

O add-on pede acesso ao Docker do host (`docker_api`). Para o Supervisor
entregar o socket, desligue o **Modo de proteção** do add-on e use o **modo
livre**. O socket pertence ao root, então o modo controlado não o alcança (o
log avisa se alcançar). Acesso ao Docker equivale a root no host. Para os
containers do Home Assistant e dos add-ons prefira a CLI `ha`.

### adb (Android)

Por rede em qualquer modo (`adb connect <ip>:5555`); por USB só no modo livre.
As chaves ficam em `/data/home/.android`.

## Onde ficam os dados

Tudo em `/data`, incluído nos backups do add-on (backup a frio: o add-on para
durante o backup):

| Caminho | Conteúdo |
| --- | --- |
| `/data/home/.config/openchamber` | Configurações, projetos, temas e notas do OpenChamber |
| `/data/home/.config/opencode` | Config do OpenCode do usuário (modelo padrão, agentes, skills) |
| `/data/home/.local/share/opencode` | Sessões e banco do OpenCode |
| `/data/home/.claude` | Login do Claude Code |
| `/data/home/.local/share/mise` | Ferramentas instaladas por projetos |
| `/data/workspace` | Pasta de trabalho; clone repositórios aqui |
| `/data/opencode_jwt_secret` | Segredo dos logins da interface |

## Atualizando

Nada se atualiza sozinho (OpenChamber, OpenCode, Claude Code e mise). Para
subir de versão, troque a ferramenta no `mise.toml` (o OpenCode acompanha o
`npm:@openchamber/web`) e a `version` no `config.yaml`.
