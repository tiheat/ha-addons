FROM debian:trixie-slim

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Debian (glibc): os binarios que o mise baixa sao builds glibc. Do apt vem
# so o necessario: bash, certificados, curl (mise/apt), ffmpeg (audio dos
# clipes do Frigate), tzdata/locales-all (America/Bahia e UTF-8).
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      bash ca-certificates curl ffmpeg locales-all tzdata \
 && rm -rf /var/lib/apt/lists/*

# mise em versao fixa (o instalador confere o checksum do binario).
ARG MISE_VERSION=v2026.12.16
RUN curl -fsSL https://mise.run \
      | MISE_VERSION="$MISE_VERSION" MISE_INSTALL_PATH=/usr/local/bin/mise sh \
 && mise --version

# Python e uv do mise.toml, instalados uma vez em /usr/local/share/mise.
COPY mise.toml /etc/mise/config.toml
ENV MISE_SYSTEM_PACKAGES_SUDO=false
RUN MISE_DATA_DIR=/tmp/mise-build MISE_CACHE_DIR=/tmp/mise-cache \
      mise install --system \
 && rm -rf /tmp/mise-build /tmp/mise-cache \
 && mise exec -- python --version \
 && mise exec -- uv --version

ENV TZ=America/Bahia \
    LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN mise exec -- uv sync --frozen --no-dev

COPY run.sh /run.sh
RUN chmod +x /run.sh

CMD ["/run.sh"]
