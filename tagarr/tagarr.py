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
import statistics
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
EXTRACT_ENGLISH = bool(OPTIONS.get("extract_english", True))
CLEAN_MIN_LINES = int(OPTIONS.get("clean_min_lines", 1500))

BR_HINT = re.compile(r"bra[sz]il|pt[-_ ]?br\b|\bpob\b|\bbr\b", re.I)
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


def process_file(path):
    """Corrige as etiquetas e prepara a legenda inglesa limpa; devolve True se alterou o MKV."""
    if not path.lower().endswith(".mkv") or not os.path.isfile(path):
        return False
    tracks = tracks_of(path)
    changes = plan_changes(tracks)
    retagged = fix_tags(path, changes) if changes else False
    if EXTRACT_ENGLISH and not has_pt_br(path, tracks, changes):
        prepare_english_source(path, tracks)
    return retagged


def fix_tags(path, changes):
    """Aplica as mudancas de etiqueta/nome; devolve True se alterou."""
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


# ---------------------------------------------------------------- legenda inglesa de origem
#
# O Lingarr traduz a partir de <video>.en.ass/.srt e, se o arquivo ja existir,
# nao extrai a faixa inglesa de novo. Os Blu-rays de fansub animam letreiros
# quadro a quadro: um episodio de 400 falas vira 58 mil linhas "Dialogue" e o
# Lingarr manda cada uma ao modelo. O Tagarr extrai a melhor faixa inglesa e
# grava a versao sem as linhas de efeito, antes de o Lingarr chegar.

TEXT_CODECS = {"S_TEXT/ASS": ".ass", "S_TEXT/SSA": ".ass", "S_TEXT/UTF8": ".srt"}
NOT_DIALOGUE = re.compile(r"sign|song|forced|comment|karaoke", re.I)
ASS_TAG = re.compile(r"\{[^}]*\}")
ASS_DRAW = re.compile(r"\\p[1-9]")
PT_BR_EXTERNAL = (".pt-br.", ".pt-BR.", ".pb.", ".pob.")


def has_pt_br(path, tracks, changes):
    """O arquivo ja tem audio ou legenda pt-BR (embutida, recem-corrigida ou externa)?"""
    if any(set_lang for *_rest, set_lang in changes):
        return True
    for t in tracks:
        name = t.get("properties", {}).get("track_name") or ""
        if t.get("type") in ("audio", "subtitles") and (
                ietf(t) == "pt-BR" or (t.get("properties", {}).get("language") == "por" and BRAZIL_WORD.search(name))):
            return True
    base = os.path.splitext(os.path.basename(path))[0]
    folder = os.path.dirname(path)
    return any(f.startswith(base) and any(tag in f for tag in PT_BR_EXTERNAL) for f in os.listdir(folder))


def best_english_track(tracks):
    candidates = []
    for t in tracks:
        p = t.get("properties", {})
        if t.get("type") != "subtitles" or p.get("codec_id") not in TEXT_CODECS:
            continue
        if not (p.get("language") == "eng" or ietf(t).startswith("en")) or p.get("forced_track"):
            continue
        name = p.get("track_name") or ""
        if NOT_DIALOGUE.search(name):
            continue
        score = (0 if re.search(r"full|dialog", name, re.I) else 1,
                 1 if re.search(r"honorific", name, re.I) or ietf(t) == "en-JP" else 0,
                 t["id"])
        candidates.append((score, t))
    return min(candidates, key=lambda c: c[0])[1] if candidates else None


def ass_ms(t):
    h, m, s = t.split(":")
    return int((int(h) * 3600 + int(m) * 60 + float(s)) * 1000)


def ass_visible(line):
    parts = line.split(",", 9)
    return ASS_TAG.sub("", parts[9]).replace("\\N", " ").replace("\\n", " ").strip() if len(parts) == 10 else ""


def clean_ass(lines):
    """Remove desenhos, linhas-relampago, estilos de efeito e camadas repetidas; mantem as falas."""
    dialogue = [l for l in lines if l.startswith("Dialogue:")]
    lengths = {}
    for l in dialogue:
        lengths.setdefault(l.split(",", 4)[3], []).append(len(ass_visible(l)))
    fx_styles = {s for s, v in lengths.items() if len(v) >= 200 and statistics.median(v) <= 3}
    kept, seen = [], set()
    for l in lines:
        if l.startswith("Dialogue:"):
            parts = l.split(",", 9)
            text = ass_visible(l)
            try:
                duration = ass_ms(parts[2]) - ass_ms(parts[1])
            except (ValueError, IndexError):
                duration = 1000
            key = (parts[1], parts[2], text)
            if (not text or ASS_DRAW.search(parts[9] if len(parts) == 10 else "") or duration < 150
                    or (len(text) <= 2 and duration < 500) or parts[3] in fx_styles or key in seen):
                continue
            seen.add(key)
        kept.append(l)
    return kept


def clean_ass_file(path):
    """Limpa um .ass grande no lugar (original em .orig); devolve (antes, depois) ou None."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        lines = f.readlines()
    before = sum(1 for l in lines if l.startswith("Dialogue:"))
    if before < CLEAN_MIN_LINES:
        return None
    kept = clean_ass(lines)
    after = sum(1 for l in kept if l.startswith("Dialogue:"))
    if after == before or DRY_RUN:
        return (before, after) if after != before else None
    backup = path + ".orig"
    if not os.path.exists(backup):
        os.replace(path, backup)
    with open(path, "w", encoding="utf-8-sig") as f:
        f.writelines(kept)
    return before, after


def prepare_english_source(path, tracks):
    base = os.path.splitext(path)[0]
    existing = [base + ext for ext in (".en.ass", ".en.srt") if os.path.exists(base + ext)]
    if existing:
        if existing[0].endswith(".ass") and not os.path.exists(existing[0] + ".orig"):
            result = clean_ass_file(existing[0])
            if result:
                log.info("legenda inglesa limpa: %d -> %d linhas: %s", *result, os.path.basename(existing[0]))
        return
    track = best_english_track(tracks)
    if not track:
        return
    p = track["properties"]
    target = base + ".en" + TEXT_CODECS[p["codec_id"]]
    log.info("%s legenda inglesa #%d %r: %s", "simulando extracao da" if DRY_RUN else "extraindo",
             p.get("number"), p.get("track_name") or "", os.path.basename(target))
    if DRY_RUN:
        return
    tmp = target + ".tagarr-tmp"
    out = subprocess.run(["mkvextract", path, "tracks", f"{track['id']}:{tmp}"], capture_output=True, text=True,
                         timeout=1800)
    if out.returncode not in (0, 1) or not os.path.exists(tmp):
        if os.path.exists(tmp):
            os.remove(tmp)
        raise RuntimeError(f"mkvextract falhou ({out.returncode}): {out.stdout.strip()[-300:]} {out.stderr.strip()}")
    if target.endswith(".ass"):
        with open(tmp, encoding="utf-8-sig", errors="replace") as f:
            lines = f.readlines()
        before = sum(1 for l in lines if l.startswith("Dialogue:"))
        if before >= CLEAN_MIN_LINES:
            kept = clean_ass(lines)
            with open(tmp, "w", encoding="utf-8-sig") as f:
                f.writelines(kept)
            log.info("legenda inglesa limpa: %d -> %d linhas", before,
                     sum(1 for l in kept if l.startswith("Dialogue:")))
    os.replace(tmp, target)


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
            changed += process_file(f)
        except Exception as e:
            log.error("%s: %s", f, e)
    log.info("varredura de %s: %d arquivo(s) corrigido(s)", root, changed)


def worker():
    while True:
        job = jobs.get()
        try:
            if job["kind"] == "scan":
                scan(job["path"])
            elif process_file(job["path"]):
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
