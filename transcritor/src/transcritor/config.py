"""Defaults e leitura de /data/options.json."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULTS: dict[str, object] = {
    "litellm_url": "http://08ac8ee6-litellm:4000",
    "litellm_key": "",
    "stt_model": "transcricao",
    "llm_model": "falas-llm",
    "frigate_url": "http://ccab4aaf-frigate:5000",
    "frigate_ui_url": "https://frigate.home.tieuil.com.br",
    "cameras": "entrada_esquerda,entrada_direita",
    "mqtt_host": "",
    "mqtt_port": 1883,
    "mqtt_username": "",
    "mqtt_password": "",
    "timezone": "America/Bahia",
    "summary_time": "23:55",
    "fofoca_time": "08:00",
    "poll_seconds": 10,
    "initial_lookback_minutes": 10,
    "dedup_similarity": 0.82,
    "dedup_window_seconds": 120,
    "stt_use_languages": True,
    "stt_prompt": "",
    "trim_silence": True,
    "shadow_mode": False,
}

DEFAULT_OPTIONS_PATH = "/data/options.json"
DEFAULT_DB_PATH = "/data/transcritor.db"
DEFAULT_FFMPEG_BIN = "ffmpeg"

_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


class ConfigError(Exception):
    """Configuracao invalida ou ausente."""


@dataclass(frozen=True)
class Config:
    litellm_url: str
    litellm_key: str
    stt_model: str
    llm_model: str
    frigate_url: str
    frigate_ui_url: str
    cameras: tuple[str, ...]
    mqtt_host: str
    mqtt_port: int
    mqtt_username: str
    mqtt_password: str
    timezone: str
    tz: ZoneInfo
    summary_time: str
    fofoca_time: str
    summary_hm: tuple[int, int]
    fofoca_hm: tuple[int, int]
    poll_seconds: int
    initial_lookback_minutes: int
    dedup_similarity: float
    dedup_window_seconds: int
    stt_use_languages: bool
    stt_prompt: str
    trim_silence: bool
    shadow_mode: bool
    db_path: str
    ffmpeg_bin: str


def _as_str(value: object, name: str) -> str:
    if isinstance(value, str):
        return value.strip()
    raise ConfigError(f"opcao {name} precisa ser texto")


def _as_bool(value: object, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "yes", "sim"):
            return True
        if lowered in ("false", "0", "no", "nao", ""):
            return False
    raise ConfigError(f"opcao {name} precisa ser booleana")


def _as_int(value: object, name: str) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"opcao {name} precisa ser inteira")
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip():
        try:
            return int(value.strip())
        except ValueError as exc:
            raise ConfigError(f"opcao {name} precisa ser inteira") from exc
    raise ConfigError(f"opcao {name} precisa ser inteira")


def _as_float(value: object, name: str) -> float:
    if isinstance(value, bool):
        raise ConfigError(f"opcao {name} precisa ser numero")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value.strip():
        try:
            return float(value.strip())
        except ValueError as exc:
            raise ConfigError(f"opcao {name} precisa ser numero") from exc
    raise ConfigError(f"opcao {name} precisa ser numero")


def parse_hm(value: str, name: str = "horario") -> tuple[int, int]:
    match = _TIME_RE.match(value.strip())
    if not match:
        raise ConfigError(f"opcao {name} precisa estar no formato HH:MM: {value!r}")
    return int(match.group(1)), int(match.group(2))


def parse_cameras(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        items = value.split(",")
    elif isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        raise ConfigError("opcao cameras precisa ser texto separado por virgula")
    cameras = tuple(dict.fromkeys(item.strip() for item in items if item.strip()))
    if not cameras:
        raise ConfigError("opcao cameras precisa listar ao menos uma camera")
    return cameras


def load_config(path: str | os.PathLike[str] | None = None) -> Config:
    """Le as opcoes (arquivo indicado, TRANSCTITOR_OPTIONS ou /data/options.json)."""
    if path is None:
        path = os.environ.get("TRANSCTITOR_OPTIONS") or DEFAULT_OPTIONS_PATH
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"nao foi possivel ler as opcoes em {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"JSON invalido em {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"opcoes em {path} precisam ser um objeto JSON")

    values = {**DEFAULTS, **raw}

    litellm_key = _as_str(values["litellm_key"], "litellm_key")
    if not litellm_key:
        raise ConfigError("litellm_key vazia: defina a chave do LiteLLM nas opcoes")

    tz_name = _as_str(values["timezone"], "timezone")
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ConfigError(f"timezone invalido: {tz_name!r}") from exc

    summary_time = _as_str(values["summary_time"], "summary_time")
    fofoca_time = _as_str(values["fofoca_time"], "fofoca_time")

    dedup_similarity = _as_float(values["dedup_similarity"], "dedup_similarity")
    if not 0.0 <= dedup_similarity <= 1.0:
        raise ConfigError("dedup_similarity precisa estar entre 0 e 1")

    poll_seconds = _as_int(values["poll_seconds"], "poll_seconds")
    if poll_seconds < 1:
        raise ConfigError("poll_seconds precisa ser >= 1")

    initial_lookback_minutes = _as_int(
        values["initial_lookback_minutes"], "initial_lookback_minutes"
    )
    if initial_lookback_minutes < 0:
        raise ConfigError("initial_lookback_minutes precisa ser >= 0")

    dedup_window_seconds = _as_int(
        values["dedup_window_seconds"], "dedup_window_seconds"
    )
    if dedup_window_seconds < 0:
        raise ConfigError("dedup_window_seconds precisa ser >= 0")

    mqtt_port = _as_int(values["mqtt_port"], "mqtt_port")
    if not 1 <= mqtt_port <= 65535:
        raise ConfigError("mqtt_port invalida")

    frigate_ui_url = (
        _as_str(values["frigate_ui_url"], "frigate_ui_url").rstrip("/")
        or str(DEFAULTS["frigate_ui_url"])
    )

    return Config(
        litellm_url=_as_str(values["litellm_url"], "litellm_url").rstrip("/"),
        litellm_key=litellm_key,
        stt_model=_as_str(values["stt_model"], "stt_model"),
        llm_model=_as_str(values["llm_model"], "llm_model"),
        frigate_url=_as_str(values["frigate_url"], "frigate_url").rstrip("/"),
        frigate_ui_url=frigate_ui_url,
        cameras=parse_cameras(values["cameras"]),
        mqtt_host=_as_str(values["mqtt_host"], "mqtt_host"),
        mqtt_port=mqtt_port,
        mqtt_username=_as_str(values["mqtt_username"], "mqtt_username"),
        mqtt_password=_as_str(values["mqtt_password"], "mqtt_password"),
        timezone=tz_name,
        tz=tz,
        summary_time=summary_time,
        fofoca_time=fofoca_time,
        summary_hm=parse_hm(summary_time, "summary_time"),
        fofoca_hm=parse_hm(fofoca_time, "fofoca_time"),
        poll_seconds=poll_seconds,
        initial_lookback_minutes=initial_lookback_minutes,
        dedup_similarity=dedup_similarity,
        dedup_window_seconds=dedup_window_seconds,
        stt_use_languages=_as_bool(values["stt_use_languages"], "stt_use_languages"),
        stt_prompt=_as_str(values["stt_prompt"], "stt_prompt"),
        trim_silence=_as_bool(values["trim_silence"], "trim_silence"),
        shadow_mode=_as_bool(values["shadow_mode"], "shadow_mode"),
        db_path=os.environ.get("TRANSCTITOR_DB") or DEFAULT_DB_PATH,
        ffmpeg_bin=os.environ.get("TRANSCTITOR_FFMPEG_BIN") or DEFAULT_FFMPEG_BIN,
    )
