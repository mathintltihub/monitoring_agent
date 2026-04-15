const els = {
  overallStatus: document.getElementById("overall-status"),
  lastChecked: document.getElementById("last-checked"),
  dbStatus: document.getElementById("db-status"),
  dbMessage: document.getElementById("db-message"),
  dbResponse: document.getElementById("db-response"),
  firebaseEndpoints: document.getElementById("firebase-endpoints"),
  cpu: document.getElementById("cpu-percent"),
  memory: document.getElementById("memory-percent"),
  disk: document.getElementById("disk-percent"),
  hostReachable: document.getElementById("host-reachable"),
  alertsBody: document.getElementById("alerts-body"),
  logsList: document.getElementById("logs-list"),
  refreshIndicator: document.getElementById("refresh-indicator"),
  runOnceBtn: document.getElementById("run-once-btn"),
  configForm: document.getElementById("db-config-form"),
  configFeedback: document.getElementById("config-feedback"),
};

function statusClass(value) {
  if (["healthy", "ok"].includes(value)) return "healthy";
  if (["warning", "warn"].includes(value)) return "warning";
  if (["critical", "error"].includes(value)) return "critical";
  return "info";
}

function renderStatusChip(el, text) {
  el.className = `status-chip ${statusClass((text || "").toLowerCase())}`;
  el.textContent = (text || "info").toUpperCase();
}

async function getJson(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const payload = await res.text();
    throw new Error(payload || `HTTP ${res.status}`);
  }
  return res.json();
}

async function refreshAll() {
  try {
    const [status, metrics, dbStatus, alerts, logs, cfg] = await Promise.all([
      getJson("/system-status"),
      getJson("/metrics"),
      getJson("/database-status"),
      getJson("/alerts"),
      getJson("/logs"),
      getJson("/config"),
    ]);

    renderStatusChip(els.overallStatus, status.overall_status);
    els.lastChecked.textContent = status.last_checked ? new Date(status.last_checked).toLocaleString() : "-";

    renderStatusChip(els.dbStatus, dbStatus.status);
    els.dbMessage.textContent = dbStatus.message || "-";
    els.dbResponse.textContent = dbStatus.response_time_ms != null ? `${dbStatus.response_time_ms} ms` : "-";
    if (Array.isArray(dbStatus.endpoint_results) && dbStatus.endpoint_results.length > 0) {
      const lines = dbStatus.endpoint_results.map((item) => {
        const state = item.connected ? "OK" : "FAIL";
        const rt = item.response_time_ms != null ? `${item.response_time_ms} ms` : "-";
        return `${state} | ${rt} | ${item.url}`;
      });
      els.firebaseEndpoints.innerHTML = lines.map((line) => `<div>${line}</div>`).join("");
    } else {
      els.firebaseEndpoints.textContent = "";
    }

    els.cpu.textContent = metrics.cpu_percent != null ? `${metrics.cpu_percent}%` : "-";
    els.memory.textContent = metrics.memory_percent != null ? `${metrics.memory_percent}%` : "-";
    els.disk.textContent = metrics.disk_percent != null ? `${metrics.disk_percent}%` : "-";
    els.hostReachable.textContent = metrics.host_reachable == null ? "-" : metrics.host_reachable ? "Yes" : "No";

    renderAlerts(alerts);
    renderLogs(logs);
    hydrateConfig(cfg.database || {});
  } catch (err) {
    console.error(err);
    els.refreshIndicator.textContent = "Auto-refresh: ERROR";
    els.refreshIndicator.className = "badge critical";
  }
}

function renderAlerts(alerts) {
  if (!alerts || alerts.length === 0) {
    els.alertsBody.innerHTML = '<tr><td colspan="5">No active alerts</td></tr>';
    return;
  }

  els.alertsBody.innerHTML = alerts
    .map(
      (a) => `
    <tr>
      <td><span class="badge ${statusClass(a.severity)}">${a.severity}</span></td>
      <td>${a.alert_type}</td>
      <td>${a.source}</td>
      <td>${a.message}</td>
      <td>${new Date(a.detected_at).toLocaleString()}</td>
    </tr>
  `
    )
    .join("");
}

function renderLogs(logs) {
  if (!logs || logs.length === 0) {
    els.logsList.innerHTML = '<div class="log-item">No logs yet</div>';
    return;
  }
  const recent = logs.slice(-30).reverse();
  els.logsList.innerHTML = recent
    .map(
      (log) =>
        `<div class="log-item">${new Date(log.timestamp).toLocaleString()} | ${log.status.toUpperCase()} | ${log.target}</div>`
    )
    .join("");
}

function hydrateConfig(db) {
  for (const [key, value] of Object.entries(db)) {
    if (key === "firebase_api_key" || key === "firebase_api_keys") {
      continue;
    }
    const field = els.configForm.elements.namedItem(key);
    if (!field) continue;
    field.value = value == null ? "" : value;
  }
}

els.runOnceBtn.addEventListener("click", async () => {
  els.runOnceBtn.disabled = true;
  try {
    await getJson("/monitor/run-once", { method: "POST" });
    await refreshAll();
  } finally {
    els.runOnceBtn.disabled = false;
  }
});

els.configForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    db_type: els.configForm.db_type.value,
    host: els.configForm.host.value,
    port: els.configForm.port.value ? Number(els.configForm.port.value) : null,
    database_name: els.configForm.database_name.value,
    username: els.configForm.username.value,
    password: els.configForm.password.value,
    query_timeout: Number(els.configForm.query_timeout.value || 3),
    test_query: els.configForm.test_query.value,
    firebase_mode: els.configForm.firebase_mode.value,
    firebase_project_id: els.configForm.firebase_project_id.value,
    firebase_api_key: els.configForm.firebase_api_key.value,
    firebase_api_keys: els.configForm.firebase_api_keys.value,
    firebase_database_url: els.configForm.firebase_database_url.value,
    firebase_database_url_primary: els.configForm.firebase_database_url_primary.value,
    firebase_database_url_secondary: els.configForm.firebase_database_url_secondary.value,
    firebase_test_path: els.configForm.firebase_test_path.value,
  };

  try {
    await getJson("/config/database", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    els.configFeedback.textContent = "Configuration saved";
    els.configFeedback.className = "meta ok";
    await refreshAll();
  } catch (err) {
    els.configFeedback.textContent = `Failed to save config: ${err.message}`;
    els.configFeedback.className = "meta error";
  }
});

refreshAll();
setInterval(refreshAll, 5000);
