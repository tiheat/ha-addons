FROM debian:trixie-slim

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# Debian (glibc): o servidor do OpenCode embutido no OpenChamber recusa musl,
# e os binarios que o mise baixa sao builds glibc. Do apt vem so o que o mise
# nao cobre: base do sistema, git, ssh, adb e gosu (troca de usuario no modo
# controlado).
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      adb bash ca-certificates curl git gosu less locales-all openssh-client \
      procps sqlite3 tzdata unzip xz-utils \
 && rm -rf /var/lib/apt/lists/*

# mise em versao fixa (o instalador confere o checksum do binario).
ARG MISE_VERSION=v2026.12.11
RUN curl -fsSL https://mise.run \
      | MISE_VERSION="$MISE_VERSION" MISE_INSTALL_PATH=/usr/local/bin/mise sh \
 && mise --version

# Ferramentas do mise.toml, instaladas uma vez em /usr/local/share/mise
# (compartilhado, somente leitura para o usuario sem privilegios). O root do
# build nao precisa de sudo para publicar ali.
COPY mise.toml /etc/mise/config.toml
ENV MISE_SYSTEM_PACKAGES_SUDO=false
RUN MISE_DATA_DIR=/tmp/mise-build MISE_CACHE_DIR=/tmp/mise-cache \
      mise install --system \
 && rm -rf /tmp/mise-build /tmp/mise-cache \
 && mkdir -p /usr/local/lib/docker/cli-plugins \
 && ln -s "$(mise which docker-compose)" /usr/local/lib/docker/cli-plugins/docker-compose \
 && mise exec -- openchamber --version \
 && mise exec -- claude --version \
 && mise exec -- ha --help >/dev/null \
 && mise exec -- docker compose version

# Terminais interativos (terminal do OpenChamber, docker exec) ativam o mise,
# para o mise.toml de cada projeto valer ao entrar na pasta.
RUN echo 'eval "$(mise activate bash)"' >>/etc/bash.bashrc

# Usuario sem privilegios do modo controlado. Root sem senha e nenhum binario
# setuid, para nao haver caminho de volta ao root dentro do container.
RUN useradd -u 1000 -U -d /data/home -M -s /bin/bash openchamber \
 && passwd -l root \
 && find / -xdev -perm -4000 -type f -exec chmod u-s {} + 2>/dev/null; true

ENV TZ=America/Bahia \
    LANG=C.UTF-8

COPY run.sh /run.sh
COPY supervise.sh /usr/local/bin/supervise.sh
RUN chmod +x /run.sh /usr/local/bin/supervise.sh

CMD ["/run.sh"]
