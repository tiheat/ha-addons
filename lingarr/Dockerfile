FROM ghcr.io/lingarr-translate/lingarr:1.5.0

# jq le as opcoes do add-on em /data/options.json.
RUN apt-get update \
    && apt-get install -y --no-install-recommends jq \
    && rm -rf /var/lib/apt/lists/*

# A imagem guarda tudo em /app/config (declarado como VOLUME); apontando cada
# arquivo para o volume persistente /data, banco, chaves e o ffmpeg baixado
# pelo Lingarr sobrevivem a restart, rebuild e update e entram nos backups.
ENV TZ=America/Bahia \
    ASPNETCORE_URLS=http://+:9876 \
    DB_CONNECTION=sqlite \
    SQLITE_DB_PATH=/data/lingarr.db \
    DB_HANGFIRE_SQLITE_PATH=/data/Hangfire.db \
    ENCRYPTION_KEYS=/data/keys \
    FFMPEG_PATH=/data/ffmpeg \
    MAX_CONCURRENT_JOBS=1

COPY run.sh /run.sh
RUN chmod +x /run.sh

ENTRYPOINT ["/run.sh"]
