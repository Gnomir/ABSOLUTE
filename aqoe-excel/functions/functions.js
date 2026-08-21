/* global Office */
"use strict";

// ── Configuration ────────────────────────────────────────────────────────────

const STORAGE_KEY_URL = "aqoe_base_url";
const STORAGE_KEY_KEY = "aqoe_api_key";
const DEFAULT_BASE_URL = "http://localhost:8000";
const API_V1 = "/api/v1";
const VERSION = "1.0.0";

function getConfig() {
  return {
    baseUrl: localStorage.getItem(STORAGE_KEY_URL) || DEFAULT_BASE_URL,
    apiKey:  localStorage.getItem(STORAGE_KEY_KEY) || "",
  };
}

function authHeaders(apiKey) {
  const headers = { "Content-Type": "application/json" };
  if (apiKey && apiKey.startsWith("aqoe_")) {
    headers["Authorization"] = "Bearer " + apiKey;
  } else if (apiKey) {
    headers["X-License-Key"] = apiKey;
  }
  return headers;
}

async function callAqoe(method, path, body) {
  const { baseUrl, apiKey } = getConfig();
  const url = baseUrl.replace(/\/$/, "") + API_V1 + path;
  const opts = {
    method,
    headers: authHeaders(apiKey),
  };
  if (body !== undefined) {
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(url, opts);
  if (!resp.ok) {
    throw new Error("AQOE HTTP " + resp.status);
  }
  return resp.json();
}

async function callAqoeHealth() {
  const { baseUrl, apiKey } = getConfig();
  const url = baseUrl.replace(/\/$/, "") + "/health";
  const resp = await fetch(url, { headers: authHeaders(apiKey) });
  if (!resp.ok) throw new Error("HTTP " + resp.status);
  return resp.json();
}

function numOrError(value, fallback) {
  if (typeof value === "number" && isFinite(value)) return value;
  return fallback !== undefined ? fallback : CustomFunctions.Error.VALUE;
}

// ── Custom Functions ──────────────────────────────────────────────────────────

/**
 * O(1) quantum amplitude computation.
 * @customfunction
 * @param {number} qubits Mathematical dimensionality (1 – 5,000,000,000)
 * @returns {number} Quantum probability amplitude (0–1)
 */
async function COMPUTE(qubits) {
  // 2026-08-21 fix: real /optimize (api/routes/optimize.py::OptimizeRequest)
  // requires `engine` (logistics|finance|general) and `qubit_count` -- this
  // sent `qubits`/`target`, neither of which the model accepts, causing a
  // real 422 (missing required fields `engine`, `qubit_count`) on every
  // call. `target` is accepted by no OptimizeRequest field and is silently
  // ignored server-side even when present, so the parameter is dropped.
  // The real response nests the amplitude under result.probability, not
  // top-level data.probability (top-level "engine" just echoes back the
  // request's engine="general", not the compute engine label).
  try {
    const data = await callAqoe("POST", "/optimize", {
      engine: "general",
      qubit_count: Math.round(qubits),
    });
    return numOrError((data.result || {}).probability);
  } catch (e) {
    return CustomFunctions.Error.VALUE;
  }
}

/**
 * Screen a compound and return its estimated IC50 (nM).
 * @customfunction
 * @param {string} smiles SMILES string (e.g. "CC(=O)Oc1ccccc1C(=O)O")
 * @param {string} [target=""] Target protein name or PDB ID (e.g. "EGFR")
 * @returns {number} Estimated IC50 in nanomolar (nM)
 */
async function SCREEN(smiles, target) {
  if (!smiles || smiles.trim() === "") return CustomFunctions.Error.VALUE;
  try {
    const data = await callAqoe("POST", "/pharma/screen-smiles", {
      compounds: [smiles.trim()],
      target_protein: target || "unknown",
      top_hits: 1,
      apply_lipinski_filter: false,
    });
    const hits = data.hits || [];
    if (hits.length === 0) return 0;
    return numOrError(hits[0].ic50_nm, 0);
  } catch (e) {
    return CustomFunctions.Error.VALUE;
  }
}

/**
 * Return the QED drug-likeness score for a compound (0–1, higher = more drug-like).
 * @customfunction
 * @param {string} smiles SMILES string
 * @returns {number} QED score (0–1)
 */
async function QED(smiles) {
  if (!smiles || smiles.trim() === "") return CustomFunctions.Error.VALUE;
  try {
    const data = await callAqoe("POST", "/pharma/screen-smiles", {
      compounds: [smiles.trim()],
      target_protein: "unknown",
      top_hits: 1,
      apply_lipinski_filter: false,
    });
    const hits = data.hits || [];
    if (hits.length === 0) return 0;
    // 2026-08-21 fix: a hit_entry from /pharma/screen-smiles
    // (api/routes/pharma.py) has no "qed" field -- the real name is
    // "qed_score". This silently returned 0 for every real compound.
    return numOrError(hits[0].qed_score, 0);
  } catch (e) {
    return CustomFunctions.Error.VALUE;
  }
}

// 2026-08-21 fix: the real /pharma/admet-smiles response (api/routes/
// pharma.py) never had "bbb", "ppb_pct", "half_life_h", or "overall_risk"
// as top-level keys (real names: bbb_class, plasma_protein_binding_pct,
// estimated_half_life_h, verdict) -- data[prop] silently returned undefined
// -> "" for every one of the JSDoc's own documented property names except
// caco2_class/bcs_class/hepatotoxicity_risk. "qed" was dropped entirely --
// QED is a screening-result field, never part of the ADMET response, so it
// could only ever have resolved to "". Short, friendly names are kept
// working via this alias map rather than forcing callers to learn the raw
// API field names.
const _ADMET_ALIASES = {
  bbb: "bbb_class",
  ppb_pct: "plasma_protein_binding_pct",
  half_life_h: "estimated_half_life_h",
  overall_risk: "verdict",
};

/**
 * Predict an ADMET property for a compound.
 * @customfunction
 * @param {string} smiles SMILES string
 * @param {string} [property="overall_risk"] Property: bbb | caco2_class | bcs_class | ppb_pct | half_life_h | hepatotoxicity_risk | overall_risk
 * @returns {string|number} Property value
 */
async function ADMET(smiles, property) {
  if (!smiles || smiles.trim() === "") return CustomFunctions.Error.VALUE;
  try {
    const data = await callAqoe("POST", "/pharma/admet-smiles", {
      smiles: smiles.trim(),
    });
    const prop = (property || "overall_risk").toLowerCase();
    const realField = _ADMET_ALIASES[prop] || prop;
    const val = data[realField];
    if (val === undefined) return "";
    return val;
  } catch (e) {
    return CustomFunctions.Error.VALUE;
  }
}

/**
 * Return IC50 estimate (nM) — shorthand for AQOE.SCREEN.
 * @customfunction
 * @param {string} smiles SMILES string
 * @param {string} [target=""] Target protein
 * @returns {number} IC50 in nM
 */
async function IC50(smiles, target) {
  return SCREEN(smiles, target);
}

/**
 * Check if the AQOE API is reachable.
 * @customfunction
 * @returns {string} "ok" if healthy, error message otherwise
 */
async function HEALTH() {
  try {
    await callAqoeHealth();
    return "ok";
  } catch (e) {
    return "error: " + e.message;
  }
}

/**
 * Return AQOE SDK version.
 * @customfunction
 * @returns {string} Version string
 */
function SDKVERSION() {
  return VERSION;
}

// ── Register with Office.js ──────────────────────────────────────────────────

CustomFunctions.associate("COMPUTE",    COMPUTE);
CustomFunctions.associate("SCREEN",     SCREEN);
CustomFunctions.associate("QED",        QED);
CustomFunctions.associate("ADMET",      ADMET);
CustomFunctions.associate("IC50",       IC50);
CustomFunctions.associate("HEALTH",     HEALTH);
CustomFunctions.associate("SDKVERSION", SDKVERSION);
