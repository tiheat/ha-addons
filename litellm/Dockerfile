FROM ghcr.io/berriai/litellm:v1.115.0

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

# MCP do Google Play Console (stdio), rodado pelo proprio LiteLLM quando a
# opcao mcp_stdio esta ligada. Binario estatico da release, conferido pelo
# SHA256SUMS publicado com ela.
ARG TARGETARCH
ARG PLAY_CONSOLE_MCP_VERSION=0.8.1
RUN python - <<'PY'
import hashlib, os, urllib.request
arch = {"amd64": "x64", "arm64": "arm64"}[os.environ["TARGETARCH"]]
version = os.environ["PLAY_CONSOLE_MCP_VERSION"]
sha256 = {
    "x64": "e3f9f3c21cc798d1fedf070204e354b290ae98f795831837a565bd69669c1b19",
    "arm64": "714843ed8cf850949960c137db505d2ca6a08cffd334bdc9be5fd31209217df0",
}[arch]
url = f"https://github.com/OrellBuehler/play-console-mcp/releases/download/v{version}/play-console-mcp-linux-{arch}"
data = urllib.request.urlopen(url, timeout=120).read()
if hashlib.sha256(data).hexdigest() != sha256:
    raise SystemExit(f"checksum mismatch for {url}")
dest = "/usr/local/bin/play-console-mcp"
with open(dest, "wb") as f:
    f.write(data)
os.chmod(dest, 0o755)
PY

COPY run.sh litellm.yaml /
RUN chmod +x /run.sh

ENTRYPOINT ["/run.sh"]
