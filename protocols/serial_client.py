"""
protocols/serial_client.py
Serial RS-232 / RS-485 client menggunakan pyserial.
"""

import asyncio
import platform
import serial
from typing import Dict

from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("serial")


class SerialClient(BaseProtocol):
    """
    Serial client untuk legacy instrument RS-232/RS-485.
    Expect device mengirim plain ASCII number per line.
    """

    _pool: Dict[str, "SerialClient"] = {}

    def __init__(self, config: dict):
        super().__init__(config)
        self.port = config["port"]
        self.baud = config.get("baud", 9600)
        self.bytesize = config.get("bytesize", 8)
        self.parity = config.get("parity", "N")
        self.stopbits = config.get("stopbits", 1)
        self.timeout = config.get("timeout", 2)
        self.ser: serial.Serial = None
        self._lock = asyncio.Lock()

    @classmethod
    async def get_client(cls, config: dict) -> "SerialClient":
        key = config["port"]
        if key not in cls._pool:
            c = cls(config)
            await c.connect()
            cls._pool[key] = c
        return cls._pool[key]

    async def connect(self) -> bool:
        try:
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baud,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=self.timeout,
            )
            self.connected = self.ser.is_open
            if self.connected:
                logger.info(f"[Serial] Connected: {self.port} @ {self.baud}")
            return self.connected
        except serial.SerialException as e:
            self.connected = False
            logger.error(f"[Serial] Connect error {self.port}: {e}")
            return False

    async def read_tag(self, tag_config: dict) -> TagValue:
        pi_tag = tag_config["pi_tag"]
        scale = tag_config.get("scale", 1.0)

        if not self.connected:
            await self.connect()
            if not self.connected:
                return self.make_error_value(pi_tag, "Port not open")

        async with self._lock:
            try:
                # Run blocking serial read in executor
                loop = asyncio.get_event_loop()
                raw_bytes = await loop.run_in_executor(
                    None, self.ser.readline
                )
                raw_str = raw_bytes.decode("utf-8", errors="ignore").strip()

                if not raw_str:
                    return self.make_error_value(pi_tag, "Empty response")

                raw = float(raw_str)
                value = raw * scale
                self.read_count += 1
                return self.make_good_value(pi_tag, value, raw)

            except ValueError as e:
                return self.make_error_value(pi_tag, f"Parse error: {e}")
            except serial.SerialException as e:
                self.connected = False
                self.error_count += 1
                return self.make_error_value(pi_tag, str(e))

    async def disconnect(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.connected = False
        logger.info(f"[Serial] Disconnected: {self.port}")
