"""
protocols/opcua_client.py
OPC UA client menggunakan asyncua.
Cross-platform: Windows & Linux.
"""

import asyncio
from typing import Dict
from asyncua import Client as OPCUAClient
from asyncua.common.node import Node

from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("opcua")


class OpcUaClient(BaseProtocol):
    """
    OPC UA Client.
    Satu instance per server URL.
    """

    _pool: Dict[str, "OpcUaClient"] = {}

    def __init__(self, config: dict):
        super().__init__(config)
        self.url = config["url"]
        self.username = config.get("username")
        self.password = config.get("password")
        self.client: OPCUAClient = None
        self._lock = asyncio.Lock()

    @classmethod
    async def get_client(cls, config: dict) -> "OpcUaClient":
        key = config["url"]
        if key not in cls._pool:
            c = cls(config)
            await c.connect()
            cls._pool[key] = c
        return cls._pool[key]

    async def connect(self) -> bool:
        try:
            self.client = OPCUAClient(self.url)
            if self.username:
                self.client.set_user(self.username)
                self.client.set_password(self.password)
            await self.client.connect()
            self.connected = True
            logger.info(f"[OPC UA] Connected: {self.url}")
            return True
        except Exception as e:
            self.connected = False
            logger.error(f"[OPC UA] Connect error {self.url}: {e}")
            return False

    async def read_tag(self, tag_config: dict) -> TagValue:
        pi_tag = tag_config["pi_tag"]
        node_id = tag_config["node_id"]
        scale = tag_config.get("scale", 1.0)

        if not self.connected:
            await self.connect()
            if not self.connected:
                return self.make_error_value(pi_tag, "Not connected")

        async with self._lock:
            try:
                node: Node = self.client.get_node(node_id)
                raw = await node.read_value()
                value = float(raw) * scale
                self.read_count += 1
                return self.make_good_value(pi_tag, value, float(raw))
            except Exception as e:
                self.error_count += 1
                self.connected = False
                return self.make_error_value(pi_tag, str(e))

    async def disconnect(self):
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass
            self.connected = False
            logger.info(f"[OPC UA] Disconnected: {self.url}")
