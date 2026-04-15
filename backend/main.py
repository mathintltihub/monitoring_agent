from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import Settings, ensure_data_files
from backend.schemas import DatabaseConfigIn
from backend.services.logger import JsonFileStore
from backend.services.monitor_engine import MonitorEngine


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings.from_env()
    ensure_data_files(app_settings)

    logs_store = JsonFileStore(app_settings.logs_file, [])
    alerts_store = JsonFileStore(app_settings.alerts_file, [])
    config_store = JsonFileStore(app_settings.config_file, {})
    engine = MonitorEngine(app_settings, logs_store, alerts_store, config_store)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if app_settings.auto_start_monitor:
            await engine.start()
        yield
        await engine.stop()

    app = FastAPI(title=app_settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.monitor_engine = engine
    app.state.settings = app_settings

    frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
    app.mount("/frontend", StaticFiles(directory=str(frontend_dir)), name="frontend")

    @app.get("/")
    async def dashboard() -> FileResponse:
        return FileResponse(frontend_dir / "index.html")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "monitoring-agent-backend"}

    @app.get("/system-status")
    async def system_status() -> dict[str, Any]:
        return engine.latest_status

    @app.get("/metrics")
    async def metrics() -> dict[str, Any]:
        return engine.latest_metrics

    @app.get("/database-status")
    async def database_status() -> dict[str, Any]:
        return engine.latest_db_status

    @app.get("/service-status")
    async def service_status() -> dict[str, Any]:
        return engine.latest_service_status

    @app.get("/alerts")
    async def alerts() -> list[dict[str, Any]]:
        return engine.get_active_alerts()

    @app.get("/alerts/history")
    async def alerts_history() -> list[dict[str, Any]]:
        raw = engine.alert_engine.alerts_store.read()
        return raw if isinstance(raw, list) else []

    @app.get("/logs")
    async def logs() -> list[dict[str, Any]]:
        return engine.get_logs()

    @app.post("/monitor/run-once")
    async def run_once() -> dict[str, Any]:
        return await engine.run_cycle()

    @app.get("/config")
    async def get_config() -> dict[str, Any]:
        return {
            "monitor_interval_seconds": app_settings.monitor_interval_seconds,
            "enable_system_metrics": app_settings.enable_system_metrics,
            "enable_db_monitoring": app_settings.enable_db_monitoring,
            "enable_api_monitoring": app_settings.enable_api_monitoring,
            "api_health_target": app_settings.api_health_target,
            "database": engine.get_config(),
            "thresholds": {
                "cpu_warning": app_settings.cpu_warning_threshold,
                "cpu_critical": app_settings.cpu_critical_threshold,
                "memory_warning": app_settings.memory_warning_threshold,
                "memory_critical": app_settings.memory_critical_threshold,
                "disk_warning": app_settings.disk_warning_threshold,
                "disk_critical": app_settings.disk_critical_threshold,
                "db_slow_ms": app_settings.db_slow_threshold_ms,
                "api_slow_ms": app_settings.api_slow_threshold_ms,
            },
        }

    @app.post("/config/database")
    async def update_database_config(payload: DatabaseConfigIn) -> dict[str, Any]:
        db_type = payload.db_type.strip().lower()
        valid_types = {"", "postgres", "postgresql", "mysql", "sqlite", "firebase"}
        if db_type not in valid_types:
            raise HTTPException(
                status_code=400,
                detail="Invalid db_type. Use postgres, mysql, sqlite, firebase.",
            )

        if db_type == "firebase":
            mode = (payload.firebase_mode or "realtime").strip().lower()
            if mode not in {"realtime", "firestore", "auto"}:
                raise HTTPException(
                    status_code=400,
                    detail="firebase_mode must be realtime, firestore, or auto.",
                )
            if mode == "realtime":
                if not payload.firebase_database_url_primary or not payload.firebase_database_url_secondary:
                    raise HTTPException(
                        status_code=400,
                        detail="firebase_database_url_primary and firebase_database_url_secondary are required for firebase realtime mode.",
                    )
            if mode == "firestore" and not payload.firebase_project_id:
                raise HTTPException(
                    status_code=400,
                    detail="firebase_project_id is required for firebase firestore mode.",
                )

        return engine.update_db_config(payload.model_dump())

    return app


app = create_app()
