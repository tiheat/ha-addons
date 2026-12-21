"""Publicacao MQTT (paho-mqtt v2) com descoberta do broker pelo Supervisor."""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Mapping
from typing import Any

import httpx
import paho.mqtt.client as mqtt

from .config import Config
from .payloads import STATUS_TOPIC, discovery_configs


def _json_payload(payload: Mapping[str, Any] | str) -> str:
    if isinstance(payload, str):
        return payload
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _reason_is_failure(reason_code: Any) -> bool:
    is_failure = getattr(reason_code, "is_failure", None)
    if is_failure is not None:
        return bool(is_failure)
    try:
        return int(reason_code) != 0
    except (TypeError, ValueError):
        return reason_code not in (None, 0, "Success", "Normal disconnection")


class NullPublisher:
    """shadow_mode: guarda nada, nao conecta no MQTT e so registra no log."""

    def __init__(self, logger: logging.Logger):
        self.log = logger

    @property
    def is_connected(self) -> bool:
        return False

    def ensure_started(self) -> bool:
        return False

    def publish_state(self, topic: str, payload: Mapping[str, Any] | str) -> None:
        body = _json_payload(payload)
        self.log.info(
            "shadow_mode: publish suprimido em %s (%d bytes)", topic, len(body)
        )
        self.log.debug("shadow_mode: payload %s = %s", topic, body)

    def disconnect(self) -> None:
        pass


class MqttPublisher:
    def __init__(self, config: Config, logger: logging.Logger):
        self.config = config
        self.log = logger
        self._lock = threading.RLock()
        self._states: dict[str, str] = {}
        self._client: mqtt.Client | None = None
        self._started = False
        self._connected = False
        self._closing = False

    @property
    def is_connected(self) -> bool:
        return self._connected

    # cache de estados (republicados a cada connect) -----------------------
    def publish_state(self, topic: str, payload: Mapping[str, Any] | str) -> None:
        body = _json_payload(payload)
        with self._lock:
            self._states[topic] = body
            client = self._client
            connected = self._connected
        if client is not None and connected:
            self._send(client, topic, body)

    def _send(
        self, client: mqtt.Client, topic: str, body: str, retain: bool = True
    ) -> None:
        try:
            info = client.publish(topic, body, qos=1, retain=retain)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                self.log.warning(
                    "MQTT publish falhou em %s (rc=%s)", topic, info.rc
                )
        except Exception as exc:  # pragma: no cover - falha rara do paho
            self.log.warning("MQTT publish falhou em %s: %s", topic, exc)

    # descoberta do broker -------------------------------------------------
    def _resolve_broker(self) -> tuple[str, int, str, str]:
        if self.config.mqtt_host:
            return (
                self.config.mqtt_host,
                self.config.mqtt_port,
                self.config.mqtt_username,
                self.config.mqtt_password,
            )
        token = os.environ.get("SUPERVISOR_TOKEN", "")
        if not token:
            raise RuntimeError(
                "SUPERVISOR_TOKEN ausente: nao da para descobrir o MQTT do Supervisor"
            )
        response = httpx.get(
            "http://supervisor/services/mqtt",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("result") != "ok":
            raise RuntimeError(f"Supervisor nao retornou o servico MQTT: {body!r}")
        data = body.get("data") or {}
        host = str(data.get("host") or "").strip()
        if not host:
            raise RuntimeError("Supervisor retornou o servico MQTT sem host")
        port = int(data.get("port") or 1883)
        username = str(data.get("username") or "")
        password = str(data.get("password") or "")
        return host, port, username, password

    # conexao --------------------------------------------------------------
    def _build_client(self) -> mqtt.Client:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="transcritor",
            protocol=mqtt.MQTTv311,
        )
        if self.config.mqtt_username:
            client.username_pw_set(
                self.config.mqtt_username, self.config.mqtt_password or None
            )
        client.will_set(STATUS_TOPIC, "offline", qos=1, retain=True)
        client.reconnect_delay_set(min_delay=1, max_delay=60)
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        return client

    def ensure_started(self) -> bool:
        """Cria e conecta o cliente uma vez; falhas sao tentadas de novo depois."""
        with self._lock:
            if self._started and self._client is not None:
                return True
        try:
            host, port, username, password = self._resolve_broker()
        except Exception as exc:
            self.log.warning("MQTT: nao foi possivel descobrir o broker: %s", exc)
            return False
        client = self._build_client()
        # Quando o broker vem do Supervisor, usa as credenciais dele.
        if username and username != self.config.mqtt_username:
            client.username_pw_set(username, password or None)
        try:
            client.connect(host, port, keepalive=60)
        except Exception as exc:
            self.log.warning(
                "MQTT: falha ao conectar em %s:%s (%s); tentando de novo no proximo ciclo",
                host,
                port,
                exc,
            )
            return False
        with self._lock:
            self._client = client
            self._started = True
            self._closing = False
        client.loop_start()
        self.log.info("MQTT: conexao iniciada com %s:%s", host, port)
        return True

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Any,
        reason_code: Any,
        properties: Any,
    ) -> None:
        if _reason_is_failure(reason_code):
            self.log.warning("MQTT: broker recusou a conexao: %s", reason_code)
            return
        with self._lock:
            self._connected = True
            states = list(self._states.items())
        self.log.info("MQTT: conectado; publicando status e discovery")
        self._send(client, STATUS_TOPIC, "online")
        for topic, payload in discovery_configs().items():
            self._send(
                client,
                topic,
                json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            )
        for topic, body in states:
            if topic != STATUS_TOPIC:
                self._send(client, topic, body)

    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        disconnect_flags: Any,
        reason_code: Any,
        properties: Any,
    ) -> None:
        with self._lock:
            self._connected = False
            closing = self._closing
        if closing:
            self.log.info("MQTT: desconectado (%s)", reason_code)
        else:
            self.log.warning(
                "MQTT: conexao caiu (%s); reconectando em segundo plano", reason_code
            )

    def disconnect(self) -> None:
        with self._lock:
            self._closing = True
            client = self._client
            self._client = None
            self._started = False
            connected = self._connected
            self._connected = False
        if client is None:
            return
        if connected:
            try:
                info = client.publish(
                    STATUS_TOPIC, "offline", qos=1, retain=True
                )
                info.wait_for_publish(timeout=2)
            except Exception as exc:  # pragma: no cover
                self.log.warning("MQTT: falha ao publicar offline: %s", exc)
        try:
            client.disconnect()
        except Exception:  # pragma: no cover
            pass
        try:
            client.loop_stop()
        except Exception:  # pragma: no cover
            pass
