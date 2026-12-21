"""Ingestao de eventos speech do Frigate -> STT -> dedup -> SQLite/MQTT."""

from __future__ import annotations

import logging
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .audio import AudioPrepError, prepare_audio
from .config import Config
from .db import Database
from .frigate import (
    FrigateClient,
    FrigatePermanentError,
    FrigateTransientError,
)
from .litellm import LitellmClient, LitellmPermanentError, LitellmTransientError
from .payloads import (
    FALA_TOPIC,
    FALAS_SEMANA_TOPIC,
    build_fala_payload,
    build_falas_semana_payload,
)
from .textutil import clean_text, is_duplicate, is_empty_text, is_hallucination

SETTLE_SECONDS = 2.0
CATCHUP_OVERLAP_SECONDS = 300.0


@dataclass
class IngestResult:
    fetched: int = 0
    skipped: int = 0
    inserted: int = 0
    duplicates: int = 0
    empty: int = 0
    errors: int = 0

    def summary(self) -> str:
        return (
            f"eventos={self.fetched} novos={self.inserted} "
            f"duplicados={self.duplicates} vazios={self.empty} "
            f"ignorados={self.skipped} erros={self.errors}"
        )


class Ingestor:
    def __init__(
        self,
        config: Config,
        db: Database,
        frigate: FrigateClient,
        litellm: LitellmClient,
        publisher: Any,
        logger: logging.Logger,
        clock: Any = time.time,
    ):
        self.config = config
        self.db = db
        self.frigate = frigate
        self.litellm = litellm
        self.publisher = publisher
        self.log = logger
        self.clock = clock

    def poll_once(self, now: float | None = None) -> IngestResult:
        now = self.clock() if now is None else now
        lookback = self.config.initial_lookback_minutes * 60.0
        after = now - lookback
        previous = self.db.get_meta("ingest_after")
        if previous:
            try:
                after = min(after, float(previous) - CATCHUP_OVERLAP_SECONDS)
            except ValueError:
                self.log.warning("meta ingest_after invalido: %r", previous)

        events = self.frigate.list_events(after)
        result = IngestResult(fetched=len(events))
        eligible: list[tuple[float, str, str, float]] = []
        for event in events:
            if event.get("label") != "speech":
                continue
            camera = str(event.get("camera") or "")
            if camera not in self.config.cameras:
                continue
            end_raw = event.get("end_time")
            if end_raw is None:
                continue
            try:
                start_time = float(event["start_time"])
                end_time = float(end_raw)
            except (KeyError, TypeError, ValueError):
                continue
            if start_time <= 0 or end_time <= 0:
                continue
            if end_time > now - SETTLE_SECONDS:
                continue
            event_id = str(event["id"])
            eligible.append((start_time, event_id, camera, end_time))
        eligible.sort(key=lambda item: (item[0], item[1]))

        retry_after: float | None = None
        for start_time, event_id, camera, end_time in eligible:
            if self.db.event_exists(event_id):
                result.skipped += 1
                continue
            try:
                status = self._process_event(
                    event_id, camera, start_time, end_time, now
                )
            except (FrigateTransientError, LitellmTransientError) as exc:
                result.errors += 1
                retry_after = (
                    start_time if retry_after is None else min(retry_after, start_time)
                )
                self.log.warning(
                    "evento %s (%s) falhou temporariamente: %s; tenta de novo no proximo poll",
                    event_id,
                    camera,
                    exc,
                )
                continue
            except (FrigatePermanentError, LitellmPermanentError, AudioPrepError) as exc:
                result.errors += 1
                self.db.record_event(
                    event_id,
                    camera,
                    start_time,
                    end_time,
                    "error",
                    now,
                    error=str(exc)[:500],
                )
                self.log.error(
                    "evento %s (%s) erro permanente: %s", event_id, camera, exc
                )
                continue
            except Exception:  # erro inesperado: nao perde o evento
                result.errors += 1
                retry_after = (
                    start_time if retry_after is None else min(retry_after, start_time)
                )
                self.log.exception(
                    "evento %s (%s) falhou com erro inesperado; tenta no proximo poll",
                    event_id,
                    camera,
                )
                continue

            if status == "ok":
                result.inserted += 1
            elif status == "duplicate":
                result.duplicates += 1
            elif status == "empty":
                result.empty += 1

        if retry_after is None:
            self.db.set_meta("ingest_after", f"{now:.3f}")
        else:
            # Mantem o evento que falhou dentro da janela do proximo poll.
            self.db.set_meta("ingest_after", f"{min(now, retry_after - 1.0):.3f}")
        return result

    def _process_event(
        self,
        event_id: str,
        camera: str,
        start_time: float,
        end_time: float,
        now: float,
    ) -> str:
        with tempfile.TemporaryDirectory(prefix="transcritor-") as tmp_dir:
            clip_path = Path(tmp_dir) / "clip.mp4"
            self.frigate.download_clip(event_id, clip_path)
            audio_path = prepare_audio(
                clip_path,
                self.config.ffmpeg_bin,
                self.config.trim_silence,
                self.log,
            )
            raw_text = self.litellm.transcribe(
                audio_path,
                self.config.stt_model,
                self.config.stt_use_languages,
                self.config.stt_prompt,
            )

        texto = clean_text(raw_text)
        if is_empty_text(texto):
            self.db.record_event(
                event_id, camera, start_time, end_time, "empty", now
            )
            self.log.info("evento %s (%s): texto vazio", event_id, camera)
            return "empty"
        if is_hallucination(texto):
            self.db.record_event(
                event_id, camera, start_time, end_time, "empty", now
            )
            self.log.info(
                "evento %s (%s): alucinacao conhecida ignorada (%r)",
                event_id,
                camera,
                texto,
            )
            return "empty"

        candidates = self.db.candidate_falas(
            start_time, end_time, self.config.dedup_window_seconds
        )
        if is_duplicate(
            texto,
            (candidate["texto"] for candidate in candidates),
            self.config.dedup_similarity,
        ):
            self.db.record_event(
                event_id, camera, start_time, end_time, "duplicate", now
            )
            self.log.info(
                "evento %s (%s): duplicado de fala existente (%r)",
                event_id,
                camera,
                texto,
            )
            return "duplicate"

        start_local = datetime.fromtimestamp(start_time, tz=self.config.tz)
        dia = start_local.date().isoformat()
        h = start_local.strftime("%H:%M")

        self.db.insert_fala(
            event_id=event_id,
            camera=camera,
            start_time=start_time,
            end_time=end_time,
            dia=dia,
            h=h,
            texto=texto,
            created_at=now,
        )
        self.db.record_event(event_id, camera, start_time, end_time, "ok", now)

        self.publisher.publish_state(
            FALA_TOPIC,
            build_fala_payload(
                texto,
                h,
                camera,
                dia,
                event_id=event_id,
                frigate_ui_url=self.config.frigate_ui_url,
            ),
        )
        now_local = datetime.fromtimestamp(now, tz=self.config.tz)
        today = now_local.date()
        since = (today - timedelta(days=6)).isoformat()
        week_falas = self.db.falas_since(since)
        self.publisher.publish_state(
            FALAS_SEMANA_TOPIC,
            build_falas_semana_payload(
                week_falas, today, self.config.frigate_ui_url
            ),
        )
        self.log.info(
            "evento %s (%s) transcrito para %s %s: %s",
            event_id,
            camera,
            dia,
            h,
            texto,
        )
        return "ok"
