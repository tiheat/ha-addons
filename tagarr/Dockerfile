FROM alpine:3.22

# mkvtoolnix: mkvmerge (le as faixas) e mkvpropedit (edita o cabecalho sem remux).
RUN apk add --no-cache python3 mkvtoolnix tzdata

ENV TZ=America/Bahia \
    PYTHONUNBUFFERED=1

COPY tagarr.py /tagarr.py

CMD ["python3", "/tagarr.py"]
