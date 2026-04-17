"""
core/buffer.py
Store & Forward buffer — simpan data saat PI offline,
replay otomatis saat PI kembali online.
"""

import sqlite3
import threading
from datetime import datetime
from core.logger import get_logger

logger = get_logger("buffer")


class StoreForwardBuffer:
    def __init__(self, db_path: str = "pi_buffer.db", max_records: int = 50000):
        self.db_path = db_path
        self.max_records = max_records
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        conn = self._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS buffer (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                pi_tag    TEXT NOT NULL,
                value     REAL NOT NULL,
                quality   TEXT DEFAULT 'good',
                timestamp TEXT NOT NULL,
                sent      INTEGER DEFAULT 0,
                created   TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
        logger.info(f"[Buffer] Initialized: {self.db_path}")

    def _get_conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def store(self, pi_tag: str, value: float, timestamp: str = None, quality: str = "good"):
        ts = timestamp or datetime.utcnow().isoformat()
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                "INSERT INTO buffer (pi_tag, value, quality, timestamp) VALUES (?,?,?,?)",
                (pi_tag, value, quality, ts)
            )
            conn.commit()

    def store_batch(self, items: list):
        with self._lock:
            conn = self._get_conn()
            conn.executemany(
                "INSERT INTO buffer (pi_tag, value, quality, timestamp) VALUES (?,?,?,?)",
                [(i["pi_tag"], i["value"], i.get("quality","good"),
                  i.get("timestamp", datetime.utcnow().isoformat())) for i in items]
            )
            conn.commit()

    def get_unsent(self, limit: int = 500) -> list:
        with self._lock:
            conn = self._get_conn()
            cur = conn.execute(
                "SELECT id, pi_tag, value, quality, timestamp FROM buffer "
                "WHERE sent=0 ORDER BY id LIMIT ?", (limit,)
            )
            return cur.fetchall()

    def mark_sent(self, ids: list):
        if not ids:
            return
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                f"UPDATE buffer SET sent=1 WHERE id IN ({','.join('?'*len(ids))})",
                ids
            )
            conn.commit()

    def pending_count(self) -> int:
        conn = self._get_conn()
        cur = conn.execute("SELECT COUNT(*) FROM buffer WHERE sent=0")
        return cur.fetchone()[0]

    def purge_old(self, days: int = 7):
        with self._lock:
            conn = self._get_conn()
            conn.execute(
                "DELETE FROM buffer WHERE sent=1 AND created < datetime('now', ?)",
                (f"-{days} days",)
            )
            conn.commit()
        logger.info(f"[Buffer] Purged records older than {days} days")

    def trim_if_full(self):
        count = self.pending_count()
        if count > self.max_records:
            with self._lock:
                conn = self._get_conn()
                # Remove oldest unsent records
                conn.execute(
                    "DELETE FROM buffer WHERE id IN "
                    "(SELECT id FROM buffer WHERE sent=0 ORDER BY id LIMIT ?)",
                    (count - self.max_records,)
                )
                conn.commit()
            logger.warning(f"[Buffer] Trimmed to {self.max_records} records")
