from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app


def build_client(tmp_path: Path, **overrides):
    settings = Settings(
        auto_start_monitor=False,
        monitor_interval_seconds=2,
        data_dir=tmp_path,
        logs_file=tmp_path / "logs.json",
        alerts_file=tmp_path / "alerts.json",
        config_file=tmp_path / "monitor_config.json",
        **overrides,
    )
    app = create_app(settings)
    return TestClient(app)


def test_health_endpoint(tmp_path: Path):
    client = build_client(tmp_path)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_metrics_endpoint_after_run_cycle(tmp_path: Path):
    client = build_client(tmp_path)
    run = client.post("/monitor/run-once")
    assert run.status_code == 200

    response = client.get("/metrics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["cpu_percent"] is not None
    assert payload["memory_percent"] is not None


def test_database_status_missing_config_handling(tmp_path: Path):
    client = build_client(tmp_path, enable_db_monitoring=True)
    client.post("/monitor/run-once")
    response = client.get("/database-status")
    payload = response.json()

    assert response.status_code == 200
    assert payload["status"] == "info"
    assert payload["message"].lower().startswith("database monitoring not configured")


def test_alert_generation_on_database_failure(tmp_path: Path):
    client = build_client(tmp_path)
    config_response = client.post(
        "/config/database",
        json={
            "db_type": "sqlite",
            "database_name": ":memory:",
            "test_query": "SELECT * FROM missing_table;",
            "query_timeout": 1,
        },
    )
    assert config_response.status_code == 200

    cycle_response = client.post("/monitor/run-once")
    assert cycle_response.status_code == 200

    alerts_response = client.get("/alerts")
    alerts = alerts_response.json()
    assert alerts_response.status_code == 200
    assert any(a["alert_type"] == "database_down" for a in alerts)


def test_alert_recovery_behavior(tmp_path: Path):
    client = build_client(tmp_path)

    client.post(
        "/config/database",
        json={
            "db_type": "sqlite",
            "database_name": ":memory:",
            "test_query": "SELECT * FROM missing_table;",
            "query_timeout": 1,
        },
    )
    client.post("/monitor/run-once")
    assert any(a["alert_type"] == "database_down" for a in client.get("/alerts").json())

    client.post(
        "/config/database",
        json={
            "db_type": "sqlite",
            "database_name": ":memory:",
            "test_query": "SELECT 1;",
            "query_timeout": 1,
        },
    )
    client.post("/monitor/run-once")

    active = client.get("/alerts").json()
    history = client.get("/alerts/history").json()

    assert not any(a["alert_type"] == "database_down" and a["is_active"] for a in active)
    assert any(a["alert_type"] == "database_down" and a["resolved_at"] is not None for a in history)


def test_run_once_updates_logs(tmp_path: Path):
    client = build_client(tmp_path)
    response = client.post("/monitor/run-once")
    assert response.status_code == 200

    logs = client.get("/logs").json()
    assert len(logs) >= 1
    assert logs[-1]["target"] == "monitor_cycle"


def test_firebase_config_validation_generates_alert(tmp_path: Path):
    client = build_client(tmp_path)
    save_response = client.post(
        "/config/database",
        json={
            "db_type": "firebase",
            "firebase_mode": "firestore",
            "firebase_project_id": "demo-project",
            "firebase_api_key": "",
            "query_timeout": 1,
        },
    )
    assert save_response.status_code == 200

    client.post("/monitor/run-once")
    db_status = client.get("/database-status").json()
    alerts = client.get("/alerts").json()

    assert db_status["status"] == "critical"
    assert "api key" in db_status["message"].lower()
    assert any(a["alert_type"] == "database_down" for a in alerts)


def test_firebase_realtime_requires_both_urls(tmp_path: Path):
    client = build_client(tmp_path)
    response = client.post(
        "/config/database",
        json={
            "db_type": "firebase",
            "firebase_mode": "realtime",
            "firebase_database_url_primary": "https://one.example.com",
            "firebase_database_url_secondary": "",
        },
    )
    assert response.status_code == 400


def test_firebase_secrets_are_redacted_and_not_persisted(tmp_path: Path):
    client = build_client(tmp_path)
    payload = {
        "db_type": "firebase",
        "firebase_mode": "realtime",
        "firebase_project_id": "birdntl-11a77",
        "firebase_database_url_primary": "https://birdntl-11a77-default-rtdb.firebaseio.com",
        "firebase_database_url_secondary": "https://birdntl-11a77-default-rtdb.firebasedatabase.app",
        "firebase_api_key": "AIzaVerySecretKey123456",
    }
    response = client.post("/config/database", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["firebase_api_key"].startswith("AIza")
    assert "Secret" not in body["firebase_api_key"]

    raw = json.loads((tmp_path / "monitor_config.json").read_text(encoding="utf-8"))
    assert "firebase_api_key" not in raw


def test_firebase_dual_endpoint_partial_failure_generates_warning_alert(tmp_path: Path, monkeypatch):
    import backend.connectors.firebase_connector as connector

    class FakeResponse:
        def __init__(self, status_code: int):
            self.status_code = status_code

        def json(self):
            return {}

    def fake_get(url, params=None, timeout=None):
        if "firebaseio.com" in url:
            return FakeResponse(200)
        return FakeResponse(403)

    monkeypatch.setattr(connector.httpx, "get", fake_get)

    client = build_client(tmp_path)
    save = client.post(
        "/config/database",
        json={
            "db_type": "firebase",
            "firebase_mode": "realtime",
            "firebase_project_id": "birdntl-11a77",
            "firebase_database_url_primary": "https://birdntl-11a77-default-rtdb.firebaseio.com",
            "firebase_database_url_secondary": "https://birdntl-11a77-default-rtdb.firebasedatabase.app",
            "firebase_api_key": "AIzaDemoKey",
            "firebase_test_path": "/",
        },
    )
    assert save.status_code == 200

    cycle = client.post("/monitor/run-once")
    assert cycle.status_code == 200
    db_status = client.get("/database-status").json()
    alerts = client.get("/alerts").json()

    assert db_status["status"] == "warning"
    assert db_status["error_code"] == "partial_failure"
    assert len(db_status["endpoint_results"]) == 2
    assert any(a["alert_type"] == "database_partial_failure" for a in alerts)
