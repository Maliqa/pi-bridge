"""
core/audit.py
Audit trail untuk semua aksi konfigurasi & write manual.
Requirement ISA-99 / IEC 62443.
"""

import sqlite3
import threading
from datetime import datetime
from core.logger import get_logger

logger = get_logger("audit")


class AuditTrail:
    def __init__(self, db_path: str = "logs/audit.db"):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                ts        TEXT NOT NULL,
                user      TEXT NOT NULL,
                action    TEXT NOT NULL,
                target    TEXT,
                old_value TEXT,
                new_value TEXT,
                ip        TEXT,
                detail    TEXT
            )
        """)
        conn.commit()

    def log(self, user: str, action: str, target: str = None,
            old_value=None, new_value=None, ip: str = None, detail: str = None):
        ts = datetime.utcnow().isoformat()
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.execute(
                "INSERT INTO audit (ts,user,action,target,old_value,new_value,ip,detail) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (ts, user, action, target,
                 str(old_value) if old_value is not None else None,
                 str(new_value) if new_value is not None else None,
                 ip, detail)
            )
            conn.commit()
        logger.info(f"[Audit] {user} | {action} | {target} | {new_value}")

    def get_recent(self, limit: int = 100) -> list:
        conn = sqlite3.connect(self.db_path)
        cur = conn.execute(
            "SELECT ts,user,action,target,old_value,new_value,ip,detail "
            "FROM audit ORDER BY id DESC LIMIT ?", (limit,)
        )
        cols = ["ts", "user", "action", "target", "old_value", "new_value", "ip", "detail"]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
