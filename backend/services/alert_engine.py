from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List
from uuid import uuid4

from backend.services.logger import JsonFileStore


class AlertEngine:
    def __init__(self, alerts_store: JsonFileStore):
        self.alerts_store = alerts_store

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _key(alert_type: str, source: str) -> str:
        return f"{alert_type}:{source}"

    def _active_map(self, alerts: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        return {
            self._key(a["alert_type"], a["source"]): a
            for a in alerts
            if a.get("is_active")
        }

    def evaluate(self, snapshot: Dict[str, Any], thresholds: Dict[str, float]) -> List[Dict[str, Any]]:
        alerts = self.alerts_store.read()
        if not isinstance(alerts, list):
            alerts = []

        active_map = self._active_map(alerts)
        current_findings = self._derive_findings(snapshot, thresholds)
        current_keys = {self._key(f["alert_type"], f["source"]) for f in current_findings}

        for finding in current_findings:
            key = self._key(finding["alert_type"], finding["source"])
            if key in active_map:
                # Keep a single active alert per type/source but refresh its content.
                active_map[key]["severity"] = finding["severity"]
                active_map[key]["message"] = finding["message"]
                active_map[key]["metadata"] = finding.get("metadata", {})
                continue
            alerts.append(
                {
                    "alert_id": str(uuid4()),
                    "alert_type": finding["alert_type"],
                    "severity": finding["severity"],
                    "source": finding["source"],
                    "message": finding["message"],
                    "detected_at": self._now_iso(),
                    "is_active": True,
                    "resolved_at": None,
                    "metadata": finding.get("metadata", {}),
                }
            )

        for alert in alerts:
            if not alert.get("is_active"):
                continue
            key = self._key(alert["alert_type"], alert["source"])
            if key not in current_keys:
                alert["is_active"] = False
                alert["resolved_at"] = self._now_iso()

        self.alerts_store.write(alerts)
        return [a for a in alerts if a.get("is_active")]

    def _derive_findings(self, snapshot: Dict[str, Any], thresholds: Dict[str, float]) -> List[Dict[str, Any]]:
        findings: List[Dict[str, Any]] = []
        metrics = snapshot.get("metrics", {})
        db = snapshot.get("database", {})
        service = snapshot.get("service", {})

        cpu = metrics.get("cpu_percent")
        if cpu is not None:
            if cpu >= thresholds["cpu_critical"]:
                findings.append(self._make("cpu_high", "critical", "system.cpu", f"CPU usage critical at {cpu}%"))
            elif cpu >= thresholds["cpu_warning"]:
                findings.append(self._make("cpu_high", "warning", "system.cpu", f"CPU usage high at {cpu}%"))

        memory = metrics.get("memory_percent")
        if memory is not None:
            if memory >= thresholds["memory_critical"]:
                findings.append(self._make("memory_high", "critical", "system.memory", f"Memory usage critical at {memory}%"))
            elif memory >= thresholds["memory_warning"]:
                findings.append(self._make("memory_high", "warning", "system.memory", f"Memory usage high at {memory}%"))

        disk = metrics.get("disk_percent")
        if disk is not None:
            if disk >= thresholds["disk_critical"]:
                findings.append(self._make("disk_critical", "critical", "system.disk", f"Disk usage critical at {disk}%"))
            elif disk >= thresholds["disk_warning"]:
                findings.append(self._make("disk_high", "warning", "system.disk", f"Disk usage high at {disk}%"))

        if db.get("db_type"):
            if not db.get("connected", False):
                findings.append(self._make("database_down", "critical", "database", db.get("message", "Database unreachable")))
            elif db.get("error_code") == "partial_failure":
                findings.append(
                    self._make(
                        "database_partial_failure",
                        "warning",
                        "database",
                        db.get("message", "Database endpoint partially failing"),
                    )
                )
            elif db.get("status") == "warning":
                rt = db.get("response_time_ms")
                findings.append(
                    self._make(
                        "database_slow",
                        "warning",
                        "database",
                        f"Database response is slow ({rt} ms)",
                    )
                )

        if service.get("url"):
            if not service.get("reachable", False):
                findings.append(self._make("api_unreachable", "critical", "service.api", service.get("message", "API unreachable")))
            elif service.get("status") == "critical":
                findings.append(self._make("api_unhealthy", "critical", "service.api", service.get("message", "API returned error")))
            elif service.get("status") == "warning":
                findings.append(self._make("api_slow", "warning", "service.api", service.get("message", "API response slow")))

        return findings

    @staticmethod
    def _make(alert_type: str, severity: str, source: str, message: str) -> Dict[str, Any]:
        return {
            "alert_type": alert_type,
            "severity": severity,
            "source": source,
            "message": message,
            "metadata": {},
        }
