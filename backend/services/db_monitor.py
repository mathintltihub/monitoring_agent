from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from backend.connectors.firebase_connector import check_firebase_connection
from backend.connectors.mysql_connector import check_mysql_connection
from backend.connectors.postgres_connector import check_postgres_connection
from backend.connectors.sqlite_connector import check_sqlite_connection


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseMonitor:
    def check(self, config: Dict[str, Any], slow_threshold_ms: float) -> Dict[str, Any]:
        db_type = (config.get("db_type") or "").strip().lower()
        if not db_type:
            return {
                "db_type": "",
                "connected": False,
                "response_time_ms": None,
                "status": "info",
                "message": "Database monitoring not configured",
                "last_checked": _utc_now_iso(),
            }

        connector_map = {
            "postgres": check_postgres_connection,
            "postgresql": check_postgres_connection,
            "mysql": check_mysql_connection,
            "sqlite": check_sqlite_connection,
            "firebase": check_firebase_connection,
        }

        connector = connector_map.get(db_type)
        if connector is None:
            return {
                "db_type": db_type,
                "connected": False,
                "response_time_ms": None,
                "status": "critical",
                "message": f"Unsupported database type: {db_type}",
                "last_checked": _utc_now_iso(),
            }

        result = connector(config)
        connected = bool(result.get("connected"))
        response_time_ms = result.get("response_time_ms")
        error_code = result.get("error_code")

        if not connected:
            status = "critical"
        elif error_code in {"partial_failure", "insufficient_auth"}:
            status = "warning"
        elif response_time_ms is not None and response_time_ms > slow_threshold_ms:
            status = "warning"
        else:
            status = "healthy"

        return {
            "db_type": db_type,
            "connected": connected,
            "response_time_ms": response_time_ms,
            "status": status,
            "error_code": error_code,
            "endpoint_results": result.get("endpoint_results", []),
            "message": result.get("message", ""),
            "last_checked": _utc_now_iso(),
        }
