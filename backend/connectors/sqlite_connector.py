from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any, Dict


def check_sqlite_connection(config: Dict[str, Any]) -> Dict[str, Any]:
    start = time.perf_counter()
    db_path = config.get("database_name") or ":memory:"
    try:
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(db_path, timeout=float(config.get("query_timeout", 3)))
        query = config.get("test_query") or "SELECT 1;"
        cur = conn.cursor()
        cur.execute(query)
        cur.fetchone()
        conn.close()
        response_time_ms = round((time.perf_counter() - start) * 1000, 2)
        return {
            "connected": True,
            "response_time_ms": response_time_ms,
            "message": "Connection successful and test query passed",
            "error_code": None,
        }
    except Exception as exc:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": str(exc),
            "error_code": "connection_failed",
        }
