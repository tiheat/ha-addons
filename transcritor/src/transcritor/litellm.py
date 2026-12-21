"""Cliente HTTP do LiteLLM (STT multipart e chat completions com retry)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

RETRY_DELAYS = (1.0, 3.0, 9.0)
CHAT_EXTRA_HEADERS = {"x-opencode-session": "transcritor"}


class LitellmError(Exception):
    """Erro falando com o LiteLLM."""


class LitellmTransientError(LitellmError):
    """Rede, timeout, 429 ou 5xx: pode tentar de novo."""


class LitellmPermanentError(LitellmError):
    """4xx (ou configuracao): nao adianta repetir igual."""


def build_chat_body(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "extra_headers": dict(CHAT_EXTRA_HEADERS),
    }
    return body


class LitellmClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        logger: logging.Logger,
        timeout: float = 180.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        retry_delays: tuple[float, ...] = RETRY_DELAYS,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.log = logger
        self._sleep = sleep
        self._retry_delays = retry_delays
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=15.0), transport=transport
        )

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        extra_headers = kwargs.pop("headers", None)
        if extra_headers:
            headers.update(extra_headers)
        last_error = "sem detalhes"
        attempts = len(self._retry_delays) + 1
        for attempt in range(attempts):
            try:
                response = self._client.request(
                    method,
                    f"{self.base_url}{path}",
                    headers=headers,
                    **kwargs,
                )
            except httpx.HTTPError as exc:
                last_error = f"erro de rede: {exc}"
            else:
                status = response.status_code
                if status < 400:
                    return response
                body = response.text[:300].replace("\n", " ")
                if status != 429 and status < 500:
                    raise LitellmPermanentError(
                        f"{path} retornou HTTP {status}: {body}"
                    )
                last_error = f"HTTP {status}: {body}"
            if attempt < len(self._retry_delays):
                delay = self._retry_delays[attempt]
                self.log.warning(
                    "%s tentativa %d/%d falhou (%s); aguardando %.1fs",
                    path,
                    attempt + 1,
                    attempts,
                    last_error,
                    delay,
                )
                self._sleep(delay)
        raise LitellmTransientError(
            f"{path} falhou apos {attempts} tentativas: {last_error}"
        )

    def transcribe(
        self,
        audio_path: Path,
        model: str,
        use_languages: bool,
        prompt: str = "",
    ) -> str:
        """POST /v1/audio/transcriptions (compativel OpenAI, multipart)."""
        suffix = audio_path.suffix.lower()
        mime = "audio/mpeg" if suffix == ".mp3" else "video/mp4"
        content = audio_path.read_bytes()
        data: dict[str, str] = {"model": model}
        if use_languages:
            data["languages[]"] = "pt"
        else:
            data["language"] = "pt"
        if prompt:
            data["prompt"] = prompt
        files = {"file": (audio_path.name, content, mime)}
        response = self._request(
            "POST", "/v1/audio/transcriptions", data=data, files=files
        )
        try:
            body = response.json()
        except ValueError as exc:
            raise LitellmTransientError(
                f"resposta invalida do STT: {exc}"
            ) from exc
        if not isinstance(body, dict):
            raise LitellmTransientError("resposta do STT nao e um objeto JSON")
        text = body.get("text", "")
        if text is None:
            return ""
        if not isinstance(text, str):
            raise LitellmTransientError("campo text da resposta do STT nao e texto")
        return text

    def chat_json(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> str:
        """POST /v1/chat/completions; devolve o content (texto) da resposta."""
        body = build_chat_body(model, system_prompt, user_prompt, temperature)
        response = self._request("POST", "/v1/chat/completions", json=body)
        try:
            data = response.json()
        except ValueError as exc:
            raise LitellmTransientError(
                f"resposta invalida do chat: {exc}"
            ) from exc
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LitellmTransientError(
                "resposta do chat sem choices[0].message.content"
            ) from exc
        if not isinstance(content, str):
            raise LitellmTransientError("content do chat nao e texto")
        return content
