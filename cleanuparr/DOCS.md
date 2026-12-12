# Cleanuparr

Empacota o [Cleanuparr](https://github.com/Cleanuparr/Cleanuparr) — remove
downloads travados, lentos, indesejados e órfãos do Sonarr, do Radarr e do
cliente de torrent — como add-on, a partir da imagem oficial
`ghcr.io/cleanuparr/cleanuparr`.

A diferença para o add-on da comunidade é a pasta de mídia: aqui ela é montada
em `/media`, o mesmo caminho que o qBittorrent e o Sonarr/Radarr informam. Sem
isso o Cleanuparr não enxerga os arquivos e a limpeza de downloads órfãos
(**Download Cleaner → Unlinked/Orphaned**) não consegue apagá-los.

## Onde ficam os dados

Tudo em `/config` dentro do container, que no host é
`/addon_configs/08ac8ee6_cleanuparr` e entra nos backups do Home Assistant:

| Caminho | Conteúdo |
| --- | --- |
| `cleanuparr.db` | Configurações (clientes, *arrs, regras) |
| `users.db` | Usuários da interface |
| `events.db` | Histórico de eventos |
| `logs/` | Logs diários |

O processo roda como root para poder apagar os downloads do qBittorrent, que
pertencem ao root.

## Migrar do add-on da comunidade (alexbelgium)

Os arquivos têm o mesmo formato; basta copiá-los com os dois add-ons parados.

1. Instale este add-on, mas não o inicie.
2. Pare o Cleanuparr antigo (os dois usam a porta 11011).
3. Copie `/addon_configs/db21ed7f_cleanuparr/*` para
   `/addon_configs/08ac8ee6_cleanuparr/` (sem o `cleanuparr.sh`, que é do
   add-on antigo).
4. Inicie este add-on e confira a interface em `http://<host>:11011`.
5. Atualize o proxy reverso para `08ac8ee6-cleanuparr:11011` e desinstale o
   add-on antigo.
