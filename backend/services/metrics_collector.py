from __future__ import annotations

import socket
from datetime import datetime, timezone
from typing import Any, Dict

import psutil


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MetricsCollector:
    def collect(self, host_target: str) -> Dict[str, Any]:
        cpu_percent = round(psutil.cpu_percent(interval=0.1), 2)
        memory_percent = round(psutil.virtual_memory().percent, 2)
        disk_percent = round(psutil.disk_usage("/").percent, 2)
        uptime_seconds = round((datetime.now(timezone.utc).timestamp() - psutil.boot_time()), 2)
        host_reachable = self._host_reachable(host_target)

        status = "healthy"
        if not host_reachable:
            status = "critical"

        return {
            "cpu_percent": cpu_percent,
            "memory_percent": memory_percent,
            "disk_percent": disk_percent,
            "uptime_seconds": uptime_seconds,
            "host_reachable": host_reachable,
            "status": status,
            "last_checked": _utc_now_iso(),
        }

    @staticmethod
    def _host_reachable(host_target: str) -> bool:
        try:
            socket.gethostbyname(host_target)
            return True
        except socket.error:
            return False
