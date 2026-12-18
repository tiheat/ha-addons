FROM redis:8.12.2-alpine

# jq le as opcoes do add-on (/data/options.json); a imagem nao tem Python.
RUN apk add --no-cache jq

ENV TZ=America/Bahia

COPY run.sh /run.sh
RUN chmod +x /run.sh

ENTRYPOINT ["/run.sh"]
