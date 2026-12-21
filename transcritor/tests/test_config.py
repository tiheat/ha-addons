import json

import pytest

from transcritor.config import ConfigError, DEFAULTS, load_config


def _write(tmp_path, data, name="options.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_defaults_and_env_overrides(tmp_path, monkeypatch):
    options = _write(tmp_path, {"litellm_key": "k"})
    monkeypatch.setenv("TRANSCTITOR_OPTIONS", str(options))
    monkeypatch.setenv("TRANSCTITOR_DB", "/tmp/custom.db")
    monkeypatch.setenv("TRANSCTITOR_FFMPEG_BIN", "/tmp/ffmpeg")

    config = load_config()

    assert config.litellm_url == "http://08ac8ee6-litellm:4000"
    assert config.litellm_key == "k"
    assert config.stt_model == "transcricao"
    assert config.llm_model == "falas-llm"
    assert config.frigate_url == "http://ccab4aaf-frigate:5000"
    assert config.frigate_ui_url == "https://frigate.home.tieuil.com.br"
    assert config.cameras == ("entrada_esquerda", "entrada_direita")
    assert config.mqtt_host == ""
    assert config.mqtt_port == 1883
    assert config.mqtt_username == ""
    assert config.mqtt_password == ""
    assert config.timezone == "America/Bahia"
    assert config.tz.key == "America/Bahia"
    assert config.summary_time == "23:55"
    assert config.summary_hm == (23, 55)
    assert config.fofoca_time == "08:00"
    assert config.fofoca_hm == (8, 0)
    assert config.poll_seconds == 10
    assert config.initial_lookback_minutes == 10
    assert config.dedup_similarity == 0.82
    assert config.dedup_window_seconds == 120
    assert config.stt_use_languages is True
    assert config.stt_prompt == ""
    assert config.trim_silence is True
    assert config.shadow_mode is False
    assert config.db_path == "/tmp/custom.db"
    assert config.ffmpeg_bin == "/tmp/ffmpeg"
    assert DEFAULTS["poll_seconds"] == 10


def test_explicit_path_wins_over_env(tmp_path, monkeypatch):
    other = _write(tmp_path, {"litellm_key": "env"}, "env.json")
    explicit = _write(tmp_path, {"litellm_key": "explicit"}, "explicit.json")
    monkeypatch.setenv("TRANSCTITOR_OPTIONS", str(other))
    assert load_config(explicit).litellm_key == "explicit"


def test_overrides_and_cameras(tmp_path):
    path = _write(
        tmp_path,
        {
            "litellm_key": "k",
            "cameras": " entrada_esquerda , fundo, entrada_esquerda ",
            "stt_use_languages": False,
            "trim_silence": False,
            "shadow_mode": True,
            "summary_time": "7:05",
            "fofoca_time": "09:30",
            "poll_seconds": "15",
            "dedup_similarity": "0.9",
            "mqtt_host": "broker.local",
            "mqtt_port": 1884,
            "litellm_url": "http://lite:4000/",
            "frigate_url": "http://frigate:5000/",
            "frigate_ui_url": "https://frigate.exemplo.com.br/",
        },
    )
    config = load_config(path)
    assert config.cameras == ("entrada_esquerda", "fundo")
    assert config.stt_use_languages is False
    assert config.trim_silence is False
    assert config.shadow_mode is True
    assert config.summary_hm == (7, 5)
    assert config.fofoca_hm == (9, 30)
    assert config.poll_seconds == 15
    assert config.dedup_similarity == 0.9
    assert config.mqtt_host == "broker.local"
    assert config.mqtt_port == 1884
    assert config.litellm_url == "http://lite:4000"
    assert config.frigate_url == "http://frigate:5000"
    assert config.frigate_ui_url == "https://frigate.exemplo.com.br"


def test_frigate_ui_url_vazia_usa_default(tmp_path):
    path = _write(tmp_path, {"litellm_key": "k", "frigate_ui_url": ""})
    assert load_config(path).frigate_ui_url == "https://frigate.home.tieuil.com.br"


@pytest.mark.parametrize(
    "options",
    [
        {"litellm_key": ""},
        {"litellm_key": "k", "summary_time": "25:00"},
        {"litellm_key": "k", "fofoca_time": "8h"},
        {"litellm_key": "k", "timezone": "Planeta/Inventado"},
        {"litellm_key": "k", "cameras": " , "},
        {"litellm_key": "k", "dedup_similarity": 1.5},
        {"litellm_key": "k", "poll_seconds": 0},
        {"litellm_key": "k", "mqtt_port": 70000},
        {"litellm_key": "k", "stt_use_languages": "talvez"},
    ],
)
def test_invalid_options(tmp_path, options):
    path = _write(tmp_path, options)
    with pytest.raises(ConfigError):
        load_config(path)


def test_missing_file_and_bad_json(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nao-existe.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)
    array = _write(tmp_path, ["nao", "objeto"], "array.json")
    with pytest.raises(ConfigError):
        load_config(array)
