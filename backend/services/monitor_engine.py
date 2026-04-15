from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.config import Settings
from backend.services.alert_engine import AlertEngine
from backend.services.db_monitor import DatabaseMonitor
from backend.services.logger import JsonFileStore
from backend.services.metrics_collector import MetricsCollector
from backend.services.reporter import Reporter
from backend.services.service_monitor import ServiceMonitor


class MonitorEngine:
    def __init__(
        self,
        settings: Settings,
        logs_store: JsonFileStore,
        alerts_store: JsonFileStore,
        config_store: JsonFileStore,
    ):
        self.settings = settings
        self.logs_store = logs_store
        self.alert_engine = AlertEngine(alerts_store)
        self.config_store = config_store
        self.metrics_collector = MetricsCollector()
        self.database_monitor = DatabaseMonitor()
        self.service_monitor = ServiceMonitor()
        self.reporter = Reporter()
        self.runtime_secrets: Dict[str, str] = {
            "firebase_api_key": settings.firebase_api_key,
            "firebase_api_keys": settings.firebase_api_keys,
        }

        self._task: Optional[asyncio.Task[Any]] = None
        self._stop_event = asyncio.Event()

        self.latest_metrics: Dict[str, Any] = {
            "cpu_percent": None,
            "memory_percent": None,
            "disk_percent": None,
            "uptime_seconds": None,
            "host_reachable": None,
            "status": "info",
            "last_checked": None,
        }
        self.latest_db_status: Dict[str, Any] = {
            "db_type": "",
            "connected": False,
            "response_time_ms": None,
            "status": "info",
            "message": "Database monitoring not configured",
            "last_checked": None,
        }
        self.latest_service_status: Dict[str, Any] = {
            "url": "",
            "reachable": False,
            "status_code": None,
            "response_time_ms": None,
            "status": "info",
            "message": "API health monitoring not configured",
            "last_checked": None,
        }
        self.latest_status: Dict[str, Any] = {
            "overall_status": "info",
            "last_checked": None,
            "active_alert_count": 0,
            "warning_count": 0,
            "critical_count": 0,
            "components": {"system": "info", "database": "info", "service": "info"},
        }

    def _db_config(self) -> Dict[str, Any]:
        persisted = self.config_store.read()
        if not isinstance(persisted, dict):
            persisted = {}
        legacy_url = persisted.get("firebase_database_url", self.settings.firebase_database_url)
        primary_url = persisted.get(
            "firebase_database_url_primary",
            legacy_url or self.settings.firebase_database_url_primary,
        )
        secondary_url = persisted.get("firebase_database_url_secondary")
        if not secondary_url and primary_url and str(primary_url).endswith(".firebaseio.com"):
            secondary_url = str(primary_url).replace(
                ".firebaseio.com", ".firebasedatabase.app"
            )
        if not secondary_url:
            secondary_url = self.settings.firebase_database_url_secondary

        return {
            "db_type": persisted.get("db_type", self.settings.db_type),
            "host": persisted.get("host", self.settings.db_host),
            "port": persisted.get("port", self.settings.db_port),
            "database_name": persisted.get("database_name", self.settings.db_name),
            "username": persisted.get("username", self.settings.db_user),
            "password": persisted.get("password", self.settings.db_password),
            "query_timeout": persisted.get("query_timeout", self.settings.db_query_timeout),
            "test_query": persisted.get("test_query", self.settings.db_test_query),
            "firebase_project_id": persisted.get("firebase_project_id", self.settings.firebase_project_id),
            "firebase_api_key": self.runtime_secrets.get("firebase_api_key", ""),
            "firebase_api_keys": self.runtime_secrets.get("firebase_api_keys", ""),
            "firebase_database_url": legacy_url,
            "firebase_database_url_primary": primary_url,
            "firebase_database_url_secondary": secondary_url,
            "firebase_mode": persisted.get("firebase_mode", self.settings.firebase_mode),
            "firebase_test_path": persisted.get("firebase_test_path", self.settings.firebase_test_path),
        }

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_loop())

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            await self._task

    async def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            await self.run_cycle()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=max(1, self.settings.monitor_interval_seconds)
                )
            except asyncio.TimeoutError:
                continue

    async def run_cycle(self) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        db_config = self._db_config()

        metrics = self.latest_metrics
        if self.settings.enable_system_metrics:
            metrics = self.metrics_collector.collect(self.settings.host_reachability_target)

        database = self.latest_db_status
        if self.settings.enable_db_monitoring:
            database = self.database_monitor.check(db_config, self.settings.db_slow_threshold_ms)

        service = self.latest_service_status
        if self.settings.enable_api_monitoring:
            service = await self.service_monitor.check(
                self.settings.api_health_target,
                self.settings.api_health_timeout_seconds,
                self.settings.api_slow_threshold_ms,
            )

        snapshot = {
            "timestamp": now,
            "metrics": metrics,
            "database": database,
            "service": service,
        }

        thresholds = {
            "cpu_warning": self.settings.cpu_warning_threshold,
            "cpu_critical": self.settings.cpu_critical_threshold,
            "memory_warning": self.settings.memory_warning_threshold,
            "memory_critical": self.settings.memory_critical_threshold,
            "disk_warning": self.settings.disk_warning_threshold,
            "disk_critical": self.settings.disk_critical_threshold,
        }

        active_alerts = self.alert_engine.evaluate(snapshot, thresholds)
        status = self.reporter.summarize(metrics, database, service, active_alerts)

        self.latest_metrics = metrics
        self.latest_db_status = database
        self.latest_service_status = service
        self.latest_status = status

        self.logs_store.append(
            {
                "timestamp": now,
                "target": "monitor_cycle",
                "status": status["overall_status"],
                "details": {
                    "metrics": metrics,
                    "database": database,
                    "service": service,
                },
                "error": None,
                "alert_created": len(active_alerts) > 0,
            }
        )

        return {
            "timestamp": now,
            "overall_status": status["overall_status"],
            "metrics": metrics,
            "database": database,
            "service": service,
            "active_alerts": active_alerts,
        }

    def get_active_alerts(self):
        alerts = self.alert_engine.alerts_store.read()
        if not isinstance(alerts, list):
            return []
        return [a for a in alerts if a.get("is_active")]

    def get_logs(self):
        logs = self.logs_store.read()
        if not isinstance(logs, list):
            return []
        return logs[-200:]

    @staticmethod
    def _mask_secret(value: str) -> str:
        if not value:
            return ""
        if len(value) <= 8:
            return "*" * len(value)
        return f"{value[:4]}...{value[-4:]}"

    def get_config(self):
        config = self._db_config()
        config["firebase_api_key"] = self._mask_secret(config.get("firebase_api_key", ""))
        config["firebase_api_keys"] = ", ".join(
            self._mask_secret(v.strip())
            for v in str(self.runtime_secrets.get("firebase_api_keys", "")).split(",")
            if v.strip()
        )
        return config

    def update_db_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        current = self.config_store.read()
        if not isinstance(current, dict):
            current = {}

        raw_key = str(payload.get("firebase_api_key") or "").strip()
        raw_keys = str(payload.get("firebase_api_keys") or "").strip()
        if raw_key:
            self.runtime_secrets["firebase_api_key"] = raw_key
        if raw_keys:
            self.runtime_secrets["firebase_api_keys"] = raw_keys

        updated = {
            "db_type": (payload.get("db_type") or "").strip().lower(),
            "host": payload.get("host") or "",
            "port": payload.get("port") or 0,
            "database_name": payload.get("database_name") or "",
            "username": payload.get("username") or "",
            "password": payload.get("password") or "",
            "query_timeout": payload.get("query_timeout") or 3.0,
            "test_query": payload.get("test_query") or "SELECT 1;",
            "firebase_project_id": payload.get("firebase_project_id") or "",
            "firebase_database_url_primary": payload.get("firebase_database_url_primary") or "",
            "firebase_database_url_secondary": payload.get("firebase_database_url_secondary") or "",
            "firebase_mode": payload.get("firebase_mode") or "realtime",
            "firebase_test_path": payload.get("firebase_test_path") or "/",
        }
        updated["firebase_database_url"] = (
            payload.get("firebase_database_url")
            or updated["firebase_database_url_primary"]
            or ""
        )
        current.update(updated)
        self.config_store.write(current)
        return self.get_config()
