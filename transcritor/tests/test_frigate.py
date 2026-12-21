import logging

import httpx
import pytest

from transcritor.frigate import (
    FrigateClient,
    FrigatePermanentError,
    FrigateTransientError,
)


def make_client(handler):
    return FrigateClient(
        "http://frigate:5000",
        logging.getLogger("test-frigate"),
        transport=httpx.MockTransport(handler),
    )


def test_list_events_pagina_e_parametros():
    calls = []

    def handler(request):
        params = dict(request.url.params)
        calls.append(params)
        assert request.url.path == "/api/events"
        if "before" not in params:
            page = [
                {"id": f"e{i}", "start_time": 2000.0 - i * 0.5}
                for i in range(1000)
            ]
        else:
            page = [
                {"id": "velho1", "start_time": 500.0},
                {"id": "velho2", "start_time": 400.0},
            ]
        return httpx.Response(200, json=page)

    client = make_client(handler)
    events = client.list_events(after=100.0)
    assert len(events) == 1002
    assert calls[0] == {
        "labels": "speech",
        "has_clip": "1",
        "after": "100",
        "limit": "1000",
    }
    assert len(calls) == 2
    assert calls[1]["after"] == "100"
    assert float(calls[1]["before"]) == pytest.approx(1500.499999)
    assert calls[1]["labels"] == "speech"
    assert calls[1]["has_clip"] == "1"
    assert calls[1]["limit"] == "1000"
    client.close()


def test_list_events_resposta_invalida_e_transitoria():
    def handler(request):
        return httpx.Response(200, json={"nao": "lista"})

    client = make_client(handler)
    with pytest.raises(FrigateTransientError):
        client.list_events(0)
    client.close()

    def handler_500(request):
        return httpx.Response(500, text="erro")

    client = make_client(handler_500)
    with pytest.raises(FrigateTransientError):
        client.list_events(0)
    client.close()


def test_download_clip_sucesso(tmp_path):
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        return httpx.Response(200, content=b"conteudo-do-clipe")

    client = make_client(handler)
    dest = tmp_path / "clip.mp4"
    client.download_clip("1797.1-abc", dest)
    assert dest.read_bytes() == b"conteudo-do-clipe"
    assert seen["path"] == "/api/events/1797.1-abc/clip.mp4"
    client.close()


def test_download_clip_404_permanente_e_500_transitorio(tmp_path):
    client = make_client(lambda request: httpx.Response(404))
    dest = tmp_path / "clip.mp4"
    with pytest.raises(FrigatePermanentError):
        client.download_clip("x", dest)
    assert not dest.exists()
    client.close()

    client = make_client(lambda request: httpx.Response(503))
    with pytest.raises(FrigateTransientError):
        client.download_clip("x", dest)
    assert not dest.exists()
    client.close()
