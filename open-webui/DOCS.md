# Open WebUI

Empacota o [Open WebUI](https://github.com/open-webui/open-webui) — interface
de chat no navegador — como add-on, a partir da imagem oficial
`ghcr.io/open-webui/open-webui` (variante completa: modelo de embedding local
para busca em documentos e conversão de áudio antes da transcrição).

O Open WebUI não roda modelos: o texto vem do LiteLLM e as imagens do ComfyUI.

## Onde ficam os dados

Tudo no volume persistente `/data` do add-on, incluído nos backups do Home
Assistant (o add-on para durante o backup para o banco sair consistente):

| Caminho | Conteúdo |
| --- | --- |
| `/data/webui.db` | Banco SQLite (usuários, conversas, configurações) |
| `/data/uploads` | Arquivos enviados nas conversas |
| `/data/cache` | Modelos de embedding baixados sob demanda (busca em documentos) |
| `/data/.webui_secret_key` | Chave que assina as sessões; gerada no primeiro início |

## Opções

| Opção | Para que serve |
| --- | --- |
| `public_url` | Endereço público (ex.: `https://chat.home.tieuil.com.br`). Necessário para o login OIDC. |
| `oidc_issuer` | Endereço do provedor (ex.: `https://auth.home.tieuil.com.br`). |
| `oidc_client_id` / `oidc_client_secret` | Cliente cadastrado no provedor, com redirect `<public_url>/oauth/oidc/callback`. Vazio, vale o login local do Open WebUI. |
| `oidc_provider_name` | Nome no botão de login. |
| `admin_groups` | Grupos do provedor que entram como admin (padrão `admins`). |
| `allowed_groups` | Outros grupos que podem entrar, como usuários comuns. Quem não está em nenhum dos dois é recusado. |
| `litellm_url` / `litellm_api_key` | Conexão com o LiteLLM (ex.: `http://08ac8ee6-litellm:4000/v1` e uma chave virtual). **Só no primeiro início.** |
| `task_model` | Modelo das tarefas internas (títulos, prompt das imagens), ex.: `anthropic/claude-haiku-4-5`. **Só no primeiro início.** |
| `comfyui_url` / `comfyui_checkpoint` | ComfyUI para gerar imagens (ex.: `http://192.168.31.219:8188`) e o modelo. **Só no primeiro início.** |

As opções marcadas "só no primeiro início" alimentam o banco do Open WebUI na
primeira vez; depois, mude em **Admin Settings → Connections** e **→ Images**.
As de login valem a cada início.

## Login com Authelia

Com OIDC configurado, o formulário de senha e o cadastro local ficam
desligados e a página de login vai direto para o provedor. Os papéis seguem a
claim `groups` a cada login.

No `configuration.yml` do Authelia, o cliente fica assim (o segredo vai como
hash PBKDF2):

```yaml
      - client_id: openwebui
        client_name: Open WebUI
        client_secret: '$pbkdf2-sha512$...'
        public: false
        authorization_policy: admins
        consent_mode: implicit
        require_pkce: true
        pkce_challenge_method: S256
        redirect_uris:
          - https://chat.<dominio>/oauth/oidc/callback
        scopes: [openid, profile, email, groups]
        grant_types: [authorization_code]
        response_types: [code]
        token_endpoint_auth_method: client_secret_basic
```

## Imagens

Com o ComfyUI configurado, peça uma imagem no chat pelo botão **Imagem** (ou
"gere uma imagem de..."): o modelo de tarefas transforma o pedido num prompt
em inglês e o ComfyUI gera. No nitro5, o ComfyUI pega a GPU emprestada da fila,
então uma imagem pode esperar uma transcrição ou um chat terminarem.

O workflow e o mapeamento dos nós (prompt no nó 6, negativo no 7, modelo no
4, tamanho no 5, passos e seed no 3) vêm de `comfyui-workflow.json` e
`comfyui-nodes.json` no primeiro início. A imagem só é gerada quando a opção
**Imagem** está ligada na conversa: o modelo de chat recebe a ferramenta
`generate_image` e decide chamá-la.

## Nginx Proxy Manager

Publique `http://08ac8ee6-open-webui:8080` com **WebSockets** ligado e sem o
snippet do Authelia (o login já passa por ele via OIDC).
