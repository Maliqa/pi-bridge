"""
protocols/modbus_client.py
Modbus TCP protocol client menggunakan pymodbus.
Support: FC01 (Coils), FC02 (Discrete), FC03 (Holding Reg), FC04 (Input Reg)
"""

import asyncio
from typing import Dict
from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ModbusException

from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("modbus")


class ModbusClient(BaseProtocol):
    """
    Modbus TCP Client.
    Satu instance per host:port — shared untuk semua tag dari device yang sama.
    """

    # Pool: reuse koneksi untuk host yang sama
    _pool: Dict[str, "ModbusClient"] = {}

    def __init__(self, config: dict):
        super().__init__(config)
        self.host = config["host"]
        self.port = config.get("port", 502)
        self.client: AsyncModbusTcpClient = None
        self._lock = asyncio.Lock()

    @classmethod
    async def get_client(cls, config: dict) -> "ModbusClient":
        """Get or create pooled client untuk host ini."""
        key = f"{config['host']}:{config.get('port', 502)}"
        if key not in cls._pool:
            c = cls(config)
            await c.connect()
            cls._pool[key] = c
        return cls._pool[key]

    async def connect(self) -> bool:
        try:
            self.client = AsyncModbusTcpClient(self.host, port=self.port)
            result = await self.client.connect()
            self.connected = result
            if result:
                logger.info(f"[Modbus] Connected: {self.host}:{self.port}")
            else:
                logger.error(f"[Modbus] Failed: {self.host}:{self.port}")
            return result
        except Exception as e:
            self.connected = False
            logger.error(f"[Modbus] Connect error: {e}")
            return False

    async def read_tag(self, tag_config: dict) -> TagValue:
        pi_tag = tag_config["pi_tag"]
        address = tag_config.get("address", 0)
        slave_id = tag_config.get("slave_id", 1)
        scale = tag_config.get("scale", 1.0)
        fc = tag_config.get("function_code", 3)  # default FC03

        if not self.connected or not self.client.connected:
            await self.connect()
            if not self.connected:
                return self.make_error_value(pi_tag, "Not connected")

        async with self._lock:
            try:
                # Route ke function code yang sesuai
                if fc == 1:
                    result = await self.client.read_coils(address, 1, slave=slave_id)
                    raw = int(result.bits[0])
                elif fc == 2:
                    result = await self.client.read_discrete_inputs(address, 1, slave=slave_id)
                    raw = int(result.bits[0])
                elif fc == 4:
                    result = await self.client.read_input_registers(address, 1, slave=slave_id)
                    raw = result.registers[0]
                else:  # FC03 default
                    result = await self.client.read_holding_registers(address, 1, slave=slave_id)
                    raw = result.registers[0]

                if hasattr(result, 'isError') and result.isError():
                    return self.make_error_value(pi_tag, f"Modbus error: {result}")

                value = float(raw) * scale
                self.read_count += 1
                return self.make_good_value(pi_tag, value, raw)

            except ModbusException as e:
                self.error_count += 1
                self.connected = False
                return self.make_error_value(pi_tag, str(e))
            except Exception as e:
                self.error_count += 1
                return self.make_error_value(pi_tag, str(e))

    async def disconnect(self):
        if self.client:
            self.client.close()
            self.connected = False
            logger.info(f"[Modbus] Disconnected: {self.host}")
