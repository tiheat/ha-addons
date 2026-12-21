"""Topicos, payloads MQTT e payloads MQTT Discovery do Transcritor."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

STATUS_TOPIC = "transcritor/status"
FALA_TOPIC = "transcritor/fala"
FALAS_SEMANA_TOPIC = "transcritor/falas_semana"
RESUMO_TOPIC = "transcritor/resumo"
RESUMOS_TOPIC = "transcritor/resumos"
FOFOCA_TOPIC = "transcritor/fofoca"

DISCOVERY_PREFIX = "homeassistant/sensor/transcritor"

DEVICE = {
    "identifiers": ["transcritor_nitro5"],
    "name": "Transcritor",
    "manufacturer": "tiheat",
    "model": "Add-on transcritor + LiteLLM",
}

WEEKDAY_PT = (
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
)


def discovery_configs() -> dict[str, dict[str, Any]]:
    """Configs MQTT Discovery: topico completo -> payload."""

    def sensor(
        name: str,
        icon: str,
        state_topic: str,
        value_template: str,
        unique_id: str,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "icon": icon,
            "state_topic": state_topic,
            "value_template": value_template,
            "json_attributes_topic": state_topic,
            "availability_topic": STATUS_TOPIC,
            "unique_id": unique_id,
            "device": dict(DEVICE),
        }

    configs = {
        "resumo_diario": sensor(
            "Resumo diário de falas",
            "mdi:text-box-outline",
            RESUMO_TOPIC,
            "{{ value_json.dia }}",
            "transcritor_resumo_diario",
        ),
        "ultima_fala": sensor(
            "Última fala",
            "mdi:account-voice",
            FALA_TOPIC,
            "{{ value_json.texto[:250] }}",
            "transcritor_ultima_fala",
        ),
        "resumos_semana": sensor(
            "Resumos da semana",
            "mdi:calendar-text",
            RESUMOS_TOPIC,
            "{{ value_json.resumos | count }}",
            "transcritor_resumos_semana",
        ),
        "falas_semana": sensor(
            "Falas da semana",
            "mdi:account-voice",
            FALAS_SEMANA_TOPIC,
            "{{ value_json.total }}",
            "transcritor_falas_semana",
        ),
        "fofoca": sensor(
            "Fofoca do dia",
            "mdi:newspaper-variant-outline",
            FOFOCA_TOPIC,
            "{{ value_json.dia }}",
            "transcritor_fofoca",
        ),
    }
    return {f"{DISCOVERY_PREFIX}/{key}/config": payload for key, payload in configs.items()}


def week_days(today: date) -> list[str]:
    """Os 7 dias locais (hoje e 6 anteriores), em ordem crescente."""
    return [
        (today - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)
    ]


def frigate_event_url(frigate_ui_url: str, event_id: object) -> str:
    base = frigate_ui_url.rstrip("/")
    return f"{base}/explore?event_id={quote(str(event_id), safe='')}"


def build_fala_payload(
    texto: str,
    h: str,
    cam: str,
    dia: str,
    event_id: object = None,
    frigate_ui_url: str = "",
) -> dict[str, Any]:
    payload: dict[str, Any] = {"texto": texto, "h": h, "cam": cam, "dia": dia}
    if event_id is not None and str(event_id):
        payload["id"] = str(event_id)
        payload["url"] = frigate_event_url(frigate_ui_url, event_id)
    return payload


def build_falas_semana_payload(
    falas: Iterable[Mapping[str, Any]],
    today: date,
    frigate_ui_url: str = "",
) -> dict[str, Any]:
    """7 dias sempre presentes; cada lista ordenada por horario crescente."""
    dias: dict[str, list[dict[str, Any]]] = {day: [] for day in week_days(today)}
    ordered = sorted(
        falas,
        key=lambda f: (
            str(f["dia"]),
            float(f.get("start_time", 0.0)),
            str(f.get("h", "")),
            str(f.get("id", "")),
        ),
    )
    for fala in ordered:
        dia = str(fala["dia"])
        if dia in dias:
            item: dict[str, Any] = {
                "h": fala["h"],
                "cam": fala["camera"],
                "t": fala["texto"],
            }
            event_id = fala.get("event_id")
            if event_id is not None and str(event_id):
                item["id"] = str(event_id)
                item["url"] = frigate_event_url(frigate_ui_url, event_id)
            dias[dia].append(item)
    total = sum(len(items) for items in dias.values())
    return {"total": total, "dias": dias}


def build_resumo_payload(dia: str, resumo: str, falas: int) -> dict[str, Any]:
    return {"dia": dia, "resumo": resumo, "falas": int(falas)}


def build_resumos_payload(resumos: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    ordered = sorted(resumos, key=lambda item: str(item["dia"]), reverse=True)
    return {
        "resumos": [
            {
                "dia": str(item["dia"]),
                "resumo": str(item["resumo"]),
                "falas": int(item["falas"]),
            }
            for item in ordered
        ]
    }


def edition_label(dia: str) -> tuple[str, str]:
    day = date.fromisoformat(dia)
    return WEEKDAY_PT[day.weekday()], day.strftime("%d/%m")


def fofoca_header(dia: str, falas: int, materias: int) -> str:
    weekday, ddmm = edition_label(dia)
    return (
        "# 📰 Fofoca do Portão\n"
        f"**Edição de {weekday}, {ddmm}** · {falas} falas ouvidas, "
        f"{materias} viraram notícia\n\n"
    )


def empty_fofoca_payload(dia: str) -> dict[str, Any]:
    manchete = "Dia parado no portão"
    chamada = "Nem o vento fofocou ontem."
    texto = fofoca_header(dia, 0, 0) + f"## {manchete}\n_{chamada}_"
    return {
        "dia": dia,
        "manchete": manchete,
        "chamada": chamada,
        "materias": 0,
        "falas": 0,
        "texto": texto,
    }


def build_fofoca_from_llm(
    dia: str, falas: int, data: Mapping[str, Any]
) -> dict[str, Any]:
    """Valida a resposta do LLM e garante cabecalho/dia/contagem."""
    manchete = data.get("manchete")
    chamada = data.get("chamada")
    materias = data.get("materias")
    texto = data.get("texto")
    if not all(isinstance(v, str) and v.strip() for v in (manchete, chamada, texto)):
        raise ValueError("manchete, chamada e texto precisam ser textos nao vazios")
    if isinstance(materias, bool):
        raise ValueError("materias precisa ser inteiro >= 0")
    if isinstance(materias, int):
        materias_int = materias
    elif isinstance(materias, float) and materias.is_integer():
        materias_int = int(materias)
    elif isinstance(materias, str):
        try:
            materias_int = int(materias.strip())
        except ValueError as exc:
            raise ValueError("materias precisa ser inteiro >= 0") from exc
    else:
        raise ValueError("materias precisa ser inteiro >= 0")
    if materias_int < 0:
        raise ValueError("materias precisa ser inteiro >= 0")

    manchete = str(manchete).strip()
    chamada = str(chamada).strip()
    texto = str(texto).strip()
    header = fofoca_header(dia, falas, materias_int)
    if not texto.startswith(header):
        texto = header + texto
    return {
        "dia": dia,
        "manchete": manchete,
        "chamada": chamada,
        "materias": materias_int,
        "falas": int(falas),
        "texto": texto,
    }
