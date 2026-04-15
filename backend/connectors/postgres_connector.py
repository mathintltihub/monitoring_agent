from __future__ import annotations

import time
from typing import Any, Dict


def check_postgres_connection(config: Dict[str, Any]) -> Dict[str, Any]:
    start = time.perf_counter()
    try:
        import psycopg
    except ImportError:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": "psycopg is not installed. Install dependencies for PostgreSQL support.",
            "error_code": "driver_missing",
        }

    try:
        conn = psycopg.connect(
            host=config.get("host"),
            port=config.get("port") or 5432,
            dbname=config.get("database_name"),
            user=config.get("username"),
            password=config.get("password"),
            connect_timeout=int(float(config.get("query_timeout", 3))),
        )
        query = config.get("test_query") or "SELECT 1;"
        with conn.cursor() as cur:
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
    except Exception as exc:  # pragma: no cover - depends on system setup
        return {
            "connected": False,
            "response_time_ms": None,
            "message": str(exc),
            "error_code": "connection_failed",
        }
