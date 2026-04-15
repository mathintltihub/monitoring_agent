from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


def _parse_ts(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class Reporter:
    @staticmethod
    def summarize(
        metrics: Dict[str, Any],
        database: Dict[str, Any],
        service: Dict[str, Any],
        active_alerts: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        statuses = [
            metrics.get("status", "info"),
            database.get("status", "info"),
            service.get("status", "info"),
        ]
        if any(a.get("severity") == "critical" for a in active_alerts) or "critical" in statuses:
            overall = "critical"
        elif any(a.get("severity") == "warning" for a in active_alerts) or "warning" in statuses:
            overall = "warning"
        elif "healthy" in statuses:
            overall = "healthy"
        else:
            overall = "info"

        candidates = [
            _parse_ts(metrics.get("last_checked")),
            _parse_ts(database.get("last_checked")),
            _parse_ts(service.get("last_checked")),
        ]
        candidates = [ts for ts in candidates if ts is not None]
        last_checked = max(candidates).isoformat() if candidates else datetime.now(timezone.utc).isoformat()

        warning_count = sum(1 for a in active_alerts if a.get("severity") == "warning")
        critical_count = sum(1 for a in active_alerts if a.get("severity") == "critical")

        return {
            "overall_status": overall,
            "last_checked": last_checked,
            "active_alert_count": len(active_alerts),
            "warning_count": warning_count,
            "critical_count": critical_count,
            "components": {
                "system": metrics.get("status", "info"),
                "database": database.get("status", "info"),
                "service": service.get("status", "info"),
            },
        }
