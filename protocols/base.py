"""
protocols/base.py
Abstract base class untuk semua protocol client.
Setiap protocol harus implement interface ini.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass
class TagValue:
    """Hasil baca dari device."""
    pi_tag: str
    value: Optional[float]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    raw: Optional[float] = None
    quality: str = "good"       # good | bad | uncertain
    error: Optional[str] = None
    protocol: str = ""

    @property
    def is_good(self) -> bool:
        return self.quality == "good" and self.error is None


class BaseProtocol(ABC):
    """
    Abstract base untuk semua protocol client.
    Implement connect(), read_tag(), disconnect().
    """

    def __init__(self, config: dict):
        self.config = config
        self.connected = False
        self.error_count = 0
        self.read_count = 0

    @abstractmethod
    async def connect(self) -> bool:
        """Connect ke device. Return True jika sukses."""
        pass

    @abstractmethod
    async def read_tag(self, tag_config: dict) -> TagValue:
        """Baca satu tag dari device."""
        pass

    @abstractmethod
    async def disconnect(self):
        """Putus koneksi."""
        pass

    def make_error_value(self, pi_tag: str, error: str) -> TagValue:
        return TagValue(
            pi_tag=pi_tag,
            value=None,
            quality="bad",
            error=error,
            protocol=self.__class__.__name__,
        )

    def make_good_value(self, pi_tag: str, value: float, raw: float = None) -> TagValue:
        return TagValue(
            pi_tag=pi_tag,
            value=value,
            raw=raw,
            quality="good",
            protocol=self.__class__.__name__,
        )
