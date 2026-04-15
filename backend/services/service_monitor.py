from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict

import httpx


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ServiceMonitor:
    async def check(self, url: str, timeout_seconds: float, slow_threshold_ms: float) -> Dict[str, Any]:
        if not url:
            return {
                "url": "",
                "reachable": False,
                "status_code": None,
                "response_time_ms": None,
                "status": "info",
                "message": "API health monitoring not configured",
                "last_checked": _utc_now_iso(),
            }

        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.get(url)

            response_ms = round((time.perf_counter() - start) * 1000, 2)
            if response.status_code != 200:
                status = "critical"
                message = f"Non-200 status code received: {response.status_code}"
            elif response_ms > slow_threshold_ms:
                status = "warning"
                message = "Service responded slowly"
            else:
                status = "healthy"
                message = "Service health check succeeded"

            return {
                "url": url,
                "reachable": True,
                "status_code": response.status_code,
                "response_time_ms": response_ms,
                "status": status,
                "message": message,
                "last_checked": _utc_now_iso(),
            }
        except Exception as exc:
            return {
                "url": url,
                "reachable": False,
                "status_code": None,
                "response_time_ms": None,
                "status": "critical",
                "message": f"Service health check failed: {exc}",
                "last_checked": _utc_now_iso(),
            }
