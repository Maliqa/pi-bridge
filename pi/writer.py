"""
pi/writer.py
PI Data Archive writer via AF SDK (Windows) atau Mock mode (Linux/Android).

Windows: pakai pythonnet + OSIsoft.AFSDK.dll
Linux/Android: simpan ke SQLite local (simulate PI Archive)
"""

import platform
import sqlite3
from datetime import datetime
from typing import List
from core.logger import get_logger

logger = get_logger("pi_writer")

IS_WINDOWS = platform.system() == "Windows"

# Try load AF SDK (Windows only)
AF_SDK_AVAILABLE = False
if IS_WINDOWS:
    try:
        import sys
        import clr
        sys.path.append(r"C:\Program Files (x86)\PIPC\AF\PublicAssemblies\4.0")
        clr.AddReference("OSIsoft.AFSDK")
        from OSIsoft.AF.PI import PIServers, PIPoint
        from OSIsoft.AF.Asset import AFValue
        from OSIsoft.AF.Data import AFUpdateOption
        from OSIsoft.AF.Time import AFTime
        AF_SDK_AVAILABLE = True
        logger.info("[PI Writer] AF SDK loaded OK")
    except Exception as e:
        logger.warning(f"[PI Writer] AF SDK not available: {e}")


class PIWriter:
    """
    Write values ke PI Data Archive.
    Windows + AF SDK: write native via AFSDK.
    Linux / Android / No SDK: write ke SQLite mock archive.
    """

    def __init__(self, server_name: str = "localhost"):
        self.server_name = server_name
        self.mode = "afsdk" if AF_SDK_AVAILABLE else "mock"
        self._pi_server = None
        self._point_cache = {}
        self._mock_db: sqlite3.Connection = None

        if self.mode == "afsdk":
            self._init_afsdk()
        else:
            self._init_mock()

    def _init_afsdk(self):
        try:
            servers = PIServers()
            self._pi_server = servers[self.server_name] if self.server_name != "localhost" \
                              else servers.DefaultPIServer
            self._pi_server.Connect()
            logger.info(f"[PI Writer] Connected (AFSDK): {self._pi_server.Name}")
        except Exception as e:
            logger.error(f"[PI Writer] AFSDK connect failed: {e}. Falling back to mock.")
            self.mode = "mock"
            self._init_mock()

    def _init_mock(self):
        """SQLite sebagai mock PI Archive — untuk testing di Linux/Android."""
        self._mock_db = sqlite3.connect("pi_mock_archive.db", check_same_thread=False)
        self._mock_db.execute("""
            CREATE TABLE IF NOT EXISTS archive (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                pi_tag    TEXT NOT NULL,
                value     REAL,
                quality   TEXT DEFAULT 'good',
                timestamp TEXT NOT NULL
            )
        """)
        self._mock_db.execute("""
            CREATE TABLE IF NOT EXISTS snapshot (
                pi_tag    TEXT PRIMARY KEY,
                value     REAL,
                quality   TEXT DEFAULT 'good',
                timestamp TEXT NOT NULL
            )
        """)
        self._mock_db.commit()
        logger.info("[PI Writer] Mock archive (SQLite) initialized — pi_mock_archive.db")

    def write(self, pi_tag: str, value: float, timestamp: str = None, quality: str = "good"):
        """Write single value."""
        ts = timestamp or datetime.utcnow().isoformat()

        if self.mode == "afsdk":
            self._write_afsdk(pi_tag, value, ts)
        else:
            self._write_mock(pi_tag, value, ts, quality)

    def _write_afsdk(self, pi_tag: str, value: float, ts: str):
        try:
            if pi_tag not in self._point_cache:
                self._point_cache[pi_tag] = PIPoint.FindPIPoint(self._pi_server, pi_tag)
            pt = self._point_cache[pi_tag]
            af_val = AFValue(value, AFTime(ts))
            pt.UpdateValue(af_val, AFUpdateOption.Replace)
        except Exception as e:
            logger.error(f"[PI Writer] AFSDK write error {pi_tag}: {e}")

    def _write_mock(self, pi_tag: str, value: float, ts: str, quality: str):
        try:
            # Insert ke archive (history)
            self._mock_db.execute(
                "INSERT INTO archive (pi_tag, value, quality, timestamp) VALUES (?,?,?,?)",
                (pi_tag, value, quality, ts)
            )
            # Upsert ke snapshot (nilai terbaru)
            self._mock_db.execute(
                """INSERT INTO snapshot (pi_tag, value, quality, timestamp) VALUES (?,?,?,?)
                   ON CONFLICT(pi_tag) DO UPDATE SET value=excluded.value,
                   quality=excluded.quality, timestamp=excluded.timestamp""",
                (pi_tag, value, quality, ts)
            )
            self._mock_db.commit()
        except Exception as e:
            logger.error(f"[PI Writer] Mock write error {pi_tag}: {e}")

    def write_batch(self, items: list):
        """Batch write — lebih efisien untuk banyak tag sekaligus."""
        for item in items:
            self.write(
                item["pi_tag"],
                item["value"],
                item.get("timestamp"),
                item.get("quality", "good")
            )

    def get_snapshot(self, pi_tag: str) -> dict:
        """Baca nilai terbaru dari mock archive."""
        if self.mode == "mock":
            cur = self._mock_db.execute(
                "SELECT value, quality, timestamp FROM snapshot WHERE pi_tag=?",
                (pi_tag,)
            )
            row = cur.fetchone()
            if row:
                return {"value": row[0], "quality": row[1], "timestamp": row[2]}
        return {}

    def get_history(self, pi_tag: str, limit: int = 100) -> list:
        """Baca history dari mock archive."""
        if self.mode == "mock":
            cur = self._mock_db.execute(
                "SELECT value, quality, timestamp FROM archive "
                "WHERE pi_tag=? ORDER BY timestamp DESC LIMIT ?",
                (pi_tag, limit)
            )
            return [{"value": r[0], "quality": r[1], "timestamp": r[2]}
                    for r in cur.fetchall()]
        return []

    @property
    def is_mock(self) -> bool:
        return self.mode == "mock"
