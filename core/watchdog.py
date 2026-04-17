"""
core/watchdog.py
Watchdog untuk auto-reconnect semua protocol client.
"""

import asyncio
from core.logger import get_logger

logger = get_logger("watchdog")


class ProtocolWatchdog:
    """
    Monitor koneksi satu protocol client.
    Auto-reconnect dengan exponential backoff.
    """

    def __init__(self, name: str, client, check_interval: int = 30):
        self.name = name
        self.client = client
        self.check_interval = check_interval
        self.retry_count = 0
        self.max_delay = 300  # 5 menit max
        self._running = False

    async def run(self):
        self._running = True
        while self._running:
            await asyncio.sleep(self.check_interval)

            if not self.client.connected:
                delay = min(2 ** self.retry_count, self.max_delay)
                logger.warning(
                    f"[Watchdog] {self.name} disconnected. "
                    f"Retry #{self.retry_count + 1} in {delay}s"
                )
                await asyncio.sleep(delay)

                try:
                    ok = await self.client.connect()
                    if ok:
                        self.retry_count = 0
                        logger.info(f"[Watchdog] {self.name} reconnected OK")
                    else:
                        self.retry_count += 1
                except Exception as e:
                    self.retry_count += 1
                    logger.error(f"[Watchdog] {self.name} reconnect failed: {e}")
            else:
                self.retry_count = 0  # reset counter saat connected

    def stop(self):
        self._running = False
