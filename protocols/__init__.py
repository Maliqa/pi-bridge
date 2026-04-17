"""
protocols/__init__.py
Protocol factory — return client yang sesuai berdasarkan config.
"""

from .modbus_client import ModbusClient
from .opcua_client import OpcUaClient
from .opcda_client import OpcDaClient
from .mqtt_client import MQTTClient
from .serial_client import SerialClient
from .rest_client import RestClient

PROTOCOL_MAP = {
    "modbus": ModbusClient,
    "opcua":  OpcUaClient,
    "opcda":  OpcDaClient,
    "mqtt":   MQTTClient,
    "serial": SerialClient,
    "rest":   RestClient,
}


async def get_protocol_client(tag_config: dict):
    """
    Factory function — return connected client berdasarkan protocol.
    Semua client menggunakan connection pooling.
    """
    proto = tag_config.get("protocol", "modbus").lower()

    if proto not in PROTOCOL_MAP:
        raise ValueError(f"Unknown protocol: {proto}. Options: {list(PROTOCOL_MAP.keys())}")

    cls = PROTOCOL_MAP[proto]

    # Semua client support pooling via get_client classmethod
    if hasattr(cls, "get_client"):
        return await cls.get_client(tag_config)
    else:
        client = cls(tag_config)
        await client.connect()
        return client
