from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR_DEFAULT = ROOT_DIR / "backend" / "data"


def _to_bool(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _to_int(value: Optional[str], default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _to_float(value: Optional[str], default: float) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass
class Settings:
    app_name: str = "Monitoring Agent"
    monitor_interval_seconds: int = 10
    enable_system_metrics: bool = True
    enable_db_monitoring: bool = True
    enable_api_monitoring: bool = True
    auto_start_monitor: bool = True

    db_type: str = ""
    db_host: str = ""
    db_port: int = 0
    db_name: str = ""
    db_user: str = ""
    db_password: str = ""
    db_query_timeout: float = 3.0
    db_test_query: str = "SELECT 1;"
    firebase_project_id: str = "birdntl-11a77"
    firebase_api_key: str = ""
    firebase_api_keys: str = ""
    firebase_database_url: str = "https://birdntl-11a77-default-rtdb.firebaseio.com"
    firebase_database_url_primary: str = "https://birdntl-11a77-default-rtdb.firebaseio.com"
    firebase_database_url_secondary: str = "https://birdntl-11a77-default-rtdb.firebasedatabase.app"
    firebase_mode: str = "realtime"
    firebase_test_path: str = "/"

    api_health_target: str = ""
    api_health_timeout_seconds: float = 3.0

    host_reachability_target: str = "127.0.0.1"

    cpu_warning_threshold: float = 80.0
    cpu_critical_threshold: float = 90.0
    memory_warning_threshold: float = 85.0
    memory_critical_threshold: float = 95.0
    disk_warning_threshold: float = 85.0
    disk_critical_threshold: float = 90.0
    db_slow_threshold_ms: float = 200.0
    api_slow_threshold_ms: float = 400.0

    data_dir: Path = DATA_DIR_DEFAULT
    logs_file: Path = DATA_DIR_DEFAULT / "logs.json"
    alerts_file: Path = DATA_DIR_DEFAULT / "alerts.json"
    config_file: Path = DATA_DIR_DEFAULT / "monitor_config.json"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        data_dir = Path(os.getenv("DATA_DIR", str(DATA_DIR_DEFAULT)))
        settings = cls(
            monitor_interval_seconds=_to_int(os.getenv("MONITOR_INTERVAL_SECONDS"), 10),
            enable_system_metrics=_to_bool(os.getenv("ENABLE_SYSTEM_METRICS"), True),
            enable_db_monitoring=_to_bool(os.getenv("ENABLE_DB_MONITORING"), True),
            enable_api_monitoring=_to_bool(os.getenv("ENABLE_API_MONITORING"), True),
            auto_start_monitor=_to_bool(os.getenv("AUTO_START_MONITOR"), True),
            db_type=os.getenv("DB_TYPE", "").strip().lower(),
            db_host=os.getenv("DB_HOST", ""),
            db_port=_to_int(os.getenv("DB_PORT"), 0),
            db_name=os.getenv("DB_NAME", ""),
            db_user=os.getenv("DB_USER", ""),
            db_password=os.getenv("DB_PASSWORD", ""),
            db_query_timeout=_to_float(os.getenv("DB_QUERY_TIMEOUT"), 3.0),
            db_test_query=os.getenv("DB_TEST_QUERY", "SELECT 1;"),
            firebase_project_id=os.getenv("FIREBASE_PROJECT_ID", "birdntl-11a77"),
            firebase_api_key=os.getenv("FIREBASE_API_KEY", ""),
            firebase_api_keys=os.getenv("FIREBASE_API_KEYS", ""),
            firebase_database_url=os.getenv(
                "FIREBASE_DATABASE_URL",
                "https://birdntl-11a77-default-rtdb.firebaseio.com",
            ),
            firebase_database_url_primary=os.getenv(
                "FIREBASE_DATABASE_URL_PRIMARY",
                "https://birdntl-11a77-default-rtdb.firebaseio.com",
            ),
            firebase_database_url_secondary=os.getenv(
                "FIREBASE_DATABASE_URL_SECONDARY",
                "https://birdntl-11a77-default-rtdb.firebasedatabase.app",
            ),
            firebase_mode=os.getenv("FIREBASE_MODE", "realtime"),
            firebase_test_path=os.getenv("FIREBASE_TEST_PATH", "/"),
            api_health_target=os.getenv("API_HEALTH_TARGET", ""),
            api_health_timeout_seconds=_to_float(os.getenv("API_HEALTH_TIMEOUT_SECONDS"), 3.0),
            host_reachability_target=os.getenv("HOST_REACHABILITY_TARGET", "127.0.0.1"),
            cpu_warning_threshold=_to_float(os.getenv("CPU_WARNING_THRESHOLD"), 80.0),
            cpu_critical_threshold=_to_float(os.getenv("CPU_CRITICAL_THRESHOLD"), 90.0),
            memory_warning_threshold=_to_float(os.getenv("MEMORY_WARNING_THRESHOLD"), 85.0),
            memory_critical_threshold=_to_float(os.getenv("MEMORY_CRITICAL_THRESHOLD"), 95.0),
            disk_warning_threshold=_to_float(os.getenv("DISK_WARNING_THRESHOLD"), 85.0),
            disk_critical_threshold=_to_float(os.getenv("DISK_CRITICAL_THRESHOLD"), 90.0),
            db_slow_threshold_ms=_to_float(os.getenv("DB_SLOW_THRESHOLD_MS"), 200.0),
            api_slow_threshold_ms=_to_float(os.getenv("API_SLOW_THRESHOLD_MS"), 400.0),
            data_dir=data_dir,
            logs_file=Path(os.getenv("LOGS_FILE", str(data_dir / "logs.json"))),
            alerts_file=Path(os.getenv("ALERTS_FILE", str(data_dir / "alerts.json"))),
            config_file=Path(os.getenv("CONFIG_FILE", str(data_dir / "monitor_config.json"))),
        )
        return settings


def ensure_data_files(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    for file_path, default_payload in (
        (settings.logs_file, []),
        (settings.alerts_file, []),
        (settings.config_file, {}),
    ):
        if not file_path.exists():
            file_path.write_text(str(default_payload).replace("'", '"'), encoding="utf-8")
