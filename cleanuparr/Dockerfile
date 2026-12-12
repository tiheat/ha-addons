FROM ghcr.io/cleanuparr/cleanuparr:2.11.3

# Roda como root (PUID/PGID 0): os downloads do qBittorrent em /media pertencem
# ao root, e com outro usuario a limpeza de orfaos nao consegue apagar os
# arquivos. O entrypoint oficial so troca de usuario quando PUID/PGID != 0.
ENV TZ=America/Sao_Paulo \
    PUID=0 \
    PGID=0
