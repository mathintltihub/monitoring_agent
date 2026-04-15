from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DatabaseConfigIn(BaseModel):
    db_type: str = Field(default="", description="postgres | mysql | sqlite | firebase")
    host: str = ""
    port: Optional[int] = None
    database_name: str = ""
    username: str = ""
    password: str = ""
    query_timeout: float = 3.0
    test_query: str = "SELECT 1;"
    firebase_project_id: str = ""
    firebase_api_key: str = ""
    firebase_api_keys: str = ""
    firebase_database_url: str = ""
    firebase_database_url_primary: str = ""
    firebase_database_url_secondary: str = ""
    firebase_mode: str = "realtime"
    firebase_test_path: str = "/"


class Alert(BaseModel):
    alert_id: str
    alert_type: str
    severity: str
    source: str
    message: str
    detected_at: datetime
    is_active: bool
    resolved_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DatabaseStatus(BaseModel):
    db_type: str = ""
    connected: bool = False
    response_time_ms: Optional[float] = None
    status: str = "info"
    error_code: Optional[str] = None
    endpoint_results: List[Dict[str, Any]] = Field(default_factory=list)
    message: str = "Database monitoring not configured"
    last_checked: Optional[datetime] = None


class MetricsSnapshot(BaseModel):
    cpu_percent: Optional[float] = None
    memory_percent: Optional[float] = None
    disk_percent: Optional[float] = None
    uptime_seconds: Optional[float] = None
    host_reachable: Optional[bool] = None
    status: str = "info"
    last_checked: Optional[datetime] = None


class ServiceStatus(BaseModel):
    url: str = ""
    reachable: bool = False
    status_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    status: str = "info"
    message: str = "API health monitoring not configured"
    last_checked: Optional[datetime] = None


class MonitoringCycleResult(BaseModel):
    timestamp: datetime
    overall_status: str
    metrics: MetricsSnapshot
    database: DatabaseStatus
    service: ServiceStatus
    active_alerts: List[Alert]


class SystemStatus(BaseModel):
    overall_status: str
    last_checked: Optional[datetime]
    active_alert_count: int
    warning_count: int
    critical_count: int
    components: Dict[str, str]


class LogRecord(BaseModel):
    timestamp: datetime
    target: str
    status: str
    details: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    alert_created: bool = False
