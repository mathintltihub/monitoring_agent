# Monitoring Agent (Local-First MVP)

A deterministic, continuous Monitoring Agent built with FastAPI + HTML/CSS/JavaScript.

## 1) Architecture Summary

- `backend/main.py`: FastAPI app, lifecycle, and API endpoints.
- `backend/services/monitor_engine.py`: continuous monitoring loop and one-cycle orchestration.
- `backend/services/*`: metrics, database checks, service checks, alert lifecycle, reporting, and JSON persistence.
- `backend/connectors/*`: pluggable DB connectors (`postgres`, `mysql`, `sqlite`, `firebase`).
- `frontend/*`: monitoring dashboard with auto-refresh and manual run.
- `tests/test_api.py`: API and alert behavior tests.

This MVP is deterministic and does not require an LLM for core logic.

## 2) Folder Structure

```text
monitoring_agent/
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── backend/
│   ├── __init__.py
│   ├── main.py
│   ├── schemas.py
│   ├── config.py
│   ├── data/
│   │   ├── logs.json
│   │   ├── alerts.json
│   │   └── monitor_config.json
│   ├── services/
│   │   ├── __init__.py
│   │   ├── monitor_engine.py
│   │   ├── alert_engine.py
│   │   ├── metrics_collector.py
│   │   ├── db_monitor.py
│   │   ├── service_monitor.py
│   │   ├── reporter.py
│   │   └── logger.py
│   └── connectors/
│       ├── __init__.py
│       ├── firebase_connector.py
│       ├── postgres_connector.py
│       ├── mysql_connector.py
│       └── sqlite_connector.py
├── tests/
│   └── test_api.py
├── requirements.txt
├── package.json
├── .env.example
└── README.md
```

## 3) API Endpoints

- `GET /health`
- `GET /system-status`
- `GET /metrics`
- `GET /database-status`
- `GET /service-status`
- `GET /alerts`
- `GET /alerts/history`
- `GET /logs`
- `POST /monitor/run-once`
- `GET /config`
- `POST /config/database`

## 4) Setup Instructions

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`.

## 5) Sample Configuration

### SQLite demo config (works locally)

```json
{
  "db_type": "sqlite",
  "database_name": ":memory:",
  "query_timeout": 2,
  "test_query": "SELECT 1;"
}
```

### Firebase demo config (Firestore)

```json
{
  "db_type": "firebase",
  "firebase_mode": "firestore",
  "firebase_project_id": "my-project-id",
  "firebase_api_key": "AIza...",
  "firebase_api_keys": "AIzaKey1,AIzaKey2",
  "query_timeout": 3
}
```

### Firebase demo config (Realtime DB)

```json
{
  "db_type": "firebase",
  "firebase_mode": "realtime",
  "firebase_project_id": "birdntl-11a77",
  "firebase_database_url_primary": "https://birdntl-11a77-default-rtdb.firebaseio.com",
  "firebase_database_url_secondary": "https://birdntl-11a77-default-rtdb.firebasedatabase.app",
  "firebase_test_path": "/",
  "query_timeout": 3
}
```

Set `FIREBASE_API_KEY` or `FIREBASE_API_KEYS` in `.env` (secrets are not stored in docs/samples).
For `firebase_mode=realtime`, set both `firebase_database_url_primary` and `firebase_database_url_secondary`.

### POST to `/config/database`

```bash
curl -X POST http://localhost:8000/config/database \
  -H "Content-Type: application/json" \
  -d '{"db_type":"sqlite","database_name":":memory:","query_timeout":2,"test_query":"SELECT 1;"}'
```

## 6) Testing Instructions

```bash
pytest -q
```

Covers:
- backend health
- run-once monitoring
- metrics endpoint
- database missing config behavior
- critical alert generation on DB failure
- alert recovery behavior
- Firebase config error detection
- logging behavior

## 7) Integration Readiness (Operations Agent)

The alert model is intentionally structured for future hand-off:

- `alert_type`, `severity`, `source`, `message`, timestamps, and lifecycle state (`is_active`, `resolved_at`).
- Future bridge can map active critical alerts to ticket payloads for the Operations Agent.

## 8) Future Improvements

1. Add notification channels (email, Slack, webhook) for critical alerts.
2. Add service/process monitor plugins (systemd, Docker, Kubernetes).
3. Add SLA policy rules and forecasted breach scoring.
4. Add correlation engine across DB, API, and host signals.
5. Add multi-target configuration UI with saved profiles.
