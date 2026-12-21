"""Cliente da API HTTP do Frigate (eventos speech e clipes)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

MAX_CLIP_BYTES = 200 * 1024 * 1024


class FrigateError(Exception):
    """Erro falando com o Frigate."""


class FrigateTransientError(FrigateError):
    """Rede, timeout ou 429/5xx: tenta de novo no proximo poll."""


class FrigatePermanentError(FrigateError):
    """Clipe ausente ou grande demais: nao adianta repetir."""


class FrigateClient:
    def __init__(
        self,
        base_url: str,
        logger: logging.Logger,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.log = logger
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=10.0), transport=transport
        )

    def close(self) -> None:
        self._client.close()

    def list_events(self, after: float) -> list[dict[str, Any]]:
        """Eventos speech com clipe desde `after`, paginando de 1000 em 1000."""
        limit = 1000
        events: dict[str, dict[str, Any]] = {}
        before: float | None = None
        for _ in range(50):
            params: dict[str, Any] = {
                "labels": "speech",
                "has_clip": 1,
                "after": int(after),
                "limit": limit,
            }
            if before is not None:
                params["before"] = before
            try:
                response = self._client.get(f"{self.base_url}/api/events", params=params)
            except httpx.HTTPError as exc:
                raise FrigateTransientError(f"GET /api/events falhou: {exc}") from exc
            if response.status_code >= 400:
                raise FrigateTransientError(
                    f"GET /api/events retornou HTTP {response.status_code}"
                )
            try:
                page = response.json()
            except ValueError as exc:
                raise FrigateTransientError(
                    f"GET /api/events retornou JSON invalido: {exc}"
                ) from exc
            if not isinstance(page, list):
                raise FrigateTransientError("GET /api/events nao retornou uma lista")

            new_items = 0
            for event in page:
                if not isinstance(event, dict) or event.get("id") is None:
                    continue
                event_id = str(event["id"])
                if event_id not in events:
                    events[event_id] = event
                    new_items += 1
            if len(page) < limit or new_items == 0:
                break
            starts: list[float] = []
            for event in page:
                try:
                    starts.append(float(event["start_time"]))
                except (KeyError, TypeError, ValueError):
                    continue
            if not starts:
                break
            oldest = min(starts)
            next_before = oldest - 0.000001
            if next_before <= after:
                break
            if before is not None and next_before >= before:
                break
            before = next_before
        return list(events.values())

    def download_clip(self, event_id: str, dest: Path) -> None:
        url = f"{self.base_url}/api/events/{quote(event_id, safe='')}/clip.mp4"
        total = 0
        try:
            with self._client.stream(
                "GET",
                url,
                timeout=httpx.Timeout(30.0, connect=10.0, read=120.0),
            ) as response:
                if response.status_code in (404, 410):
                    raise FrigatePermanentError(
                        f"clipe do evento {event_id} nao encontrado (HTTP {response.status_code})"
                    )
                if response.status_code >= 400:
                    raise FrigateTransientError(
                        f"clipe do evento {event_id} retornou HTTP {response.status_code}"
                    )
                with dest.open("wb") as handle:
                    for chunk in response.iter_bytes(chunk_size=65536):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > MAX_CLIP_BYTES:
                            raise FrigatePermanentError(
                                f"clipe do evento {event_id} maior que {MAX_CLIP_BYTES} bytes"
                            )
                        handle.write(chunk)
        except httpx.HTTPError as exc:
            dest.unlink(missing_ok=True)
            raise FrigateTransientError(
                f"download do clipe {event_id} falhou: {exc}"
            ) from exc
        except FrigateError:
            dest.unlink(missing_ok=True)
            raise
        if total == 0:
            dest.unlink(missing_ok=True)
            raise FrigateTransientError(f"clipe do evento {event_id} veio vazio")
