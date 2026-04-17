"""
protocols/opcda_client.py
OPC DA client menggunakan OpenOPC.
WINDOWS ONLY - requires DCOM & OpenOPC gateway.

Di Linux/Android mode: return simulated/mock value untuk testing.
"""

import platform
from .base import BaseProtocol, TagValue
from core.logger import get_logger

logger = get_logger("opcda")

IS_WINDOWS = platform.system() == "Windows"

if IS_WINDOWS:
    try:
        import openopc
        HAS_OPENOPC = True
    except ImportError:
        HAS_OPENOPC = False
        logger.warning("[OPC DA] openopc not installed. pip install openopc-python3x")
else:
    HAS_OPENOPC = False
    logger.warning("[OPC DA] Running on non-Windows. OPC DA disabled (mock mode).")


class OpcDaClient(BaseProtocol):
    """
    OPC DA Client.
    Windows: pakai OpenOPC library.
    Linux/Android: return mock value untuk testing.
    """

    def __init__(self, config: dict):
        super().__init__(config)
        self.server_name = config["server"]
        self.opc = None

    async def connect(self) -> bool:
        if not IS_WINDOWS or not HAS_OPENOPC:
            logger.warning(f"[OPC DA] Mock mode — {self.server_name}")
            self.connected = True  # Mock connected
            return True

        try:
            self.opc = openopc.client()
            self.opc.connect(self.server_name)
            self.connected = True
            logger.info(f"[OPC DA] Connected: {self.server_name}")
            return True
        except Exception as e:
            self.connected = False
            logger.error(f"[OPC DA] Connect error: {e}")
            return False

    async def read_tag(self, tag_config: dict) -> TagValue:
        pi_tag = tag_config["pi_tag"]
        opc_tag = tag_config["tag"]
        scale = tag_config.get("scale", 1.0)

        # Mock mode for non-Windows
        if not IS_WINDOWS or not HAS_OPENOPC:
            import random
            mock_val = random.uniform(
                tag_config.get("range_lo", 0),
                tag_config.get("range_hi", 100)
            )
            return self.make_good_value(pi_tag, mock_val * scale)

        if not self.connected:
            await self.connect()
            if not self.connected:
                return self.make_error_value(pi_tag, "Not connected")

        try:
            value, quality, timestamp = self.opc.read(opc_tag)
            if quality != "Good":
                return self.make_error_value(pi_tag, f"OPC quality: {quality}")
            scaled = float(value) * scale
            self.read_count += 1
            return self.make_good_value(pi_tag, scaled, float(value))
        except Exception as e:
            self.error_count += 1
            self.connected = False
            return self.make_error_value(pi_tag, str(e))

    async def disconnect(self):
        if self.opc and IS_WINDOWS:
            try:
                self.opc.close()
            except Exception:
                pass
        self.connected = False
