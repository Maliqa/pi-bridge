"""
protocols/mqtt_client.py
MQTT client menggunakan paho-mqtt.
Event-driven: data masuk saat ada publish dari broker.
"""

import asyncio
import json
from typing import Dict, Optional
import paho.mqtt.client as mqtt

from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("mqtt")


class MQTTClient(BaseProtocol):
    """
    MQTT Client — event-driven, bukan polling.
    Data di-push dari device ke broker, lalu bridge subscribe.
    """

    _pool: Dict[str, "MQTTClient"] = {}

    def __init__(self, config: dict):
        super().__init__(config)
        self.broker = config["broker"]
        self.port = config.get("port", 1883)
        self.username = config.get("username")
        self.password = config.get("password")
        self.client: mqtt.Client = None

        # topic → latest value store
        self._values: Dict[str, float] = {}
        self._subscriptions: Dict[str, dict] = {}  # topic → tag_config

    @classmethod
    async def get_client(cls, config: dict) -> "MQTTClient":
        key = f"{config['broker']}:{config.get('port', 1883)}"
        if key not in cls._pool:
            c = cls(config)
            await c.connect()
            cls._pool[key] = c
        return cls._pool[key]

    async def connect(self) -> bool:
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

            if self.username:
                self.client.username_pw_set(self.username, self.password)

            self.client.on_connect = self._on_connect
            self.client.on_message = self._on_message
            self.client.on_disconnect = self._on_disconnect

            self.client.connect(self.broker, self.port, keepalive=60)
            self.client.loop_start()  # background thread

            # Wait for connection
            await asyncio.sleep(1.5)
            return self.connected

        except Exception as e:
            self.connected = False
            logger.error(f"[MQTT] Connect error {self.broker}: {e}")
            return False

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            self.connected = True
            logger.info(f"[MQTT] Connected: {self.broker}:{self.port}")
            # Re-subscribe semua topic yang sudah terdaftar
            for topic in self._subscriptions:
                client.subscribe(topic)
        else:
            self.connected = False
            logger.error(f"[MQTT] Connect failed: reason={reason_code}")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        logger.warning(f"[MQTT] Disconnected: {self.broker}")

    def _on_message(self, client, userdata, msg):
        topic = msg.topic
        try:
            payload = msg.payload.decode("utf-8").strip()

            # Support JSON payload: {"value": 42.5} atau plain number
            try:
                data = json.loads(payload)
                if isinstance(data, dict):
                    value = float(data.get("value", data.get("v", 0)))
                else:
                    value = float(data)
            except (json.JSONDecodeError, ValueError):
                value = float(payload)

            tag_config = self._subscriptions.get(topic, {})
            scale = tag_config.get("scale", 1.0)
            self._values[topic] = value * scale

        except Exception as e:
            logger.error(f"[MQTT] Parse error topic={topic}: {e}")

    def subscribe_tag(self, tag_config: dict):
        """Register topic subscription untuk satu tag."""
        topic = tag_config["topic"]
        self._subscriptions[topic] = tag_config
        if self.connected:
            self.client.subscribe(topic)
        logger.info(f"[MQTT] Subscribed: {topic}")

    async def read_tag(self, tag_config: dict) -> TagValue:
        """Return nilai terbaru dari topic ini."""
        pi_tag = tag_config["pi_tag"]
        topic = tag_config["topic"]

        if topic not in self._subscriptions:
            self.subscribe_tag(tag_config)

        value = self._values.get(topic)
        if value is None:
            return self.make_error_value(pi_tag, "No data received yet")

        return self.make_good_value(pi_tag, value)

    async def disconnect(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
        self.connected = False
