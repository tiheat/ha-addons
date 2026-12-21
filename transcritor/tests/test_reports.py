import json
import logging
from datetime import date, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from tests.fakes import FakeLitellm, FakePublisher
from transcritor.db import Database
from transcritor.litellm import LitellmTransientError
from transcritor.payloads import (
    FOFOCA_TOPIC,
    RESUMO_TOPIC,
    RESUMOS_TOPIC,
    empty_fofoca_payload,
    fofoca_header,
)
from transcritor.reports import Reporter

TZ = ZoneInfo("America/Bahia")


def local_ts(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=TZ).timestamp()


def add_fala(db, event_id, dia, h, texto="Uma fala de teste", camera="entrada_esquerda"):
    year, month, day = (int(part) for part in dia.split("-"))
    hour, minute = (int(part) for part in h.split(":"))
    start = local_ts(year, month, day, hour, minute)
    db.insert_fala(
        event_id, camera, start, start + 5, dia, h, texto, start
    )


@pytest.fixture
def setup(make_config):
    def _setup(chat_responses=None, **overrides):
        config = make_config(**overrides)
        db = Database(config.db_path)
        publisher = FakePublisher()
        litellm = FakeLitellm(chat_responses=chat_responses)
        reporter = Reporter(
            config,
            db,
            litellm,
            publisher,
            logging.getLogger("test-reports"),
            clock=lambda: 0.0,
        )
        return SimpleNamespace(
            config=config,
            db=db,
            publisher=publisher,
            litellm=litellm,
            reporter=reporter,
        )

    return _setup


def test_resumo_hoje_apos_summary_time(setup):
    env = setup(chat_responses=['```json\n{"resumo": "- 09:00 bom dia"}\n```'])
    add_fala(env.db, "e1", "2026-12-21", "09:00", "Bom dia, gente")
    now = local_ts(2026, 12, 21, 23, 56)
    env.reporter.run_due(now)

    row = env.db.get_resumo("2026-12-21")
    assert row["resumo"] == "- 09:00 bom dia"
    assert row["falas"] == 1
    assert len(env.litellm.chat_calls) == 1
    call = env.litellm.chat_calls[0]
    assert call["model"] == "falas-llm"
    assert call["temperature"] == 0.2
    assert "não invente" in call["system_prompt"].lower()
    assert "Bom dia, gente" in call["user_prompt"]
    assert "2026-12-21" in call["user_prompt"]

    assert env.publisher.by_topic(RESUMO_TOPIC) == [
        {"dia": "2026-12-21", "resumo": "- 09:00 bom dia", "falas": 1}
    ]
    resumos = env.publisher.by_topic(RESUMOS_TOPIC)
    assert resumos == [
        {
            "resumos": [
                {"dia": "2026-12-21", "resumo": "- 09:00 bom dia", "falas": 1}
            ]
        }
    ]
    env.reporter.run_due(now)
    assert len(env.litellm.chat_calls) == 1
    env.db.close()


def test_resumo_hoje_antes_do_horario_nao_gera(setup):
    env = setup(fofoca_time="23:59", chat_responses=[])
    add_fala(env.db, "e1", "2026-12-21", "09:00")
    env.reporter.run_due(local_ts(2026, 12, 21, 23, 54))
    assert env.db.get_resumo("2026-12-21") is None
    assert env.litellm.chat_calls == []
    env.db.close()


def test_sem_falas_nao_gera_resumo_nem_chama_llm(setup):
    env = setup(chat_responses=[])
    env.reporter.run_due(local_ts(2026, 12, 21, 23, 56))
    assert env.db.get_resumo("2026-12-21") is None
    assert env.litellm.chat_calls == []
    env.db.close()


def test_catchup_resumo_de_ontem(setup):
    env = setup(fofoca_time="23:59", chat_responses=['{"resumo": "ontem"}'])
    add_fala(env.db, "e1", "2026-12-20", "14:00")
    env.reporter.run_due(local_ts(2026, 12, 21, 10, 0))
    assert env.db.get_resumo("2026-12-20")["resumo"] == "ontem"
    assert env.db.get_resumo("2026-12-21") is None
    assert len(env.litellm.chat_calls) == 1
    env.db.close()


def test_nao_gera_resumo_de_dia_mais_antigo(setup):
    env = setup(fofoca_time="23:59", chat_responses=[])
    add_fala(env.db, "e1", "2026-12-19", "14:00")
    env.reporter.run_due(local_ts(2026, 12, 21, 10, 0))
    assert env.db.get_resumo("2026-12-19") is None
    assert env.db.get_resumo("2026-12-20") is None
    assert env.litellm.chat_calls == []
    env.db.close()


def test_resumos_publicados_so_ultimos_7_dias_em_ordem_decrescente(setup):
    env = setup(chat_responses=['{"resumo": "hoje"}'])
    env.db.insert_resumo("2026-12-13", "antigo", 1, 1.0)  # D-8
    env.db.insert_resumo("2026-12-19", "recente", 2, 1.0)
    add_fala(env.db, "e1", "2026-12-21", "09:00")
    env.reporter.run_due(local_ts(2026, 12, 21, 23, 56))
    assert env.publisher.by_topic(RESUMOS_TOPIC)[-1] == {
        "resumos": [
            {"dia": "2026-12-21", "resumo": "hoje", "falas": 1},
            {"dia": "2026-12-19", "resumo": "recente", "falas": 2},
        ]
    }
    env.db.close()


def test_fofoca_com_falas_gera_e_publica(setup):
    fofoca_json = {
        "manchete": "O bolo acabou",
        "chamada": "Zé conta tudo",
        "materias": 1,
        "texto": "## O bolo acabou\n\nZé contou que o bolo acabou.",
    }
    env = setup(chat_responses=["```json\n" + json.dumps(fofoca_json, ensure_ascii=False) + "\n```"])
    now = local_ts(2026, 12, 21, 8, 1)
    env.db.insert_resumo("2026-12-20", "resumo pronto", 1, now - 10)
    add_fala(env.db, "e1", "2026-12-20", "10:00", "Zé falou que o bolo acabou")

    env.reporter.run_due(now)
    assert len(env.litellm.chat_calls) == 1
    call = env.litellm.chat_calls[0]
    assert call["temperature"] == 0.4
    assert "Fofoca do Portão" in call["system_prompt"]
    assert "domingo, 20/12" in call["user_prompt"]
    assert "Zé falou que o bolo acabou" in call["user_prompt"]

    stored = env.db.get_fofoca("2026-12-20")
    assert stored is not None
    published = env.publisher.by_topic(FOFOCA_TOPIC)
    assert len(published) == 1
    payload = published[0]
    assert payload == json.loads(stored["payload"])
    assert payload["dia"] == "2026-12-20"
    assert payload["falas"] == 1
    assert payload["materias"] == 1
    assert payload["manchete"] == "O bolo acabou"
    assert payload["chamada"] == "Zé conta tudo"
    assert payload["texto"] == (
        fofoca_header("2026-12-20", 1, 1)
        + "## O bolo acabou\n\nZé contou que o bolo acabou."
    )
    env.reporter.run_due(now)
    assert len(env.litellm.chat_calls) == 1
    env.db.close()


def test_fofoca_sem_falas_monta_local_sem_llm(setup):
    env = setup(chat_responses=[])
    env.reporter.run_due(local_ts(2026, 12, 21, 8, 1))
    stored = env.db.get_fofoca("2026-12-20")
    assert stored is not None
    payload = env.publisher.by_topic(FOFOCA_TOPIC)[0]
    assert payload == empty_fofoca_payload("2026-12-20")
    assert json.loads(stored["payload"]) == payload
    assert env.litellm.chat_calls == []
    env.db.close()


def test_fofoca_antes_do_horario_nao_gera(setup):
    env = setup(chat_responses=[])
    now = local_ts(2026, 12, 21, 7, 59)
    env.db.insert_resumo("2026-12-20", "ok", 1, now - 10)
    add_fala(env.db, "e1", "2026-12-20", "10:00")
    env.reporter.run_due(now)
    assert env.db.get_fofoca("2026-12-20") is None
    assert env.litellm.chat_calls == []
    env.db.close()


def test_fofoca_falha_no_llm_retenta_no_proximo_tick(setup):
    good = json.dumps(
        {
            "manchete": "Manchete",
            "chamada": "Chamada",
            "materias": 1,
            "texto": "## Manchete\n\nTexto.",
        }
    )
    env = setup(
        chat_responses=[
            LitellmTransientError("queda 1"),
            LitellmTransientError("queda 2"),
            good,
        ]
    )
    now = local_ts(2026, 12, 21, 8, 1)
    env.db.insert_resumo("2026-12-20", "ok", 1, now - 10)
    add_fala(env.db, "e1", "2026-12-20", "10:00")

    env.reporter.run_due(now)
    assert len(env.litellm.chat_calls) == 2
    assert env.db.get_fofoca("2026-12-20") is None
    assert env.publisher.by_topic(FOFOCA_TOPIC) == []

    env.reporter.run_due(now)
    assert len(env.litellm.chat_calls) == 3
    assert env.db.get_fofoca("2026-12-20") is not None
    assert len(env.publisher.by_topic(FOFOCA_TOPIC)) == 1
    env.db.close()


def test_resumo_falha_no_llm_nao_marca_e_retenta(setup):
    env = setup(
        chat_responses=[
            "nao e json",
            '{"resumo": ""}',
            '{"resumo": "ok depois"}',
        ],
        fofoca_time="23:59",
    )
    add_fala(env.db, "e1", "2026-12-21", "09:00")
    now = local_ts(2026, 12, 21, 23, 56)
    env.reporter.run_due(now)
    assert env.db.get_resumo("2026-12-21") is None
    assert len(env.litellm.chat_calls) == 2
    env.reporter.run_due(now)
    assert env.db.get_resumo("2026-12-21")["resumo"] == "ok depois"
    env.db.close()
