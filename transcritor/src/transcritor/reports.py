"""Resumo diario (23:55) e Fofoca do dia anterior (08:00)."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from typing import Any

from .config import Config
from .db import Database
from .litellm import LitellmClient
from .payloads import (
    FOFOCA_TOPIC,
    RESUMO_TOPIC,
    RESUMOS_TOPIC,
    build_fofoca_from_llm,
    build_resumo_payload,
    build_resumos_payload,
    edition_label,
    empty_fofoca_payload,
)
from .textutil import parse_json_object

SUMMARY_SYSTEM = """Você é o resumidor diário das falas captadas pelas câmeras de casa.
Receberá transcrições automáticas (horário, câmera e texto) de um único dia.
Escreva em português do Brasil um resumo FACTUAL e fiel, baseado somente nas
transcrições fornecidas.

Regras:
- Não invente fatos, nomes, números, lugares ou intenções que não estejam nas falas.
- Ignore ruído de reconhecimento (ASR), repetições e trechos sem sentido.
- Organize em bullets curtos, com o horário (HH:MM) quando ajudar.
- Se as falas não tiverem conteúdo útil, diga isso brevemente.

Responda SOMENTE com um objeto JSON no formato {"resumo": "<texto em markdown>"},
sem nenhum texto fora do JSON."""

FOFOCA_SYSTEM = """Você escreve a seção "Fofoca do Portão", um resumo leve e
bem-humorado das falas captadas no dia anterior, no estilo de jornal popular
brasileiro (manchete forte, chamada curta, texto em markdown).

Regras:
- Baseie-se exclusivamente nas transcrições fornecidas: não invente fatos,
  pessoas, lugares, números ou acontecimentos.
- Humor leve e carinhoso: nada de ofensas, acusações, preconceito, exposição
  de dados sensíveis ou ridicularizar pessoas.
- Ignore ruído de ASR e falas sem sentido.
- "materias" é um inteiro >= 0: quantas falas realmente viraram notícia
  (pode ser 0 se nada render uma boa história).
- O campo "texto" deve ser markdown e começar EXATAMENTE pelo cabeçalho
  pedido no enunciado, seguido de "## <manchete>" e das matérias.

Responda SOMENTE com um objeto JSON no formato:
{"manchete": "<texto>", "chamada": "<texto>", "materias": <inteiro>, "texto": "<markdown>"}
sem nenhum texto fora do JSON."""


def _format_falas(falas: list[dict[str, Any]]) -> str:
    return "\n".join(
        f"[{fala['h']}] {fala['camera']}: {fala['texto']}" for fala in falas
    )


class Reporter:
    def __init__(
        self,
        config: Config,
        db: Database,
        litellm: LitellmClient,
        publisher: Any,
        logger: logging.Logger,
        clock: Any = time.time,
    ):
        self.config = config
        self.db = db
        self.litellm = litellm
        self.publisher = publisher
        self.log = logger
        self.clock = clock

    def run_due(self, now: float | None = None) -> None:
        """Gera o que estiver vencido: resumo de hoje/ontem e fofoca de ontem."""
        now = self.clock() if now is None else now
        now_local = datetime.fromtimestamp(now, tz=self.config.tz)
        today = now_local.date()
        yesterday = today - timedelta(days=1)
        current_hm = (now_local.hour, now_local.minute)

        # Catch-up do resumo de ontem (se houve falas e faltou).
        self._ensure_summary(yesterday.isoformat(), now)
        # Resumo de hoje so depois do horario configurado.
        if current_hm >= self.config.summary_hm:
            self._ensure_summary(today.isoformat(), now)

        # Fofoca cobre o dia anterior, depois do horario configurado.
        if current_hm >= self.config.fofoca_hm:
            self._ensure_fofoca(yesterday.isoformat(), now)

    # resumo ---------------------------------------------------------------
    def _ensure_summary(self, dia: str, now: float) -> None:
        if self.db.get_resumo(dia) is not None:
            return
        falas = self.db.falas_for_dia(dia)
        if not falas:
            return
        user_prompt = (
            f"Dia: {dia}\n"
            f"Total de falas: {len(falas)}\n\n"
            f"Falas:\n{_format_falas(falas)}"
        )
        resumo: str | None = None
        for attempt in range(1, 3):
            try:
                content = self.litellm.chat_json(
                    self.config.llm_model,
                    SUMMARY_SYSTEM,
                    user_prompt,
                    temperature=0.2,
                )
                data = parse_json_object(content)
                candidate = data.get("resumo")
                if not isinstance(candidate, str) or not candidate.strip():
                    raise ValueError("campo resumo ausente ou vazio")
                resumo = candidate.strip()
                break
            except Exception as exc:
                self.log.warning(
                    "resumo %s: tentativa %d/2 falhou: %s", dia, attempt, exc
                )
        if resumo is None:
            self.log.error(
                "resumo %s: nao gerado agora; tenta de novo no proximo ciclo", dia
            )
            return

        self.db.insert_resumo(dia, resumo, len(falas), now)
        self.publisher.publish_state(
            RESUMO_TOPIC, build_resumo_payload(dia, resumo, len(falas))
        )
        self._publish_resumos(now)
        self.log.info("resumo de %s gerado (%d falas)", dia, len(falas))

    def _publish_resumos(self, now: float) -> None:
        today = datetime.fromtimestamp(now, tz=self.config.tz).date()
        since = (today - timedelta(days=6)).isoformat()
        resumos = self.db.list_resumos(since)
        self.publisher.publish_state(RESUMOS_TOPIC, build_resumos_payload(resumos))

    # fofoca ---------------------------------------------------------------
    def _ensure_fofoca(self, dia: str, now: float) -> None:
        if self.db.get_fofoca(dia) is not None:
            return
        falas = self.db.falas_for_dia(dia)
        if not falas:
            payload = empty_fofoca_payload(dia)
            self._save_fofoca(dia, payload, now)
            self.log.info("fofoca de %s sem falas: edicao local publicada", dia)
            return

        weekday, ddmm = edition_label(dia)
        user_prompt = (
            f"Data coberta: {dia} ({weekday}), edição de {weekday}, {ddmm}.\n"
            f"Total de falas ouvidas: {len(falas)}.\n"
            "O texto deve começar exatamente por:\n"
            "# 📰 Fofoca do Portão\n"
            f"**Edição de {weekday}, {ddmm}** · {len(falas)} falas ouvidas, "
            "<M> viraram notícia\n\n"
            "## <manchete>\n"
            "onde <M> é o valor de materias e <manchete> é a sua manchete.\n\n"
            f"Falas (horário, câmera e transcrição):\n{_format_falas(falas)}"
        )
        payload: dict[str, Any] | None = None
        for attempt in range(1, 3):
            try:
                content = self.litellm.chat_json(
                    self.config.llm_model,
                    FOFOCA_SYSTEM,
                    user_prompt,
                    temperature=0.4,
                )
                data = parse_json_object(content)
                payload = build_fofoca_from_llm(dia, len(falas), data)
                break
            except Exception as exc:
                self.log.warning(
                    "fofoca %s: tentativa %d/2 falhou: %s", dia, attempt, exc
                )
        if payload is None:
            self.log.error(
                "fofoca %s: nao gerada agora; tenta de novo no proximo ciclo", dia
            )
            return

        self._save_fofoca(dia, payload, now)
        self.log.info(
            "fofoca de %s gerada (%d falas, %d materias)",
            dia,
            len(falas),
            payload["materias"],
        )

    def _save_fofoca(self, dia: str, payload: dict[str, Any], now: float) -> None:
        self.db.insert_fofoca(
            dia, json.dumps(payload, ensure_ascii=False), now
        )
        self.publisher.publish_state(FOFOCA_TOPIC, payload)
