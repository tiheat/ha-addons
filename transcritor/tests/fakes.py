import json
from typing import Any


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[tuple[str, Any]] = []
        self.is_connected = True
        self.disconnected = False

    def publish_state(self, topic: str, payload: Any) -> None:
        if isinstance(payload, dict):
            payload = json.loads(json.dumps(payload))
        self.published.append((topic, payload))

    def ensure_started(self) -> bool:
        return True

    def disconnect(self) -> None:
        self.disconnected = True

    def by_topic(self, topic: str) -> list[Any]:
        return [payload for current, payload in self.published if current == topic]


class FakeFrigate:
    def __init__(self, events: list[dict[str, Any]] | None = None) -> None:
        self.events = list(events or [])
        self.afters: list[float] = []
        self.downloads: list[str] = []
        self.error: Exception | None = None

    def list_events(self, after: float) -> list[dict[str, Any]]:
        self.afters.append(after)
        return list(self.events)

    def download_clip(self, event_id: str, dest) -> None:
        if self.error is not None:
            raise self.error
        dest.write_bytes(b"fake-clip")
        self.downloads.append(event_id)

    def close(self) -> None:
        pass


class FakeLitellm:
    def __init__(
        self,
        text: str = "Bom dia, pessoal!",
        transcribe_errors: list[Exception] | None = None,
        chat_responses: list[Any] | None = None,
    ) -> None:
        self.text = text
        self.transcribe_errors = list(transcribe_errors or [])
        self.chat_responses = list(chat_responses or [])
        self.transcribe_calls: list[dict[str, Any]] = []
        self.chat_calls: list[dict[str, Any]] = []

    def transcribe(self, audio_path, model, use_languages, prompt="") -> str:
        self.transcribe_calls.append(
            {
                "audio_path": audio_path,
                "model": model,
                "use_languages": use_languages,
                "prompt": prompt,
            }
        )
        if self.transcribe_errors:
            raise self.transcribe_errors.pop(0)
        return self.text

    def chat_json(
        self, model, system_prompt, user_prompt, temperature=0.2
    ) -> str:
        self.chat_calls.append(
            {
                "model": model,
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "temperature": temperature,
            }
        )
        if not self.chat_responses:
            raise AssertionError("chat_json inesperado no teste")
        response = self.chat_responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def close(self) -> None:
        pass
