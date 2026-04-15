from __future__ import annotations

import time
from typing import Any, Dict

import httpx


def _normalize_path(value: str) -> str:
    path = (value or "/").strip()
    if not path.startswith("/"):
        path = f"/{path}"
    return path


def _check_firestore(project_id: str, api_key: str, timeout: float) -> Dict[str, Any]:
    start = time.perf_counter()
    url = f"https://firestore.googleapis.com/v1/projects/{project_id}/databases/(default)"
    params = {"key": api_key}

    try:
        response = httpx.get(url, params=params, timeout=timeout)
        response_ms = round((time.perf_counter() - start) * 1000, 2)
        if response.status_code == 200:
            return {
                "connected": True,
                "response_time_ms": response_ms,
                "message": "Firebase Firestore check succeeded",
                "error_code": None,
            }
        if response.status_code in {401, 403}:
            detail = ""
            try:
                detail = response.json().get("error", {}).get("message", "")
            except Exception:
                detail = ""
            if "API keys are not supported" in detail:
                return {
                    "connected": True,
                    "response_time_ms": response_ms,
                    "message": "Firestore endpoint reachable, but API key cannot validate data-plane health. Add service-account/OAuth credentials for deep Firestore checks.",
                    "error_code": "insufficient_auth",
                }
            return {
                "connected": False,
                "response_time_ms": response_ms,
                "message": f"Firebase Firestore auth rejected (HTTP {response.status_code})",
                "error_code": "auth_failed",
            }
        return {
            "connected": False,
            "response_time_ms": response_ms,
            "message": f"Firebase Firestore unhealthy response (HTTP {response.status_code})",
            "error_code": "service_error",
        }
    except Exception as exc:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": f"Firebase Firestore connectivity failed: {exc}",
            "error_code": "connection_failed",
        }


def _check_realtime_db(database_url: str, api_key: str, timeout: float, test_path: str) -> Dict[str, Any]:
    start = time.perf_counter()
    base = database_url.rstrip("/")
    path = _normalize_path(test_path)
    url = f"{base}{path}.json"
    params = {"timeout": f"{int(max(timeout, 1))}s"}
    if api_key:
        params["auth"] = api_key

    try:
        response = httpx.get(url, params=params, timeout=timeout)
        response_ms = round((time.perf_counter() - start) * 1000, 2)
        if response.status_code == 200:
            return {
                "connected": True,
                "response_time_ms": response_ms,
                "message": "Firebase Realtime Database check succeeded",
                "error_code": None,
            }
        if response.status_code in {401, 403}:
            return {
                "connected": False,
                "response_time_ms": response_ms,
                "message": f"Firebase Realtime DB auth rejected (HTTP {response.status_code})",
                "error_code": "auth_failed",
            }
        return {
            "connected": False,
            "response_time_ms": response_ms,
            "message": f"Firebase Realtime DB unhealthy response (HTTP {response.status_code})",
            "error_code": "service_error",
        }
    except Exception as exc:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": f"Firebase Realtime DB connectivity failed: {exc}",
            "error_code": "connection_failed",
        }


def _merge_endpoint_results(results: list[Dict[str, Any]]) -> Dict[str, Any]:
    successes = [r for r in results if r.get("connected")]
    failures = [r for r in results if not r.get("connected")]
    partials = [r for r in results if r.get("error_code") == "partial_failure"]
    endpoint_results = [
        {
            "url": r.get("url"),
            "connected": r.get("connected"),
            "response_time_ms": r.get("response_time_ms"),
            "error_code": r.get("error_code"),
            "message": r.get("message"),
        }
        for r in results
    ]

    if successes and not failures and not partials:
        max_rt = max((r.get("response_time_ms") or 0) for r in successes)
        return {
            "connected": True,
            "response_time_ms": max_rt,
            "message": "Firebase Realtime Database checks succeeded on both endpoints",
            "error_code": None,
            "endpoint_results": endpoint_results,
        }

    if (successes and failures) or partials:
        sample_success = successes[0]
        return {
            "connected": True,
            "response_time_ms": sample_success.get("response_time_ms"),
            "message": "Firebase partial risk: one Realtime Database endpoint failed",
            "error_code": "partial_failure",
            "endpoint_results": endpoint_results,
        }

    merged = failures[0]
    merged["endpoint_results"] = endpoint_results
    return merged


def check_firebase_connection(config: Dict[str, Any]) -> Dict[str, Any]:
    project_id = (config.get("firebase_project_id") or "").strip()
    single_api_key = (config.get("firebase_api_key") or "").strip()
    raw_api_keys = config.get("firebase_api_keys") or ""
    database_url_primary = (config.get("firebase_database_url_primary") or "").strip()
    database_url_secondary = (config.get("firebase_database_url_secondary") or "").strip()
    database_url_fallback = (config.get("firebase_database_url") or "").strip()
    mode = (config.get("firebase_mode") or "realtime").strip().lower()
    timeout = float(config.get("query_timeout", 3))
    test_path = config.get("firebase_test_path") or "/"
    api_keys = [k.strip() for k in str(raw_api_keys).split(",") if k.strip()]
    if single_api_key and single_api_key not in api_keys:
        api_keys.insert(0, single_api_key)
    if not database_url_primary and database_url_fallback:
        database_url_primary = database_url_fallback
    if not database_url_secondary and database_url_primary.endswith(".firebaseio.com"):
        database_url_secondary = database_url_primary.replace(
            ".firebaseio.com", ".firebasedatabase.app"
        )

    if not api_keys:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": "Firebase API key is required (firebase_api_key or firebase_api_keys)",
            "error_code": "config_error",
        }

    if mode == "realtime":
        if not database_url_primary or not database_url_secondary:
            return {
                "connected": False,
                "response_time_ms": None,
                "message": "firebase_database_url_primary and firebase_database_url_secondary are required for realtime mode",
                "error_code": "config_error",
            }
        endpoint_checks = []
        for endpoint in [database_url_primary, database_url_secondary]:
            per_key_results = []
            for api_key in api_keys:
                result = _check_realtime_db(endpoint, api_key, timeout, test_path)
                result["url"] = endpoint
                per_key_results.append(result)

            key_successes = [r for r in per_key_results if r.get("connected")]
            if key_successes and len(key_successes) < len(per_key_results):
                endpoint_checks.append(
                    {
                        "url": endpoint,
                        "connected": True,
                        "response_time_ms": key_successes[0].get("response_time_ms"),
                        "message": f"Partial API-key risk on endpoint ({len(per_key_results) - len(key_successes)} failed)",
                        "error_code": "partial_failure",
                    }
                )
            elif key_successes:
                endpoint_checks.append(
                    {
                        "url": endpoint,
                        "connected": True,
                        "response_time_ms": max((r.get("response_time_ms") or 0) for r in key_successes),
                        "message": "Endpoint healthy for all API keys",
                        "error_code": None,
                    }
                )
            else:
                failed = per_key_results[0]
                endpoint_checks.append(
                    {
                        "url": endpoint,
                        "connected": False,
                        "response_time_ms": failed.get("response_time_ms"),
                        "message": failed.get("message"),
                        "error_code": failed.get("error_code"),
                    }
                )
        return _merge_endpoint_results(endpoint_checks)

    if mode in {"firestore", "auto"} and not project_id:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": "firebase_project_id is required for firestore mode",
            "error_code": "config_error",
        }

    if mode == "auto" and not database_url_primary and not database_url_fallback:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": "Firebase config incomplete. Provide FIREBASE_PROJECT_ID or FIREBASE_DATABASE_URL.",
            "error_code": "config_error",
        }

    if mode not in {"firestore", "auto", "realtime"}:
        return {
            "connected": False,
            "response_time_ms": None,
            "message": f"Unsupported firebase_mode: {mode}",
            "error_code": "config_error",
        }

    successes = []
    failures = []
    for api_key in api_keys:
        result = _check_firestore(project_id, api_key, timeout)
        if result.get("connected"):
            successes.append(result)
        else:
            failures.append(result)

    if successes and not failures:
        best = successes[0]
        best["message"] = f"Firebase check succeeded for all {len(api_keys)} API key(s)"
        best["endpoint_results"] = []
        return best

    if successes and failures:
        sample_success = successes[0]
        return {
            "connected": True,
            "response_time_ms": sample_success.get("response_time_ms"),
            "message": f"Firebase partial risk: {len(failures)} of {len(api_keys)} API key(s) failed",
            "error_code": "partial_failure",
            "endpoint_results": [],
        }

    failed = failures[0]
    failed["endpoint_results"] = []
    return failed
