from datetime import date

import pytest

from transcritor.payloads import (
    DEVICE,
    FALA_TOPIC,
    FALAS_SEMANA_TOPIC,
    FOFOCA_TOPIC,
    RESUMO_TOPIC,
    RESUMOS_TOPIC,
    build_fala_payload,
    build_falas_semana_payload,
    build_fofoca_from_llm,
    build_resumo_payload,
    build_resumos_payload,
    discovery_configs,
    empty_fofoca_payload,
    frigate_event_url,
    fofoca_header,
    week_days,
)


def test_discovery_configs_contrato_exato():
    configs = discovery_configs()
    device = {
        "identifiers": ["transcritor_nitro5"],
        "name": "Transcritor",
        "manufacturer": "tiheat",
        "model": "Add-on transcritor + LiteLLM",
    }
    assert DEVICE == device
    assert set(configs) == {
        "homeassistant/sensor/transcritor/resumo_diario/config",
        "homeassistant/sensor/transcritor/ultima_fala/config",
        "homeassistant/sensor/transcritor/resumos_semana/config",
        "homeassistant/sensor/transcritor/falas_semana/config",
        "homeassistant/sensor/transcritor/fofoca/config",
    }
    base = {
        "availability_topic": "transcritor/status",
        "device": device,
    }
    assert configs[
        "homeassistant/sensor/transcritor/resumo_diario/config"
    ] == {
        "name": "Resumo diário de falas",
        "icon": "mdi:text-box-outline",
        "state_topic": RESUMO_TOPIC,
        "value_template": "{{ value_json.dia }}",
        "json_attributes_topic": RESUMO_TOPIC,
        "unique_id": "transcritor_resumo_diario",
        **base,
    }
    assert configs["homeassistant/sensor/transcritor/ultima_fala/config"] == {
        "name": "Última fala",
        "icon": "mdi:account-voice",
        "state_topic": FALA_TOPIC,
        "value_template": "{{ value_json.texto[:250] }}",
        "json_attributes_topic": FALA_TOPIC,
        "unique_id": "transcritor_ultima_fala",
        **base,
    }
    assert configs[
        "homeassistant/sensor/transcritor/resumos_semana/config"
    ] == {
        "name": "Resumos da semana",
        "icon": "mdi:calendar-text",
        "state_topic": RESUMOS_TOPIC,
        "value_template": "{{ value_json.resumos | count }}",
        "json_attributes_topic": RESUMOS_TOPIC,
        "unique_id": "transcritor_resumos_semana",
        **base,
    }
    assert configs[
        "homeassistant/sensor/transcritor/falas_semana/config"
    ] == {
        "name": "Falas da semana",
        "icon": "mdi:account-voice",
        "state_topic": FALAS_SEMANA_TOPIC,
        "value_template": "{{ value_json.total }}",
        "json_attributes_topic": FALAS_SEMANA_TOPIC,
        "unique_id": "transcritor_falas_semana",
        **base,
    }
    assert configs["homeassistant/sensor/transcritor/fofoca/config"] == {
        "name": "Fofoca do dia",
        "icon": "mdi:newspaper-variant-outline",
        "state_topic": FOFOCA_TOPIC,
        "value_template": "{{ value_json.dia }}",
        "json_attributes_topic": FOFOCA_TOPIC,
        "unique_id": "transcritor_fofoca",
        **base,
    }


def test_fala_payload():
    assert build_fala_payload("Oi", "10:20", "entrada_esquerda", "2026-12-21") == {
        "texto": "Oi",
        "h": "10:20",
        "cam": "entrada_esquerda",
        "dia": "2026-12-21",
    }
    assert build_fala_payload(
        "Oi",
        "10:20",
        "entrada_esquerda",
        "2026-12-21",
        event_id="1797869961.257696-gye61s",
        frigate_ui_url="https://frigate.home.tieuil.com.br/",
    ) == {
        "texto": "Oi",
        "h": "10:20",
        "cam": "entrada_esquerda",
        "dia": "2026-12-21",
        "id": "1797869961.257696-gye61s",
        "url": (
            "https://frigate.home.tieuil.com.br/explore"
            "?event_id=1797869961.257696-gye61s"
        ),
    }


def test_frigate_event_url_encoda_event_id():
    assert frigate_event_url(
        "https://frigate.home.tieuil.com.br/", "a b/c?d&e=1.2-x"
    ) == (
        "https://frigate.home.tieuil.com.br/explore"
        "?event_id=a%20b%2Fc%3Fd%26e%3D1.2-x"
    )


def test_week_days():
    assert week_days(date(2026, 12, 21)) == [
        "2026-12-15",
        "2026-12-16",
        "2026-12-17",
        "2026-12-18",
        "2026-12-19",
        "2026-12-20",
        "2026-12-21",
    ]


def test_falas_semana_7_dias_ordenados_e_com_vazios():
    today = date(2026, 12, 21)
    falas = [
        {
            "id": 2,
            "event_id": "1797869961.257696-gye61s",
            "dia": "2026-12-21",
            "h": "10:00",
            "camera": "entrada_direita",
            "texto": "segunda",
            "start_time": 300.0,
        },
        {
            "id": 1,
            "event_id": "1797860000.000001-abc123",
            "dia": "2026-12-21",
            "h": "08:00",
            "camera": "entrada_esquerda",
            "texto": "primeira",
            "start_time": 100.0,
        },
        {
            "id": 3,
            "event_id": "1797850000.000002-def456",
            "dia": "2026-12-20",
            "h": "09:00",
            "camera": "entrada_esquerda",
            "texto": "ontem",
            "start_time": 50.0,
        },
        {
            "id": 4,
            "event_id": "1797000000.000003-fora00",
            "dia": "2026-12-14",
            "h": "09:00",
            "camera": "entrada_esquerda",
            "texto": "fora",
            "start_time": 10.0,
        },
    ]
    payload = build_falas_semana_payload(
        falas, today, "https://frigate.home.tieuil.com.br"
    )
    assert list(payload["dias"]) == week_days(today)
    assert payload["total"] == 3
    assert payload["dias"]["2026-12-15"] == []
    assert payload["dias"]["2026-12-20"] == [
        {
            "h": "09:00",
            "cam": "entrada_esquerda",
            "t": "ontem",
            "id": "1797850000.000002-def456",
            "url": (
                "https://frigate.home.tieuil.com.br/explore"
                "?event_id=1797850000.000002-def456"
            ),
        }
    ]
    assert payload["dias"]["2026-12-21"] == [
        {
            "h": "08:00",
            "cam": "entrada_esquerda",
            "t": "primeira",
            "id": "1797860000.000001-abc123",
            "url": (
                "https://frigate.home.tieuil.com.br/explore"
                "?event_id=1797860000.000001-abc123"
            ),
        },
        {
            "h": "10:00",
            "cam": "entrada_direita",
            "t": "segunda",
            "id": "1797869961.257696-gye61s",
            "url": (
                "https://frigate.home.tieuil.com.br/explore"
                "?event_id=1797869961.257696-gye61s"
            ),
        },
    ]


def test_falas_semana_sem_event_id_omite_id_e_url():
    today = date(2026, 12, 21)
    payload = build_falas_semana_payload(
        [
            {
                "id": 1,
                "dia": "2026-12-21",
                "h": "08:00",
                "camera": "entrada_esquerda",
                "texto": "antiga",
                "start_time": 100.0,
            }
        ],
        today,
        "https://frigate.home.tieuil.com.br",
    )
    assert payload["dias"]["2026-12-21"] == [
        {"h": "08:00", "cam": "entrada_esquerda", "t": "antiga"}
    ]


def test_resumo_e_resumos_payloads():
    assert build_resumo_payload("2026-12-21", "- oi", 2) == {
        "dia": "2026-12-21",
        "resumo": "- oi",
        "falas": 2,
    }
    rows = [
        {"dia": "2026-12-20", "resumo": "b", "falas": 1},
        {"dia": "2026-12-21", "resumo": "a", "falas": 3},
        {"dia": "2026-12-19", "resumo": "c", "falas": 0},
    ]
    assert build_resumos_payload(rows) == {
        "resumos": [
            {"dia": "2026-12-21", "resumo": "a", "falas": 3},
            {"dia": "2026-12-20", "resumo": "b", "falas": 1},
            {"dia": "2026-12-19", "resumo": "c", "falas": 0},
        ]
    }


def test_fofoca_sem_falas_payload_exato():
    # 2026-12-20 e domingo
    payload = empty_fofoca_payload("2026-12-20")
    assert payload == {
        "dia": "2026-12-20",
        "manchete": "Dia parado no portão",
        "chamada": "Nem o vento fofocou ontem.",
        "materias": 0,
        "falas": 0,
        "texto": (
            "# 📰 Fofoca do Portão\n"
            "**Edição de domingo, 20/12** · 0 falas ouvidas, 0 viraram notícia\n\n"
            "## Dia parado no portão\n"
            "_Nem o vento fofocou ontem._"
        ),
    }


def test_fofoca_header_weekday():
    assert fofoca_header("2026-12-21", 4, 2).startswith(
        "# 📰 Fofoca do Portão\n"
        "**Edição de segunda-feira, 21/12** · 4 falas ouvidas, 2 viraram notícia\n\n"
    )


def test_build_fofoca_from_llm_prefixa_cabecalho_e_sobrescreve_campos():
    dia = "2026-12-20"
    data = {
        "dia": "2099-01-01",
        "falas": 999,
        "manchete": "A manchete",
        "chamada": "A chamada",
        "materias": 2,
        "texto": "## A manchete\n\nTexto da matéria.",
    }
    payload = build_fofoca_from_llm(dia, 4, data)
    header = fofoca_header(dia, 4, 2)
    assert payload["dia"] == dia
    assert payload["falas"] == 4
    assert payload["materias"] == 2
    assert payload["manchete"] == "A manchete"
    assert payload["chamada"] == "A chamada"
    assert payload["texto"] == header + "## A manchete\n\nTexto da matéria."


def test_build_fofoca_from_llm_nao_duplica_cabecalho_correto():
    dia = "2026-12-20"
    header = fofoca_header(dia, 4, 1)
    texto = header + "## Manchete\n\nTexto."
    payload = build_fofoca_from_llm(
        dia,
        4,
        {
            "manchete": "Manchete",
            "chamada": "Chamada",
            "materias": 1,
            "texto": texto,
        },
    )
    assert payload["texto"] == texto


@pytest.mark.parametrize("materias", [-1, True, "muitas", None])
def test_build_fofoca_rejeita_materias_invalido(materias):
    with pytest.raises(ValueError):
        build_fofoca_from_llm(
            "2026-12-20",
            1,
            {
                "manchete": "M",
                "chamada": "C",
                "materias": materias,
                "texto": "T",
            },
        )


@pytest.mark.parametrize("field", ["manchete", "chamada", "texto"])
def test_build_fofoca_rejeita_campos_vazios(field):
    data = {"manchete": "M", "chamada": "C", "materias": 1, "texto": "T"}
    data[field] = "   "
    with pytest.raises(ValueError):
        build_fofoca_from_llm("2026-12-20", 1, data)
