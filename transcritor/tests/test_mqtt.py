import json
import logging
from types import SimpleNamespace

import pytest

from transcritor.mqtt import MqttPublisher, NullPublisher, _reason_is_failure
from transcritor.payloads import (
    FALA_TOPIC,
    FALAS_SEMANA_TOPIC,
    FOFOCA_TOPIC,
    RESUMO_TOPIC,
    RESUMOS_TOPIC,
    STATUS_TOPIC,
    discovery_configs,
)


class FakeClient:
    def __init__(self):
        self.published = []

    def publish(self, topic, payload, qos=0, retain=False):
        self.published.append(
            {"topic": topic, "payload": payload, "qos": qos, "retain": retain}
        )
        return SimpleNamespace(rc=0)


def test_on_connect_publica_status_discovery_e_estados(make_config):
    config = make_config(mqtt_host="broker.local")
    publisher = MqttPublisher(config, logging.getLogger("test-mqtt"))
    publisher.publish_state(
        FALA_TOPIC, {"texto": "oi", "h": "10:00", "cam": "cam", "dia": "2026-12-21"}
    )
    client = FakeClient()
    publisher._on_connect(client, None, None, 0, None)

    published = client.published
    topics = [item["topic"] for item in published]
    assert topics[0] == STATUS_TOPIC
    assert published[0]["payload"] == "online"
    assert published[0]["qos"] == 1
    assert published[0]["retain"] is True

    discovery = discovery_configs()
    for topic in discovery:
        assert topic in topics
    for item in published:
        assert item["qos"] == 1
        assert item["retain"] is True

    fala_items = [item for item in published if item["topic"] == FALA_TOPIC]
    assert len(fala_items) == 1
    assert json.loads(fala_items[0]["payload"]) == {
        "texto": "oi",
        "h": "10:00",
        "cam": "cam",
        "dia": "2026-12-21",
    }

    resumo_item = next(i for i in published if i["topic"] == discovery_configs_key("resumo_diario"))
    parsed = json.loads(resumo_item["payload"])
    assert parsed["unique_id"] == "transcritor_resumo_diario"
    assert parsed["device"]["identifiers"] == ["transcritor_nitro5"]


def discovery_configs_key(key):
    return f"homeassistant/sensor/transcritor/{key}/config"


def test_on_connect_ignora_reason_code_falha(make_config):
    config = make_config(mqtt_host="broker.local")
    publisher = MqttPublisher(config, logging.getLogger("test-mqtt"))
    client = FakeClient()
    publisher._on_connect(client, None, None, SimpleNamespace(is_failure=True), None)
    assert client.published == []


def test_null_publisher_nao_conecta(caplog):
    caplog.set_level(logging.INFO)
    publisher = NullPublisher(logging.getLogger("test-mqtt-null"))
    assert publisher.ensure_started() is False
    assert publisher.is_connected is False
    publisher.publish_state(FALA_TOPIC, {"texto": "x"})
    assert "shadow_mode" in caplog.text
    publisher.disconnect()


def test_resolve_broker_usa_config_quando_host_definido(make_config):
    config = make_config(
        mqtt_host="broker.local",
        mqtt_port=1884,
        mqtt_username="u",
        mqtt_password="p",
    )
    publisher = MqttPublisher(config, logging.getLogger("test-mqtt"))
    assert publisher._resolve_broker() == ("broker.local", 1884, "u", "p")


def test_resolve_broker_sem_token_falha(make_config, monkeypatch):
    monkeypatch.delenv("SUPERVISOR_TOKEN", raising=False)
    config = make_config(mqtt_host="")
    publisher = MqttPublisher(config, logging.getLogger("test-mqtt"))
    with pytest.raises(RuntimeError, match="SUPERVISOR_TOKEN"):
        publisher._resolve_broker()


def test_resolve_broker_pelo_supervisor(make_config, monkeypatch):
    monkeypatch.setenv("SUPERVISOR_TOKEN", "token-teste")

    def fake_get(url, headers=None, timeout=None):
        assert url == "http://supervisor/services/mqtt"
        assert headers == {"Authorization": "Bearer token-teste"}
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "result": "ok",
                "data": {
                    "host": "core-mosquitto",
                    "port": 1883,
                    "username": "addons",
                    "password": "senha",
                },
            },
        )

    monkeypatch.setattr("transcritor.mqtt.httpx.get", fake_get)
    config = make_config(mqtt_host="")
    publisher = MqttPublisher(config, logging.getLogger("test-mqtt"))
    assert publisher._resolve_broker() == (
        "core-mosquitto",
        1883,
        "addons",
        "senha",
    )


def test_reason_is_failure():
    assert _reason_is_failure(0) is False
    assert _reason_is_failure(5) is True
    assert _reason_is_failure(SimpleNamespace(is_failure=False)) is False
    assert _reason_is_failure(SimpleNamespace(is_failure=True)) is True
