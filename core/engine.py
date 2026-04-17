"""
core/engine.py
Universal polling engine — jalankan semua tag concurrent via asyncio.
"""

import asyncio
import yaml
from datetime import datetime
from typing import Dict, List

from protocols import get_protocol_client
from protocols.mqtt_client import MQTTClient
from pi.writer import PIWriter
from core.buffer import StoreForwardBuffer
from core.validator import DataValidator
from core.watchdog import ProtocolWatchdog
from core.logger import get_logger

logger = get_logger("engine")


class UniversalBridge:
    """
    Core engine PI Bridge.
    - Baca config dari tags.yaml
    - Spawn async polling task per tag
    - Validasi data
    - Write ke PI via PIWriter (AFSDK atau mock)
    - Buffer data saat PI offline
    """

    def __init__(self, config_path: str = "config/tags.yaml"):
        self.config_path = config_path
        self.config: dict = {}
        self.tags: List[dict] = []

        # State store — data terbaru semua tag
        self.data_store: Dict[str, dict] = {}

        # Stats
        self.stats = {
            "rx_total": 0,
            "write_ok": 0,
            "write_err": 0,
            "buffer_pending": 0,
            "started_at": datetime.utcnow().isoformat(),
        }

        # Components
        self.writer: PIWriter = None
        self.buffer: StoreForwardBuffer = None
        self.validator: DataValidator = DataValidator()

        self._running = False
        self._tasks: List[asyncio.Task] = []
        self._protocol_clients: Dict[str, object] = {}
        self._watchdogs: List[ProtocolWatchdog] = []

    def load_config(self):
        with open(self.config_path, "r") as f:
            self.config = yaml.safe_load(f)
        self.tags = self.config.get("tags", [])
        logger.info(f"[Engine] Config loaded: {len(self.tags)} tags from {self.config_path}")

    def _init_components(self):
        pi_server = self.config.get("pi_server", "localhost")
        engine_cfg = self.config.get("engine", {})

        self.writer = PIWriter(server_name=pi_server)
        self.buffer = StoreForwardBuffer(
            max_records=engine_cfg.get("max_buffer_records", 50000)
        )

        if self.writer.is_mock:
            logger.warning("[Engine] Running in MOCK mode — data to SQLite, not PI")
        else:
            logger.info("[Engine] Running in PI mode — data to PI Data Archive")

    async def _poll_tag(self, tag_config: dict):
        """Polling loop untuk satu tag."""
        pi_tag = tag_config["pi_tag"]
        protocol = tag_config.get("protocol", "modbus")
        interval = tag_config.get("interval", 1.0)

        # Skip event-driven tags (MQTT interval=0) — handled separately
        if interval == 0:
            return

        # Init data_store entry
        self.data_store[pi_tag] = {
            "pi_tag":    pi_tag,
            "value":     None,
            "unit":      tag_config.get("unit", ""),
            "protocol":  protocol,
            "quality":   "uncertain",
            "timestamp": None,
            "error":     None,
            "description": tag_config.get("description", ""),
        }

        while self._running:
            try:
                client = await get_protocol_client(tag_config)
                result = await client.read_tag(tag_config)

                if result.is_good:
                    # Validate
                    valid, reason = self.validator.validate(tag_config, result.value)

                    if valid:
                        # Write ke PI / mock
                        self.writer.write(pi_tag, result.value, result.timestamp)
                        self.stats["write_ok"] += 1

                        # Update store
                        self.data_store[pi_tag].update({
                            "value":     result.value,
                            "quality":   "good",
                            "timestamp": result.timestamp,
                            "error":     None,
                        })
                    else:
                        logger.warning(f"[Engine] Validation failed {pi_tag}: {reason}")
                        self.data_store[pi_tag].update({
                            "quality": "uncertain",
                            "error":   f"Validation: {reason}",
                        })
                else:
                    # Bad quality — store to buffer for retry
                    self.buffer.store(pi_tag, 0, quality="bad")
                    self.stats["write_err"] += 1
                    self.data_store[pi_tag].update({
                        "quality": "bad",
                        "error":   result.error,
                    })

                self.stats["rx_total"] += 1

            except Exception as e:
                logger.error(f"[Engine] Poll error {pi_tag}: {e}")
                self.data_store[pi_tag]["error"] = str(e)

            await asyncio.sleep(interval)

    async def _setup_mqtt_tags(self):
        """Setup subscription untuk semua MQTT tags (event-driven)."""
        mqtt_tags = [t for t in self.tags if t.get("protocol") == "mqtt"]
        if not mqtt_tags:
            return

        logger.info(f"[Engine] Setting up {len(mqtt_tags)} MQTT subscriptions")
        for tag_config in mqtt_tags:
            pi_tag = tag_config["pi_tag"]

            # Init data_store
            self.data_store[pi_tag] = {
                "pi_tag":    pi_tag,
                "value":     None,
                "unit":      tag_config.get("unit", ""),
                "protocol":  "mqtt",
                "quality":   "uncertain",
                "timestamp": None,
                "error":     None,
                "description": tag_config.get("description", ""),
            }

            # Get MQTT client dan subscribe
            client: MQTTClient = await get_protocol_client(tag_config)
            client.subscribe_tag(tag_config)

        # MQTT polling loop — baca nilai terbaru dari client setiap detik
        while self._running:
            for tag_config in mqtt_tags:
                pi_tag = tag_config["pi_tag"]
                try:
                    client: MQTTClient = await get_protocol_client(tag_config)
                    result = await client.read_tag(tag_config)

                    if result.is_good:
                        self.writer.write(pi_tag, result.value)
                        self.data_store[pi_tag].update({
                            "value":     result.value,
                            "quality":   "good",
                            "timestamp": result.timestamp,
                            "error":     None,
                        })
                        self.stats["rx_total"] += 1
                except Exception as e:
                    logger.error(f"[Engine] MQTT read error {pi_tag}: {e}")

            await asyncio.sleep(1.0)

    async def _buffer_flush_loop(self):
        """Periodically flush buffer ke PI saat koneksi kembali."""
        flush_interval = self.config.get("engine", {}).get("buffer_flush_interval", 5)
        while self._running:
            await asyncio.sleep(flush_interval)
            try:
                unsent = self.buffer.get_unsent(limit=200)
                if unsent:
                    ids = []
                    for row in unsent:
                        id_, pi_tag, value, quality, ts = row
                        self.writer.write(pi_tag, value, ts, quality)
                        ids.append(id_)
                    self.buffer.mark_sent(ids)
                    logger.info(f"[Buffer] Flushed {len(ids)} records to PI")

                self.stats["buffer_pending"] = self.buffer.pending_count()
                self.buffer.purge_old(days=7)
            except Exception as e:
                logger.error(f"[Buffer] Flush error: {e}")

    async def run(self):
        """Start semua polling tasks."""
        self._running = True
        self.load_config()
        self._init_components()

        # Polling tasks untuk tag dengan interval > 0
        polling_tags = [t for t in self.tags if t.get("interval", 1.0) > 0]
        for tag_config in polling_tags:
            task = asyncio.create_task(self._poll_tag(tag_config))
            self._tasks.append(task)

        # MQTT event-driven tags
        mqtt_task = asyncio.create_task(self._setup_mqtt_tags())
        self._tasks.append(mqtt_task)

        # Buffer flush loop
        flush_task = asyncio.create_task(self._buffer_flush_loop())
        self._tasks.append(flush_task)

        logger.info(f"[Engine] Started {len(polling_tags)} polling tasks")

        # Keep alive
        while self._running:
            await asyncio.sleep(5)

    async def stop(self):
        self._running = False
        for task in self._tasks:
            task.cancel()
        logger.info("[Engine] Stopped")

    def get_all_values(self) -> dict:
        return self.data_store

    def get_status(self) -> dict:
        from protocols.modbus_client import ModbusClient
        from protocols.opcua_client import OpcUaClient
        from protocols.mqtt_client import MQTTClient

        connections = {}
        for pool_name, pool in [
            ("modbus", ModbusClient._pool),
            ("opcua",  OpcUaClient._pool),
            ("mqtt",   MQTTClient._pool),
        ]:
            for key, client in pool.items():
                connections[f"{pool_name}:{key}"] = {
                    "connected":   client.connected,
                    "read_count":  client.read_count,
                    "error_count": client.error_count,
                }

        return {
            "running":     self._running,
            "mode":        self.writer.mode if self.writer else "unknown",
            "tags_count":  len(self.tags),
            "stats":       self.stats,
            "connections": connections,
        }
