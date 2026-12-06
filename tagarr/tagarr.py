"""Tagarr: corrige a etiqueta de idioma das faixas em portugues do Brasil em MKVs.

Muitos releases brasileiros (e a Crunchyroll) marcam legendas e audios em
portugues do Brasil so como `por` / `pt`, portugues generico. Bazarr, Lingarr e
Jellyfin entendem isso como portugues de Portugal e tratam o arquivo como "sem
pt-BR". O Tagarr reescreve so o cabecalho do MKV (mkvpropedit, sem remux) para
`pt-BR` e poe "Brasil" no nome da faixa (o ffprobe do Bazarr ignora o idioma
BCP47 e Bazarr/Lingarr reconhecem pt-BR pelo nome) quando ha evidencia clara de
que a faixa e brasileira:

1. o nome da faixa indica Brasil (Brasil, Brazil, PT-BR, Brazilian, pob); ou
2. e uma legenda da Crunchyroll (que so distribui portugues do Brasil); ou
3. outra faixa do mesmo arquivo e explicitamente pt-BR.

Faixas ou arquivos com qualquer sinal de portugues de Portugal nunca sao
alterados pela regra 3, e faixas com esse sinal no nome nunca sao alteradas.

Entradas:
- POST /webhook: webhook "On Import"/"On Upgrade" do Sonarr e do Radarr.
- POST /scan {"path": "<pasta ou arquivo>"}: varre manualmente.
- GET /health.
Depois de alterar um arquivo vindo do webhook, pede ao Bazarr para reler o disco
da serie/filme, para ele reconhecer o pt-BR na hora.
"""
import json
import logging
import os
import queue
import re
import subprocess
import sys
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OPTIONS = json.load(open(os.environ.get("TAGARR_OPTIONS", "/data/options.json"), encoding="utf-8"))
DRY_RUN = bool(OPTIONS.get("dry_run", False))
BAZARR_URL = (OPTIONS.get("bazarr_url") or "").rstrip("/")
BAZARR_KEY = OPTIONS.get("bazarr_api_key") or ""
PORT = int(os.environ.get("TAGARR_PORT", "8787"))

BR_HINT = re.compile(r"bra[sz]il|pt[-_ ]?br\b|\bpob\b", re.I)
PT_PT_HINT = re.compile(r"portugal|pt[-_ ]?pt\b|europe|lusitan", re.I)
CR_HINT = re.compile(r"crunchyroll|\bcr\b", re.I)
BRAZIL_WORD = re.compile(r"bra[sz]il", re.I)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
log = logging.getLogger("tagarr")
jobs = queue.Queue()


def tracks_of(path):
    out = subprocess.run(["mkvmerge", "-J", path], capture_output=True, text=True, timeout=120)
    if out.returncode not in (0, 1):  # 1 = avisos
        raise RuntimeError(f"mkvmerge -J falhou ({out.returncode}): {out.stderr.strip() or out.stdout[:300]}")
    return json.loads(out.stdout).get("tracks", [])


def ietf(track):
    p = track.get("properties", {})
    return p.get("language_ietf") or p.get("language") or ""


def is_generic_portuguese(track):
    p = track.get("properties", {})
    return p.get("language") == "por" and ietf(track) in ("por", "pt", "")


def br_name(kind, name):
    """Nome da faixa com "Brasil", ou None se ja tiver.

    O ffprobe usado pelo Bazarr ignora o idioma BCP47 do Matroska e so ve `por`;
    Bazarr e Lingarr reconhecem pt-BR pelo nome da faixa (brasil, brazil...).
    Para audio, "PT-BR" no nome ja basta para o Bazarr.
    """
    if BRAZIL_WORD.search(name) or (kind == "audio" and BR_HINT.search(name)):
        return None
    return f"{name} (Brasil)" if name else "Português (Brasil)"


def plan_changes(tracks):
    """Devolve [(numero, tipo, nome atual, novo nome ou None, motivo, mudar idioma)]."""
    names = {t["id"]: t.get("properties", {}).get("track_name") or "" for t in tracks}
    file_is_br = any(ietf(t) == "pt-BR" or (t.get("properties", {}).get("language") == "por" and BR_HINT.search(names[t["id"]]))
                     for t in tracks)
    file_has_pt_pt = any(ietf(t) == "pt-PT" or PT_PT_HINT.search(names[t["id"]]) for t in tracks)
    changes = []
    for t in tracks:
        if t.get("type") not in ("subtitles", "audio"):
            continue
        name = names[t["id"]]
        number = t["properties"]["number"]
        if ietf(t) == "pt-BR":
            new_name = br_name(t["type"], name)
            if new_name:
                changes.append((number, t["type"], name, new_name, "ja e pt-BR, falta Brasil no nome", False))
            continue
        if not is_generic_portuguese(t) or PT_PT_HINT.search(name):
            continue
        if BR_HINT.search(name):
            reason = "nome indica Brasil"
        elif t["type"] == "subtitles" and CR_HINT.search(name):
            reason = "legenda da Crunchyroll"
        elif file_is_br and not file_has_pt_pt:
            reason = "outra faixa do arquivo e pt-BR"
        else:
            continue
        changes.append((number, t["type"], name, br_name(t["type"], name), reason, True))
    return changes


def fix_file(path):
    """Corrige um MKV; devolve True se alterou."""
    if not path.lower().endswith(".mkv") or not os.path.isfile(path):
        return False
    changes = plan_changes(tracks_of(path))
    if not changes:
        return False
    for number, kind, name, new_name, reason, set_lang in changes:
        log.info("%s %s #%d %r -> %s%s (%s): %s", "simulado" if DRY_RUN else "corrigindo", kind, number, name,
                 "pt-BR" if set_lang else "", f" nome {new_name!r}" if new_name else "", reason, os.path.basename(path))
    if DRY_RUN:
        return False
    cmd = ["mkvpropedit", path]
    for number, _kind, _name, new_name, _reason, set_lang in changes:
        cmd += ["--edit", f"track:@{number}"]
        if set_lang:
            cmd += ["--set", "language=pt-BR"]
        if new_name:
            cmd += ["--set", f"name={new_name}"]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if out.returncode not in (0, 1):
        raise RuntimeError(f"mkvpropedit falhou ({out.returncode}): {out.stdout.strip()} {out.stderr.strip()}")
    return True


def bazarr_rescan(kind, arr_id):
    if not (BAZARR_URL and BAZARR_KEY and arr_id):
        return
    path, field = ("/api/series", "seriesid") if kind == "series" else ("/api/movies", "radarrid")
    data = urllib.parse.urlencode({field: arr_id, "action": "scan-disk"}).encode()
    req = urllib.request.Request(BAZARR_URL + path, data=data, method="PATCH", headers={"X-API-KEY": BAZARR_KEY})
    try:
        urllib.request.urlopen(req, timeout=60)
        log.info("Bazarr: releitura do disco pedida (%s %s)", kind, arr_id)
    except Exception as e:
        log.warning("Bazarr: falha ao pedir releitura (%s %s): %s", kind, arr_id, e)


def scan(root):
    files = [root] if os.path.isfile(root) else sorted(
        os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs if f.lower().endswith(".mkv"))
    log.info("varrendo %d MKVs em %s", len(files), root)
    changed = 0
    for f in files:
        try:
            changed += fix_file(f)
        except Exception as e:
            log.error("%s: %s", f, e)
    log.info("varredura de %s: %d arquivo(s) corrigido(s)", root, changed)


def worker():
    while True:
        job = jobs.get()
        try:
            if job["kind"] == "scan":
                scan(job["path"])
            elif fix_file(job["path"]):
                bazarr_rescan(job["kind"], job["arr_id"])
        except Exception as e:
            log.error("%s: %s", job.get("path"), e)


def jobs_from_webhook(payload):
    event = payload.get("eventType")
    if event == "Test":
        log.info("webhook de teste recebido (%s)", payload.get("instanceName", "?"))
        return []
    if event != "Download":
        return []
    if "series" in payload:
        series = payload["series"]
        files = payload.get("episodeFiles") or [payload.get("episodeFile") or {}]
        return [{"kind": "series", "arr_id": series.get("id"),
                 "path": f.get("path") or os.path.join(series.get("path", ""), f.get("relativePath", ""))}
                for f in files if f]
    if "movie" in payload:
        movie, f = payload["movie"], payload.get("movieFile") or {}
        return [{"kind": "movie", "arr_id": movie.get("id"),
                 "path": f.get("path") or os.path.join(movie.get("folderPath", ""), f.get("relativePath", ""))}]
    return []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True, "na_fila": jobs.qsize(), "dry_run": DRY_RUN})
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self.reply(400, {"error": "JSON invalido"})
        if self.path == "/webhook":
            new = jobs_from_webhook(payload)
            for j in new:
                jobs.put(j)
            return self.reply(200, {"enfileirados": len(new)})
        if self.path == "/scan" and payload.get("path"):
            jobs.put({"kind": "scan", "path": payload["path"]})
            return self.reply(202, {"enfileirado": payload["path"]})
        self.reply(404, {"error": "not found"})


def main():
    threading.Thread(target=worker, daemon=True).start()
    if OPTIONS.get("scan_on_start"):
        for p in OPTIONS.get("scan_paths") or []:
            jobs.put({"kind": "scan", "path": p})
    log.info("Tagarr escutando na porta %d%s", PORT, " (simulacao: nada sera alterado)" if DRY_RUN else "")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
