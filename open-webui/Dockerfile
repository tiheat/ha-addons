# check=skip=SecretsUsedInArgOrEnv
# WEBUI_SECRET_KEY_FILE e o caminho do arquivo da chave, nao a chave: o BuildKit
# acusa so pelo nome da variavel.
FROM ghcr.io/open-webui/open-webui:v0.14.0

# Dados (banco SQLite, uploads, cache de modelos de embedding e a chave
# secreta) no volume persistente /data do add-on, que entra nos backups.
ENV TZ=America/Bahia \
    DATA_DIR=/data \
    WEBUI_SECRET_KEY_FILE=/data/.webui_secret_key \
    HF_HOME=/data/cache/embedding/models \
    ENABLE_OLLAMA_API=false \
    ENABLE_FORWARD_USER_INFO_HEADERS=true \
    FORWARD_SESSION_INFO_HEADER_CHAT_ID=X-OpenWebUI-Session-Id

# O ID de cada conversa vai para o LiteLLM em X-OpenWebUI-Session-Id. O
# LiteLLM le qualquer cabecalho x-<nome>-session-id como a sessao da conversa
# e repassa aos provedores que exigem uma (o OpenCode Go recusa pedidos sem
# x-opencode-session).

COPY run.sh comfyui-workflow.json comfyui-nodes.json /
RUN chmod +x /run.sh

CMD ["/run.sh"]
