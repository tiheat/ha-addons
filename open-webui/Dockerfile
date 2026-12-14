FROM ghcr.io/open-webui/open-webui:v0.14.0-slim

# Dados (banco SQLite, uploads, cache de modelos de embedding e a chave
# secreta) no volume persistente /data do add-on, que entra nos backups.
ENV TZ=America/Bahia \
    DATA_DIR=/data \
    WEBUI_SECRET_KEY_FILE=/data/.webui_secret_key \
    HF_HOME=/data/cache/embedding/models \
    ENABLE_OLLAMA_API=false

COPY run.sh comfyui-workflow.json comfyui-nodes.json /
RUN chmod +x /run.sh

CMD ["/run.sh"]
