FROM ghcr.io/berriai/litellm:v1.113.3

# Postgres roda dentro do proprio container, em vez do segundo container do
# docker-compose oficial: e o banco que guarda chaves virtuais, modelos
# cadastrados na interface e o historico de gastos. su-exec roda o Postgres
# como o usuario nonroot da imagem (o Postgres se recusa a rodar como root).
#
# A imagem usa o OpenSSL 4 e proibe o OpenSSL 3 (!libssl3 e !libcrypto3 no
# /etc/apk/world), mas o Postgres do Wolfi e linkado com libssl.so.3. As duas
# versoes tem sonames diferentes (libssl.so.3 e .so.4) e convivem: o LiteLLM
# continua no OpenSSL 4. ecpg-17 vai explicito porque, sem ele, o apk escolhe
# o ecpg da versao mais nova do Postgres, que conflita com o 17.
USER root
RUN sed -i -e '/^!libssl3$/d' -e '/^!libcrypto3$/d' /etc/apk/world \
    && apk add --no-cache postgresql-17 postgresql-17-client ecpg-17 su-exec

ENV TZ=America/Bahia \
    LITELLM_TELEMETRY=False \
    STORE_MODEL_IN_DB=True

COPY run.sh litellm.yaml /
RUN chmod +x /run.sh

ENTRYPOINT ["/run.sh"]
