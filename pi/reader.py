"""
pi/reader.py
Baca data dari PI Data Archive via AF SDK atau mock SQLite.
"""

import platform
from core.logger import get_logger

logger = get_logger("pi_reader")

IS_WINDOWS = platform.system() == "Windows"
AF_SDK_AVAILABLE = False

if IS_WINDOWS:
    try:
        import sys, clr
        sys.path.append(r"C:\Program Files (x86)\PIPC\AF\PublicAssemblies\4.0")
        clr.AddReference("OSIsoft.AFSDK")
        from OSIsoft.AF.PI import PIServers, PIPoint
        from OSIsoft.AF.Time import AFTimeRange, AFTimeSpan, AFBoundaryType
        AF_SDK_AVAILABLE = True
    except Exception:
        pass


class PIReader:
    """Read values dari PI Data Archive."""

    def __init__(self, writer=None):
        """Pass writer instance untuk akses mock db jika AF SDK tidak ada."""
        self.writer = writer
        self._pi_server = None

        if AF_SDK_AVAILABLE:
            try:
                self._pi_server = PIServers().DefaultPIServer
                self._pi_server.Connect()
            except Exception as e:
                logger.warning(f"[PI Reader] AFSDK connect failed: {e}")

    def get_snapshot(self, pi_tag: str) -> dict:
        """Baca nilai terbaru satu tag."""
        if AF_SDK_AVAILABLE and self._pi_server:
            try:
                pt = PIPoint.FindPIPoint(self._pi_server, pi_tag)
                snap = pt.Snapshot()
                return {
                    "pi_tag": pi_tag,
                    "value": float(str(snap.Value)),
                    "timestamp": str(snap.Timestamp),
                    "quality": "good" if snap.IsGood else "bad",
                }
            except Exception as e:
                return {"pi_tag": pi_tag, "error": str(e)}

        # Mock fallback
        if self.writer:
            return self.writer.get_snapshot(pi_tag)
        return {}

    def get_history(self, pi_tag: str, start: str = "*-1h", end: str = "*", max_count: int = 1000) -> list:
        """Baca historical data."""
        if AF_SDK_AVAILABLE and self._pi_server:
            try:
                pt = PIPoint.FindPIPoint(self._pi_server, pi_tag)
                time_range = AFTimeRange(start, end)
                recorded = pt.RecordedValues(
                    time_range,
                    AFBoundaryType.Inside,
                    None, False, max_count
                )
                return [
                    {"value": float(str(v.Value)), "timestamp": str(v.Timestamp)}
                    for v in recorded
                ]
            except Exception as e:
                logger.error(f"[PI Reader] History error {pi_tag}: {e}")
                return []

        if self.writer:
            return self.writer.get_history(pi_tag, limit=max_count)
        return []
