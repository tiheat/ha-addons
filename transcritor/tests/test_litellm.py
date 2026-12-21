import json
import logging

import httpx
import pytest

from transcritor.litellm import (
    LitellmClient,
    LitellmPermanentError,
    LitellmTransientError,
    build_chat_body,
)


def make_client(handler, **kwargs):
    return LitellmClient(
        "http://lite:4000",
        "chave-teste",
        logging.getLogger("test-litellm"),
        transport=httpx.MockTransport(handler),
        sleep=lambda _delay: None,
        **kwargs,
    )


def test_build_chat_body_sempre_inclui_extra_headers():
    body = build_chat_body("falas-llm", "sys", "user", 0.2)
    assert body["extra_headers"] == {"x-opencode-session": "transcritor"}
    assert body["model"] == "falas-llm"
    assert body["temperature"] == 0.2
    assert body["messages"] == [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "user"},
    ]


def test_chat_json_envia_extra_headers_bearer_e_modelo():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"resumo": "ok"}'}}]}
        )

    client = make_client(handler)
    out = client.chat_json("falas-llm", "sys", "user", temperature=0.2)
    assert out == '{"resumo": "ok"}'
    assert seen["auth"] == "Bearer chave-teste"
    assert seen["path"] == "/v1/chat/completions"
    assert seen["body"]["model"] == "falas-llm"
    assert seen["body"]["extra_headers"] == {"x-opencode-session": "transcritor"}
    assert seen["body"]["messages"][0] == {"role": "system", "content": "sys"}
    assert seen["body"]["messages"][1] == {"role": "user", "content": "user"}
    client.close()


@pytest.mark.parametrize("use_languages", [True, False])
def test_transcribe_multipart_languages(tmp_path, use_languages):
    audio = tmp_path / "audio.mp3"
    audio.write_bytes(b"fake-mp3")
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        seen["path"] = request.url.path
        seen["content"] = request.content
        return httpx.Response(200, json={"text": "olá mundo"})

    client = make_client(handler, retry_delays=())
    out = client.transcribe(audio, "transcricao", use_languages, prompt="nomes")
    assert out == "olá mundo"
    assert seen["auth"] == "Bearer chave-teste"
    assert seen["path"] == "/v1/audio/transcriptions"
    content = seen["content"]
    assert b'name="model"' in content
    assert b"transcricao" in content
    assert b'name="file"' in content
    assert b"audio/mpeg" in content
    assert b'name="prompt"' in content
    if use_languages:
        assert b'name="languages[]"' in content
        assert b"\r\n\r\npt\r\n" in content
        assert b'name="language"' not in content
    else:
        assert b'name="language"' in content
        assert b"languages[]" not in content
    client.close()


def test_retry_em_5xx_e_429(tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")
    responses = [
        httpx.Response(500, text="erro"),
        httpx.Response(429, text="calma"),
        httpx.Response(200, json={"text": "ok"}),
    ]
    sleeps = []
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return responses.pop(0)

    client = LitellmClient(
        "http://lite:4000",
        "k",
        logging.getLogger("test-litellm"),
        transport=httpx.MockTransport(handler),
        sleep=sleeps.append,
        retry_delays=(1.0, 2.0, 3.0),
    )
    assert client.transcribe(audio, "m", True) == "ok"
    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]
    client.close()


def test_retry_em_erro_de_rede(tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("sem rede", request=request)
        return httpx.Response(200, json={"text": "depois"})

    client = make_client(handler, retry_delays=(0.5,))
    assert client.transcribe(audio, "m", False) == "depois"
    assert calls["n"] == 2
    client.close()


def test_retry_3x_e_depois_transient_error(tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")
    calls = []
    sleeps = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503, text="indisponivel")

    client = LitellmClient(
        "http://lite:4000",
        "k",
        logging.getLogger("test-litellm"),
        transport=httpx.MockTransport(handler),
        sleep=sleeps.append,
        retry_delays=(0.1, 0.2, 0.3),
    )
    with pytest.raises(LitellmTransientError):
        client.transcribe(audio, "m", True)
    assert len(calls) == 4
    assert sleeps == [0.1, 0.2, 0.3]
    client.close()


def test_4xx_permanente_nao_retenta(tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(400, text="modelo invalido")

    client = make_client(handler)
    with pytest.raises(LitellmPermanentError, match="HTTP 400"):
        client.transcribe(audio, "m", True)
    assert len(calls) == 1
    client.close()


def test_chat_resposta_estrutura_invalida_e_transitoria():
    def handler(request):
        return httpx.Response(200, json={"choices": []})

    client = make_client(handler, retry_delays=())
    with pytest.raises(LitellmTransientError):
        client.chat_json("m", "s", "u")
    client.close()
