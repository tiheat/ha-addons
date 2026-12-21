import logging
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

import transcritor.ingest as ingest_module
from tests.fakes import FakeFrigate, FakeLitellm, FakePublisher
from transcritor.db import Database
from transcritor.frigate import FrigateTransientError
from transcritor.ingest import Ingestor
from transcritor.litellm import LitellmPermanentError, LitellmTransientError
from transcritor.payloads import FALA_TOPIC, FALAS_SEMANA_TOPIC, week_days

NOW = 1_800_000_000.0


def event(
    event_id="e1",
    camera="entrada_esquerda",
    start=NOW - 100,
    end=NOW - 90,
    label="speech",
):
    return {
        "id": event_id,
        "camera": camera,
        "label": label,
        "start_time": start,
        "end_time": end,
    }


@pytest.fixture
def setup(make_config, monkeypatch):
    monkeypatch.setattr(
        ingest_module,
        "prepare_audio",
        lambda clip_path, ffmpeg_bin, trim_silence, logger: clip_path,
    )

    def _setup(events=None, text="Bom dia, pessoal!", errors=None, **overrides):
        config = make_config(**overrides)
        db = Database(config.db_path)
        frigate = FakeFrigate(events)
        litellm = FakeLitellm(text=text, transcribe_errors=errors)
        publisher = FakePublisher()
        ingestor = Ingestor(
            config,
            db,
            frigate,
            litellm,
            publisher,
            logging.getLogger("test-ingest"),
            clock=lambda: NOW,
        )
        return SimpleNamespace(
            config=config,
            db=db,
            frigate=frigate,
            litellm=litellm,
            publisher=publisher,
            ingestor=ingestor,
        )

    return _setup


def test_evento_ok_insere_fala_e_publica(setup):
    env = setup([event()])
    result = env.ingestor.poll_once(now=NOW)
    assert (result.fetched, result.inserted, result.skipped) == (1, 1, 0)
    assert env.frigate.downloads == ["e1"]
    assert env.litellm.transcribe_calls[0]["model"] == "transcricao"
    assert env.litellm.transcribe_calls[0]["use_languages"] is True
    row = env.db.get_event("e1")
    assert row["status"] == "ok"
    assert env.db.get_meta("ingest_after") == f"{NOW:.3f}"

    start_local = datetime.fromtimestamp(NOW - 100, tz=ZoneInfo("America/Bahia"))
    dia = start_local.date().isoformat()
    h = start_local.strftime("%H:%M")
    url = "https://frigate.home.tieuil.com.br/explore?event_id=e1"
    assert env.publisher.by_topic(FALA_TOPIC) == [
        {
            "texto": "Bom dia, pessoal!",
            "h": h,
            "cam": "entrada_esquerda",
            "dia": dia,
            "id": "e1",
            "url": url,
        }
    ]
    semana = env.publisher.by_topic(FALAS_SEMANA_TOPIC)
    assert len(semana) == 1
    assert semana[0]["total"] == 1
    assert list(semana[0]["dias"]) == week_days(start_local.date())
    assert semana[0]["dias"][dia] == [
        {
            "h": h,
            "cam": "entrada_esquerda",
            "t": "Bom dia, pessoal!",
            "id": "e1",
            "url": url,
        }
    ]
    falas = env.db.falas_for_dia(dia)
    assert len(falas) == 1
    assert falas[0]["event_id"] == "e1"
    env.db.close()


def test_dedup_marca_duplicate_e_nao_insere_nem_publica(setup):
    env = setup([event("e1")], text="Bom dia, pessoal!")
    assert env.ingestor.poll_once(now=NOW).inserted == 1

    env.frigate.events = [event("e2", start=NOW - 80, end=NOW - 70)]
    env.litellm.text = "bom dia pessoal"
    result = env.ingestor.poll_once(now=NOW)
    assert (result.inserted, result.duplicates) == (0, 1)
    assert env.db.get_event("e2")["status"] == "duplicate"
    assert len(env.publisher.by_topic(FALA_TOPIC)) == 1

    env.frigate.events = [event("e3", start=NOW - 200, end=NOW - 190)]
    env.litellm.text = "Totalmente diferente agora"
    result = env.ingestor.poll_once(now=NOW)
    assert (result.inserted, result.duplicates) == (1, 0)
    assert len(env.publisher.by_topic(FALA_TOPIC)) == 2
    assert env.publisher.by_topic(FALAS_SEMANA_TOPIC)[-1]["total"] == 2
    env.db.close()


def test_texto_vazio_pontuacao_e_alucinacao_viram_empty(setup):
    env = setup([event("e1")], text=" ...?! ")
    result = env.ingestor.poll_once(now=NOW)
    assert (result.inserted, result.empty) == (0, 1)
    assert env.db.get_event("e1")["status"] == "empty"

    env.frigate.events = [event("e2", start=NOW - 80, end=NOW - 70)]
    env.litellm.text = "Se inscreva no canal!"
    result = env.ingestor.poll_once(now=NOW)
    assert (result.inserted, result.empty) == (0, 1)
    assert env.db.get_event("e2")["status"] == "empty"
    assert env.publisher.by_topic(FALA_TOPIC) == []
    assert env.db.falas_since("0000-00-00") == []
    env.db.close()


def test_erro_transitorio_nao_registra_evento_e_retenta(setup):
    env = setup(
        [event("e1")], errors=[LitellmTransientError("timeout do LiteLLM")]
    )
    result = env.ingestor.poll_once(now=NOW)
    assert result.errors == 1
    assert env.db.get_event("e1") is None
    assert float(env.db.get_meta("ingest_after")) <= (NOW - 100) - 1.0

    result = env.ingestor.poll_once(now=NOW)
    assert result.inserted == 1
    assert env.db.get_event("e1")["status"] == "ok"
    assert len(env.litellm.transcribe_calls) == 2
    assert env.db.get_meta("ingest_after") == f"{NOW:.3f}"
    env.db.close()


def test_erro_transitorio_no_clipe_retenta(setup):
    env = setup([event("e1")])
    env.frigate.error = FrigateTransientError("HTTP 503")
    result = env.ingestor.poll_once(now=NOW)
    assert result.errors == 1
    assert env.db.event_exists("e1") is False
    env.frigate.error = None
    result = env.ingestor.poll_once(now=NOW)
    assert result.inserted == 1
    env.db.close()


def test_erro_permanente_marca_error_e_nao_retenta(setup):
    env = setup(
        [event("e1")], errors=[LitellmPermanentError("HTTP 400: bad model")]
    )
    result = env.ingestor.poll_once(now=NOW)
    assert result.errors == 1
    row = env.db.get_event("e1")
    assert row["status"] == "error"
    assert "HTTP 400" in row["error"]

    env.frigate.events = [event("e1")]
    result = env.ingestor.poll_once(now=NOW)
    assert (result.skipped, result.errors) == (1, 0)
    assert len(env.litellm.transcribe_calls) == 1
    assert env.publisher.by_topic(FALA_TOPIC) == []
    env.db.close()


def test_filtra_eventos_nao_finalizados_camera_e_label(setup):
    env = setup(
        [
            event("e1", end=NOW - 1),  # ainda dentro dos 2s de settle
            event("e2", camera="quintal"),
            event("e3", label="person"),
            event("e4", end=None),
            event("e5", start=0),
        ]
    )
    result = env.ingestor.poll_once(now=NOW)
    assert result.fetched == 5
    assert (result.inserted, result.skipped, result.errors) == (0, 0, 0)
    assert env.frigate.downloads == []
    assert env.db.get_meta("ingest_after") == f"{NOW:.3f}"
    env.db.close()


def test_catchup_usa_ingest_after_menos_overlap(setup):
    env = setup([], initial_lookback_minutes=10)
    env.ingestor.poll_once(now=NOW)
    assert env.frigate.afters == [NOW - 600]

    env.db.set_meta("ingest_after", str(NOW - 3600))
    env.ingestor.poll_once(now=NOW)
    assert env.frigate.afters[-1] == NOW - 3600 - 300
    env.db.close()


def test_lookback_inicial_configuravel(setup):
    env = setup([], initial_lookback_minutes=30)
    env.ingestor.poll_once(now=NOW)
    assert env.frigate.afters == [NOW - 1800]
    env.db.close()
