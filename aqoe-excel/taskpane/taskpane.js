/* global Office */
"use strict";

const STORAGE_KEY_URL = "aqoe_base_url";
const STORAGE_KEY_KEY = "aqoe_api_key";
const DEFAULT_BASE_URL = "http://localhost:8000";

Office.onReady(function () {
  document.getElementById("version").textContent = "v1.0.0";

  const savedUrl = localStorage.getItem(STORAGE_KEY_URL) || DEFAULT_BASE_URL;
  const savedKey = localStorage.getItem(STORAGE_KEY_KEY) || "";
  document.getElementById("baseUrl").value = savedUrl;
  document.getElementById("apiKey").value = savedKey;

  document.getElementById("btnSave").addEventListener("click", onSave);
  document.getElementById("btnTest").addEventListener("click", onTest);
});

function showStatus(type, message) {
  const el = document.getElementById("statusMsg");
  el.className = "status " + type;
  el.textContent = message;
}

function authHeaders(apiKey) {
  const h = { "Content-Type": "application/json" };
  if (apiKey && apiKey.startsWith("aqoe_")) {
    h["Authorization"] = "Bearer " + apiKey;
  } else if (apiKey) {
    h["X-License-Key"] = apiKey;
  }
  return h;
}

function onSave() {
  const baseUrl = document.getElementById("baseUrl").value.trim();
  const apiKey  = document.getElementById("apiKey").value.trim();

  if (!baseUrl) {
    showStatus("err", "API Base URL is required.");
    return;
  }

  try {
    new URL(baseUrl);
  } catch (_) {
    showStatus("err", "Invalid URL format.");
    return;
  }

  localStorage.setItem(STORAGE_KEY_URL, baseUrl);
  localStorage.setItem(STORAGE_KEY_KEY, apiKey);
  showStatus("ok", "Settings saved.");
}

async function onTest() {
  const baseUrl = document.getElementById("baseUrl").value.trim();
  const apiKey  = document.getElementById("apiKey").value.trim();

  if (!baseUrl) {
    showStatus("err", "Enter an API Base URL first.");
    return;
  }

  showStatus("info", "Testing connection…");

  const url = baseUrl.replace(/\/$/, "") + "/health";
  try {
    const resp = await fetch(url, {
      method: "GET",
      headers: authHeaders(apiKey),
    });
    if (resp.ok) {
      const data = await resp.json().catch(() => ({}));
      const engine = data.engine || data.status || "ok";
      showStatus("ok", "Connected — " + engine);
    } else {
      showStatus("err", "HTTP " + resp.status + " — check URL or key.");
    }
  } catch (e) {
    showStatus("err", "Cannot reach server: " + e.message);
  }
}
