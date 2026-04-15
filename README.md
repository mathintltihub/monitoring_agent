# Monitoring Agent (Local-First)

A deterministic, continuously running infrastructure monitoring console built with FastAPI + HTML/CSS/JS.

It monitors:
- system metrics (CPU, memory, disk, host reachability)
- database/connectivity health (PostgreSQL, MySQL, SQLite, Firebase)
- service/API health (optional endpoint checks)
- alert lifecycle (create, dedupe, update, resolve)

No LLM is required for core monitoring logic.

## Features

- Continuous monitoring loop (`monitor_interval_seconds`)
- Manual one-shot run (`POST /monitor/run-once`)
- Rule-based warning/critical detection
- Alert history + active alert list
- Local JSON persistence for logs/alerts/config
- Firebase Realtime DB dual-endpoint checks
- Env-first secret handling (`.env` loaded automatically)
- Dashboard auto-refresh + config form

## Tech Stack

- Backend: FastAPI
- Frontend: HTML/CSS/JavaScript
- Metrics: `psutil`
- HTTP checks: `httpx`
- Local persistence: JSON files in `backend/data/`

## Project Structure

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
│   │   └── monitor_config.json
│   ├── services/
│   │   ├── monitor_engine.py
│   │   ├── alert_engine.py
│   │   ├── metrics_collector.py
│   │   ├── db_monitor.py
│   │   ├── service_monitor.py
│   │   ├── reporter.py
│   │   └── logger.py
│   └── connectors/
│       ├── firebase_connector.py
│       ├── postgres_connector.py
│       ├── mysql_connector.py
│       └── sqlite_connector.py
├── tests/
│   ├── conftest.py
│   └── test_api.py
├── requirements.txt
├── package.json
├── .env.example
└── README.md
```

## Quick Start

1. Create Python environment and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Create environment file:

```bash
cp .env.example .env
```

3. Start app:

```bash
npm run dev
```

Open: `http://localhost:8000`

Notes:
- `npm run dev` auto-cleans stale listeners on port `8000` before startup.
- `.env` is auto-loaded by backend at runtime (`python-dotenv`).

## NPM Scripts

- `npm run dev` -> activate `.venv` and run FastAPI with reload on `8000`
- `npm run start` -> direct uvicorn start (no pre-clean)
- `npm run test` -> run `pytest -q`

## Environment Configuration

Use `.env` (see `.env.example`).

Important keys:
- `MONITOR_INTERVAL_SECONDS`
- `ENABLE_SYSTEM_METRICS`
- `ENABLE_DB_MONITORING`
- `ENABLE_API_MONITORING`
- `API_HEALTH_TARGET`

Firebase (current defaults target `birdntl-11a77`):
- `FIREBASE_PROJECT_ID`
- `FIREBASE_API_KEY` or `FIREBASE_API_KEYS`
- `FIREBASE_MODE` (`realtime`/`firestore`/`auto`)
- `FIREBASE_DATABASE_URL_PRIMARY`
- `FIREBASE_DATABASE_URL_SECONDARY`
- `FIREBASE_TEST_PATH`

## API Endpoints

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

## Database Monitoring Config Examples

### SQLite

```json
{
  "db_type": "sqlite",
  "database_name": ":memory:",
  "query_timeout": 2,
  "test_query": "SELECT 1;"
}
```

### Firebase Realtime (dual endpoint)

```json
{
  "db_type": "firebase",
  "firebase_mode": "realtime",
  "firebase_project_id": "birdntl-11a77",
  "firebase_database_url_primary": "https://birdntl-11a77-default-rtdb.firebaseio.com",
  "firebase_database_url_secondary": "https://birdntl-11a77-default-rtdb.firebasedatabase.app",
  "firebase_test_path": "/",
  "query_timeout": 3,
  "firebase_api_key": "<set via .env or request payload>"
}
```

### Update via API

```bash
curl -X POST http://localhost:8000/config/database \
  -H "Content-Type: application/json" \
  -d '{
    "db_type":"firebase",
    "firebase_mode":"realtime",
    "firebase_project_id":"birdntl-11a77",
    "firebase_database_url_primary":"https://birdntl-11a77-default-rtdb.firebaseio.com",
    "firebase_database_url_secondary":"https://birdntl-11a77-default-rtdb.firebasedatabase.app",
    "firebase_test_path":"/",
    "query_timeout":3
  }'
```

## Alerting Behavior

Severity states:
- `info`
- `warning`
- `critical`

Examples:
- CPU high -> warning/critical by threshold
- Database unreachable -> critical (`database_down`)
- Partial Firebase endpoint/key failure -> warning (`database_partial_failure`)
- Recovery -> active alerts are resolved with `resolved_at`

## Secret Handling

- Prefer secrets in `.env`.
- Runtime config API returns redacted key values.
- Secrets are not documented in README examples.
- `.gitignore` excludes `.env` and `.venv`.

## Testing

Run:

```bash
source .venv/bin/activate
pytest -q
```

Current suite covers:
- health and metrics endpoints
- one-cycle execution
- missing config handling
- critical alert generation
- alert recovery behavior
- Firebase validation and partial failure scenarios
- config redaction behavior

## Troubleshooting

### 1) `ERROR: [Errno 48] Address already in use`
Use:

```bash
npm run dev
```

`dev` script handles stale port cleanup automatically.

### 2) Firebase says API key missing
- Ensure `.env` exists and contains `FIREBASE_API_KEY` or `FIREBASE_API_KEYS`.
- Restart server after editing `.env`.

### 3) Firebase Realtime returns `404` / DNS failures
- Verify Realtime Database is enabled in Firebase console.
- Copy exact Realtime DB URL from console.
- Ensure primary/secondary URL values are correct.

## Operations Agent Integration Readiness

Alert objects are structured for downstream ticketing workflows:
- `alert_type`
- `severity`
- `source`
- `message`
- `detected_at`
- `is_active`
- `resolved_at`

This enables future bridge logic: Monitoring Agent -> Operations Agent ticket creation.
