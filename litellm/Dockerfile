FROM ghcr.io/berriai/litellm:v1.113.3

# Postgres roda dentro do proprio container, em vez do segundo container do
# docker-compose oficial: e o banco que guarda chaves virtuais, modelos
# cadastrados na interface e o historico de gastos. su-exec roda o Postgres
# como o usuario nonroot da imagem (o Postgres se recusa a rodar como root).
USER root
RUN apk add --no-cache postgresql-17 postgresql-17-client su-exec

ENV TZ=America/Bahia \
    LITELLM_TELEMETRY=False \
    STORE_MODEL_IN_DB=True

COPY run.sh litellm.yaml /
RUN chmod +x /run.sh

ENTRYPOINT ["/run.sh"]
