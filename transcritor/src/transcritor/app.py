"""Aplicacao: poll do Frigate + agendador de resumo/fofoca em thread."""

from __future__ import annotations

import json
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Any, Callable

from .config import Config
from .db import Database
from .frigate import FrigateClient
from .ingest import Ingestor, IngestResult
from .litellm import LitellmClient
from .mqtt import MqttPublisher, NullPublisher
from .payloads import (
    FALA_TOPIC,
    FALAS_SEMANA_TOPIC,
    FOFOCA_TOPIC,
    RESUMO_TOPIC,
    RESUMOS_TOPIC,
    build_fala_payload,
    build_falas_semana_payload,
    build_resumo_payload,
    build_resumos_payload,
)
from .reports import Reporter

REPORT_TICK_SECONDS = 30.0


class TranscritorApp:
    def __init__(
        self,
        config: Config,
        clock: Callable[[], float] = time.time,
    ):
        self.config = config
        self._clock = clock
        self.log = logging.getLogger("transcritor.app")
        self.db = Database(config.db_path)
        self.frigate = FrigateClient(
            config.frigate_url, logging.getLogger("transcritor.frigate")
        )
        self.litellm = LitellmClient(
            config.litellm_url,
            config.litellm_key,
            logging.getLogger("transcritor.litellm"),
        )
        if config.shadow_mode:
            self.log.info(
                "shadow_mode ligado: nao conecta no MQTT; processa e grava so no SQLite (%s)",
                config.db_path,
            )
            self.publisher: Any = NullPublisher(
                logging.getLogger("transcritor.mqtt")
            )
        else:
            self.publisher = MqttPublisher(
                config, logging.getLogger("transcritor.mqtt")
            )
        self.ingestor = Ingestor(
            config,
            self.db,
            self.frigate,
            self.litellm,
            self.publisher,
            logging.getLogger("transcritor.ingest"),
            clock=clock,
        )
        self.reporter = Reporter(
            config,
            self.db,
            self.litellm,
            self.publisher,
            logging.getLogger("transcritor.reports"),
            clock=clock,
        )
        self._stop = threading.Event()
        self._reporter_thread: threading.Thread | None = None

    def stop(self) -> None:
        self._stop.set()

    def close(self) -> None:
        self._stop.set()
        thread = self._reporter_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=5)
        try:
            self.publisher.disconnect()
        except Exception as exc:  # pragma: no cover
            self.log.warning("erro ao desconectar do MQTT: %s", exc)
        self.frigate.close()
        self.litellm.close()
        self.db.close()

    # estados atuais (republicados no connect/reinicio) --------------------
    def _seed_states(self) -> None:
        now = self._clock()
        today = datetime.fromtimestamp(now, tz=self.config.tz).date()
        since = (today - timedelta(days=6)).isoformat()

        latest = self.db.latest_fala()
        if latest:
            self.publisher.publish_state(
                FALA_TOPIC,
                build_fala_payload(
                    latest["texto"],
                    latest["h"],
                    latest["camera"],
                    latest["dia"],
                    event_id=latest.get("event_id"),
                    frigate_ui_url=self.config.frigate_ui_url,
                ),
            )
        week_falas = self.db.falas_since(since)
        self.publisher.publish_state(
            FALAS_SEMANA_TOPIC,
            build_falas_semana_payload(
                week_falas, today, self.config.frigate_ui_url
            ),
        )
        resumos = self.db.list_resumos(since)
        if resumos:
            latest_resumo = resumos[0]
            self.publisher.publish_state(
                RESUMO_TOPIC,
                build_resumo_payload(
                    latest_resumo["dia"],
                    latest_resumo["resumo"],
                    latest_resumo["falas"],
                ),
            )
        self.publisher.publish_state(RESUMOS_TOPIC, build_resumos_payload(resumos))
        fofoca = self.db.latest_fofoca()
        if fofoca:
            try:
                payload = json.loads(fofoca)
            except ValueError:
                self.log.warning("fofoca salva com JSON invalido; ignorando no seed")
            else:
                self.publisher.publish_state(FOFOCA_TOPIC, payload)

    def _ensure_mqtt(self) -> None:
        if self.config.shadow_mode:
            return
        try:
            self.publisher.ensure_started()
        except Exception as exc:  # pragma: no cover
            self.log.warning("falha ao iniciar o MQTT: %s", exc)

    def _scheduler_loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.reporter.run_due()
            except Exception:
                self.log.exception(
                    "erro no agendador de resumo/fofoca; tenta no proximo ciclo"
                )
            self._stop.wait(REPORT_TICK_SECONDS)

    def run_once(self, now: float | None = None) -> IngestResult:
        """Um ciclo de ingestao + checagem dos relatorios (testes/diagnostico)."""
        if now is None:
            now = self._clock()
        if not self.config.shadow_mode:
            self._seed_states()
            self._ensure_mqtt()
        result = self.ingestor.poll_once(now)
        self.log.info("ciclo unico: %s", result.summary())
        self.reporter.run_due(now)
        return result

    def run_forever(self) -> None:
        self._seed_states()
        self._ensure_mqtt()
        self._reporter_thread = threading.Thread(
            target=self._scheduler_loop,
            name="transcritor-reports",
            daemon=True,
        )
        self._reporter_thread.start()

        while not self._stop.is_set():
            self._ensure_mqtt()
            try:
                result = self.ingestor.poll_once()
            except Exception:
                self.log.exception("erro no poll do Frigate; tenta de novo")
            else:
                if (
                    result.inserted
                    or result.duplicates
                    or result.empty
                    or result.errors
                ):
                    self.log.info("poll: %s", result.summary())
                else:
                    self.log.debug("poll: %s", result.summary())
            self._stop.wait(self.config.poll_seconds)
