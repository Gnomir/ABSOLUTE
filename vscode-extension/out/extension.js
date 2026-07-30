"use strict";
/**
 * A.B.S.O.L.U.T.E. Quantum Engine — VS Code Extension
 *
 * O(1) Quantum Amplitude Amplification inline compute, status bar, benchmarks.
 * RealityForge Ω-7 MAXIMA | Author: Inventor Mironov Mykhailo Viktorovych
 */
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.activate = activate;
exports.deactivate = deactivate;
const http = __importStar(require("http"));
const https = __importStar(require("https"));
const vscode = __importStar(require("vscode"));
// ─── Configuration ────────────────────────────────────────────────────────────
function getConfig() {
    const cfg = vscode.workspace.getConfiguration("absolute");
    return {
        apiUrl: cfg.get("apiUrl", "http://localhost:8000"),
        licenseKey: cfg.get("licenseKey", ""),
        defaultQubits: cfg.get("defaultQubits", 1000),
        showStatusBar: cfg.get("showStatusBar", true),
        statusBarInterval: cfg.get("statusBarInterval", 30),
        inlineDecorationsEnabled: cfg.get("inlineDecorationsEnabled", true),
        // Engine Mode (Etap 3 — per-request X-AQOE-Engine-Mode header)
        engineMode: cfg.get("engineMode", "auto"),
    };
}
/** Short display label for engine mode shown in the status bar. */
function engineModeLabel(mode) {
    switch (mode) {
        case "rust_native":
        case "rust":
            return "Rust";
        case "wasm":
            return "WASM";
        case "python":
            return "Py";
        default:
            return "Auto";
    }
}
// ─── HTTP helpers ─────────────────────────────────────────────────────────────
function apiRequest(method, path, body, retries = 2) {
    return new Promise((resolve, reject) => {
        const cfg = getConfig();
        const url = new URL(path, cfg.apiUrl);
        const isHttps = url.protocol === "https:";
        const lib = isHttps ? https : http;
        const payload = body ? JSON.stringify(body) : undefined;
        const headers = {
            "Content-Type": "application/json",
            Accept: "application/json",
        };
        if (cfg.licenseKey) {
            headers["X-License-Key"] = cfg.licenseKey;
        }
        // Engine Mode override header (Etap 3) — sent on every request so that
        // per-request override takes effect without changing server-side saved prefs.
        if (cfg.engineMode && cfg.engineMode !== "auto") {
            headers["X-AQOE-Engine-Mode"] = cfg.engineMode;
        }
        if (payload) {
            headers["Content-Length"] = Buffer.byteLength(payload).toString();
        }
        const makeRequest = (attempt) => {
            const req = lib.request({
                hostname: url.hostname,
                port: url.port || (isHttps ? 443 : 80),
                path: url.pathname + url.search,
                method,
                headers,
                timeout: 15000, // Increased from 10s to 15s
            }, (res) => {
                let data = "";
                res.on("data", (chunk) => (data += chunk));
                res.on("end", () => {
                    try {
                        if (res.statusCode && res.statusCode >= 400) {
                            const errorMsg = `HTTP ${res.statusCode}: ${data.slice(0, 200)}`;
                            // Retry on 5xx errors or 429 (rate limit)
                            if (attempt < retries && (res.statusCode >= 500 || res.statusCode === 429)) {
                                const delay = Math.pow(2, attempt) * 1000; // Exponential backoff
                                vscode.window.showWarningMessage(`A.B.S.O.L.U.T.E.: Server error ${res.statusCode}, retrying in ${delay / 1000}s...`);
                                setTimeout(() => makeRequest(attempt + 1), delay);
                            }
                            else {
                                reject(new Error(errorMsg));
                            }
                        }
                        else {
                            resolve(JSON.parse(data));
                        }
                    }
                    catch {
                        reject(new Error(`Invalid JSON response: ${data.slice(0, 200)}`));
                    }
                });
            });
            req.on("error", (err) => {
                if (attempt < retries && err.code === "ECONNREFUSED") {
                    const delay = Math.pow(2, attempt) * 1000;
                    setTimeout(() => makeRequest(attempt + 1), delay);
                }
                else {
                    reject(err);
                }
            });
            req.on("timeout", () => {
                req.destroy();
                if (attempt < retries) {
                    const delay = Math.pow(2, attempt) * 1000;
                    setTimeout(() => makeRequest(attempt + 1), delay);
                }
                else {
                    reject(new Error("Request timed out (15s)"));
                }
            });
            if (payload) {
                req.write(payload);
            }
            req.end();
        };
        makeRequest(0);
    });
}
// ─── Decorations ─────────────────────────────────────────────────────────────
const inlineDecorationType = vscode.window.createTextEditorDecorationType({
    after: {
        margin: "0 0 0 2em",
        color: new vscode.ThemeColor("editorCodeLens.foreground"),
        fontStyle: "italic",
    },
    rangeBehavior: vscode.DecorationRangeBehavior.ClosedOpen,
});
function setInlineDecoration(editor, range, text) {
    editor.setDecorations(inlineDecorationType, [
        {
            range,
            renderOptions: {
                after: { contentText: ` ⟨ψ| ${text}` },
            },
        },
    ]);
}
function clearDecorations(editor) {
    editor.setDecorations(inlineDecorationType, []);
}
// ─── Commands ─────────────────────────────────────────────────────────────────
async function computeAmplitudeForSelection() {
    const editor = vscode.window.activeTextEditor;
    if (!editor) {
        vscode.window.showWarningMessage("No active editor.");
        return;
    }
    const selection = editor.selection;
    const raw = editor.document.getText(selection).trim();
    const qubits = parseInt(raw, 10);
    if (isNaN(qubits) || qubits < 1) {
        vscode.window.showErrorMessage(`A.B.S.O.L.U.T.E.: Select a positive integer (qubit count). Got: "${raw}"`);
        return;
    }
    const cfg = getConfig();
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Window,
        title: `A.B.S.O.L.U.T.E.: Computing amplitude for ${qubits} qubits…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/optimize/compute", { qubits, targets: [1.0], performance_priority: "balanced" });
            const prob = (result.probability * 100).toFixed(4);
            const amp = result.dominant_amplitude.toExponential(4);
            const label = `P=${prob}% amp=${amp} [${result.engine} | ${result.ops_per_second.toLocaleString()} ops/s]`;
            if (cfg.inlineDecorationsEnabled) {
                setInlineDecoration(editor, selection, label);
                // Auto-clear after 8 seconds
                setTimeout(() => clearDecorations(editor), 8000);
            }
            vscode.window
                .showInformationMessage(`⟨ψ| qubits=${qubits} → P=${prob}% amp=${amp} via ${result.engine}`, "Copy")
                .then((action) => {
                if (action === "Copy") {
                    vscode.env.clipboard.writeText(`qubits=${qubits} probability=${result.probability} amplitude=${result.dominant_amplitude} engine=${result.engine}`);
                }
            });
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`A.B.S.O.L.U.T.E. compute failed: ${msg}`);
        }
    });
}
async function runBenchmark() {
    const panel = vscode.window.createWebviewPanel("absoluteBenchmark", "A.B.S.O.L.U.T.E. Engine Benchmark", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = loadingHtml("Running engine benchmark…");
    try {
        const results = await apiRequest("POST", "/api/v1/benchmark", { iterations: 3, qubit_sizes: [100, 1024, 10000000] });
        panel.webview.html = benchmarkHtml(results.benchmarks);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        panel.webview.html = errorHtml("Benchmark failed", msg);
    }
}
async function showHealth() {
    const panel = vscode.window.createWebviewPanel("absoluteHealth", "A.B.S.O.L.U.T.E. System Health", vscode.ViewColumn.Two, { enableScripts: false });
    panel.webview.html = loadingHtml("Fetching system health…");
    try {
        const health = await apiRequest("GET", "/health");
        panel.webview.html = healthHtml(health);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        panel.webview.html = errorHtml("Health check failed", msg);
    }
}
async function openDocs() {
    const cfg = getConfig();
    const docsUrl = vscode.Uri.parse(`${cfg.apiUrl}/docs`);
    vscode.env.openExternal(docsUrl);
}
async function setApiUrl() {
    const cfg = getConfig();
    const value = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Set API Server URL",
        prompt: "Enter the base URL of your A.B.S.O.L.U.T.E. API server",
        value: cfg.apiUrl,
        validateInput: (v) => {
            try {
                new URL(v);
                return null;
            }
            catch {
                return "Invalid URL";
            }
        },
    });
    if (value !== undefined) {
        await vscode.workspace
            .getConfiguration("absolute")
            .update("apiUrl", value, vscode.ConfigurationTarget.Global);
        vscode.window.showInformationMessage(`A.B.S.O.L.U.T.E. API URL set to: ${value}`);
    }
}
async function setLicenseKey() {
    const value = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Set License Key",
        prompt: "Enter your A.B.S.O.L.U.T.E. license key (X-License-Key)",
        password: true,
        placeHolder: "ABS-PRO-2026-XXXXXXXX",
    });
    if (value !== undefined) {
        await vscode.workspace
            .getConfiguration("absolute")
            .update("licenseKey", value, vscode.ConfigurationTarget.Global);
        vscode.window.showInformationMessage("A.B.S.O.L.U.T.E. license key saved.");
    }
}
async function computeLogistics() {
    const input = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Optimize Logistics Route",
        prompt: "Number of delivery nodes (qubits)",
        value: "1000",
        validateInput: (v) => isNaN(parseInt(v, 10)) || parseInt(v, 10) < 2
            ? "Enter an integer >= 2"
            : null,
    });
    if (!input) {
        return;
    }
    const qubits = parseInt(input, 10);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Optimizing route for ${qubits} nodes…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/logistics/route", {
                nodes: qubits,
                qubits,
                vehicle_count: Math.ceil(qubits / 10),
            });
            vscode.window.showInformationMessage(`Route optimized: efficiency=${(result.optimal_route_efficiency * 100).toFixed(2)}% | fuel savings=${result.fuel_savings_pct.toFixed(1)}% | engine=${result.engine}`);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Logistics optimization failed: ${msg}`);
        }
    });
}
async function computeFinance() {
    const input = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Optimize Portfolio",
        prompt: "Number of assets (qubits)",
        value: "500",
        validateInput: (v) => isNaN(parseInt(v, 10)) || parseInt(v, 10) < 1
            ? "Enter an integer >= 1"
            : null,
    });
    if (!input) {
        return;
    }
    const qubits = parseInt(input, 10);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Optimizing portfolio for ${qubits} assets…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/finance/portfolio", {
                assets: qubits,
                qubits,
                risk_tolerance: 0.5,
            });
            vscode.window.showInformationMessage(`Portfolio optimized: return=${(result.expected_return * 100).toFixed(2)}% | Sharpe=${result.sharpe_ratio.toFixed(3)} | risk=${result.risk_score.toFixed(3)} | engine=${result.engine}`);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Portfolio optimization failed: ${msg}`);
        }
    });
}
// ─── P0+P1+P2 Mathematical Tools ─────────────────────────────────────────────
async function computePoincare() {
    const input = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Poincaré Disk Geometric Engine Selection",
        prompt: "Number of qubits (mathematical dimensionality parameter)",
        value: "2048",
        validateInput: (v) => isNaN(parseInt(v, 10)) || parseInt(v, 10) < 1
            ? "Enter an integer >= 1"
            : null,
    });
    if (!input) {
        return;
    }
    const qubits = parseInt(input, 10);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Computing geometric regime for ${qubits} qubits…`,
    }, async () => {
        try {
            const result = await apiRequest("GET", `/api/v1/math/poincare/${qubits}`);
            const panel = vscode.window.createWebviewPanel("absolutePoincare", `A.B.S.O.L.U.T.E. Poincaré Regime — ${qubits} qubits`, vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = poincareHtml(result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Poincaré computation failed: ${msg}`);
        }
    });
}
async function computeRicci() {
    const input = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Ricci Flow Energy Landscape Smoothing",
        prompt: "Grid size (e.g., 20 or 20x20)",
        value: "20",
        validateInput: (v) => {
            const dims = v.toLowerCase().split("x");
            const valid = dims.every((d) => !isNaN(parseInt(d, 10)) && parseInt(d, 10) > 1);
            return valid ? null : "Enter valid grid size (e.g., 20 or 20x20)";
        },
    });
    if (!input) {
        return;
    }
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Smoothing energy landscape with Ricci flow…`,
    }, async () => {
        try {
            const dims = input.toLowerCase().split("x");
            const gridSize = dims.length === 1
                ? [parseInt(dims[0], 10), parseInt(dims[0], 10)]
                : dims.map((d) => parseInt(d, 10));
            const result = await apiRequest("POST", "/api/v1/math/ricci/smooth", {
                grid_size: gridSize,
                max_iterations: 100,
                convergence_tol: 1e-6,
                learning_rate: 0.01,
            });
            const panel = vscode.window.createWebviewPanel("absoluteRicci", "A.B.S.O.L.U.T.E. Ricci Flow Results", vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = ricciHtml(result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Ricci flow computation failed: ${msg}`);
        }
    });
}
async function computeRiemann() {
    const epsilonInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Riemann Sphere VQE Gradient",
        prompt: "Epsilon parameter (ε) — use 0.0 for North Pole stability test",
        value: "0.0",
        validateInput: (v) => isNaN(parseFloat(v)) ? "Enter a valid number" : null,
    });
    if (!epsilonInput) {
        return;
    }
    const thetaInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Riemann Sphere VQE Gradient",
        prompt: "Theta parameter (θ) — VQE angle",
        value: "0.5",
        validateInput: (v) => isNaN(parseFloat(v)) ? "Enter a valid number" : null,
    });
    if (!thetaInput) {
        return;
    }
    const epsilon = parseFloat(epsilonInput);
    const theta = parseFloat(thetaInput);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Computing VQE gradient via Riemann sphere atlas…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/math/riemann/gradient", { epsilon, theta });
            const panel = vscode.window.createWebviewPanel("absoluteRiemann", "A.B.S.O.L.U.T.E. Riemann Gradient Results", vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = riemannHtml(result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Riemann gradient computation failed: ${msg}`);
        }
    });
}
// ─── Climate Module Commands ─────────────────────────────────────────────────
async function computeClimatePrediction() {
    const region = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
        prompt: "Geographic region name",
        value: "gulf_stream",
        validateInput: (v) => (v.trim().length === 0 ? "Enter region name" : null),
    });
    if (!region) {
        return;
    }
    const horizonInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
        prompt: "Prediction horizon in hours (1-168)",
        value: "72",
        validateInput: (v) => {
            const n = parseInt(v, 10);
            return isNaN(n) || n < 1 || n > 168 ? "Enter hours (1-168)" : null;
        },
    });
    if (!horizonInput) {
        return;
    }
    const qubitsInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Climate Disaster Prediction",
        prompt: "Qubit count (64, 128, 256, 512, 1023)",
        value: "512",
        validateInput: (v) => {
            const n = parseInt(v, 10);
            return [64, 128, 256, 512, 1023].includes(n) ? null : "Enter 64, 128, 256, 512, or 1023";
        },
    });
    if (!qubitsInput) {
        return;
    }
    const horizon = parseInt(horizonInput, 10);
    const qubits = parseInt(qubitsInput, 10);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Predicting climate risks for ${region}…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/climate/predict", {
                region,
                horizon_hours: horizon,
                disaster_types: ["hurricane", "flood", "wildfire"],
                resolution_km: 5.0,
                confidence_threshold: 0.97,
                performance_priority: "accuracy",
                qubits,
            });
            const panel = vscode.window.createWebviewPanel("absoluteClimate", `A.B.S.O.L.U.T.E. Climate Prediction — ${region}`, vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = climatePredictionHtml(result.result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Climate prediction failed: ${msg}`);
        }
    });
}
async function computeOceanTurbulence() {
    const latInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis",
        prompt: "Latitude (-90 to 90)",
        value: "25.5",
        validateInput: (v) => {
            const n = parseFloat(v);
            return isNaN(n) || n < -90 || n > 90 ? "Enter latitude (-90 to 90)" : null;
        },
    });
    if (!latInput) {
        return;
    }
    const lonInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Ocean Turbulence Analysis",
        prompt: "Longitude (-180 to 180)",
        value: "-70.3",
        validateInput: (v) => {
            const n = parseFloat(v);
            return isNaN(n) || n < -180 || n > 180 ? "Enter longitude (-180 to 180)" : null;
        },
    });
    if (!lonInput) {
        return;
    }
    const lat = parseFloat(latInput);
    const lon = parseFloat(lonInput);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Analyzing ocean turbulence at ${lat}, ${lon}…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/climate/ocean-turbulence", {
                location: { lat, lon },
                depth_m: 100,
                sensor_count: 5000,
                qubits: 256,
            });
            const panel = vscode.window.createWebviewPanel("absoluteOcean", "A.B.S.O.L.U.T.E. Ocean Turbulence Analysis", vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = oceanTurbulenceHtml(result.result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Ocean turbulence analysis failed: ${msg}`);
        }
    });
}
async function computeUrbanHeat() {
    const cityInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
        prompt: "City name",
        value: "New York City",
        validateInput: (v) => (v.trim().length === 0 ? "Enter city name" : null),
    });
    if (!cityInput) {
        return;
    }
    const areaInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
        prompt: "City area in km²",
        value: "100",
        validateInput: (v) => {
            const n = parseFloat(v);
            return isNaN(n) || n <= 0 ? "Enter positive number" : null;
        },
    });
    if (!areaInput) {
        return;
    }
    const populationInput = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Urban Heat Island Analysis",
        prompt: "City population",
        value: "1000000",
        validateInput: (v) => {
            const n = parseInt(v, 10);
            return isNaN(n) || n <= 0 ? "Enter positive integer" : null;
        },
    });
    if (!populationInput) {
        return;
    }
    const city = cityInput;
    const area = parseFloat(areaInput);
    const population = parseInt(populationInput, 10);
    await vscode.window.withProgress({
        location: vscode.ProgressLocation.Notification,
        title: `A.B.S.O.L.U.T.E.: Analyzing urban heat for ${city}…`,
    }, async () => {
        try {
            const result = await apiRequest("POST", "/api/v1/climate/urban-heat", {
                city_name: city,
                city_area_km2: area,
                population,
                budget_usd: 5000000,
                green_zones: 150,
                target_trees: 2000,
                qubits: 128,
            });
            const panel = vscode.window.createWebviewPanel("absoluteUrban", `A.B.S.O.L.U.T.E. Urban Heat — ${city}`, vscode.ViewColumn.Two, { enableScripts: false });
            panel.webview.html = urbanHeatHtml(result.result);
        }
        catch (err) {
            const msg = err instanceof Error ? err.message : String(err);
            vscode.window.showErrorMessage(`Urban heat analysis failed: ${msg}`);
        }
    });
}
// ─── Pharma Module Commands ───────────────────────────────────────────────────
async function computePharmaScreen() {
    const compoundCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Drug Screening",
        prompt: "Number of compounds to screen",
        value: "1000",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 && n <= 1000000 ? null : "Enter 1-1,000,000";
        },
    });
    if (!compoundCount)
        return;
    const target = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Drug Screening",
        prompt: "Target protein (PDB ID or name)",
        value: "ACE2",
        validateInput: (v) => (v.trim().length === 0 ? "Enter target" : null),
    });
    if (!target)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/pharma/screen", {
            compounds: Array(parseInt(compoundCount)).fill({
                id: "compound_1",
                molecular_weight: 300.0,
                logp: 2.5,
                hbd: 2,
                hba: 5,
                rotatable_bonds: 3,
            }),
            target_protein: target,
            binding_threshold_kcal: -7.0,
        });
        const panel = vscode.window.createWebviewPanel("absolutePharma", `A.B.S.O.L.U.T.E. Pharma Screen — ${target}`, vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = pharmaScreenHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Pharma screening failed: ${msg}`);
    }
}
async function computeProteinFold() {
    const seqLength = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Protein Folding",
        prompt: "Protein sequence length (amino acids)",
        value: "100",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 && n <= 10000 ? null : "Enter 1-10,000";
        },
    });
    if (!seqLength)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/pharma/fold", {
            sequence_length: parseInt(seqLength),
            qubits: parseInt(seqLength) * 10,
        });
        const panel = vscode.window.createWebviewPanel("absoluteFold", `A.B.S.O.L.U.T.E. Protein Fold — ${seqLength}aa`, vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = proteinFoldHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Protein folding failed: ${msg}`);
    }
}
async function computeVQE() {
    const qubits = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: VQE Electronic Structure",
        prompt: "Qubit count",
        value: "128",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter qubit count";
        },
    });
    if (!qubits)
        return;
    const molecule = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: VQE Electronic Structure",
        prompt: "Molecule name",
        value: "H2O",
        validateInput: (v) => (v.trim().length === 0 ? "Enter molecule" : null),
    });
    if (!molecule)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/pharma/vqe", {
            qubits: parseInt(qubits),
            molecule: molecule,
            optimizer: "gradient_descent",
        });
        const panel = vscode.window.createWebviewPanel("absoluteVQE", `A.B.S.O.L.U.T.E. VQE — ${molecule}`, vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = vqeHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`VQE computation failed: ${msg}`);
    }
}
// ─── Government Module Commands ───────────────────────────────────────────────
async function optimizeBudget() {
    const deptCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Budget Optimization",
        prompt: "Number of departments",
        value: "10",
        validateInput: (v) => {
            const n = parseInt(v);
            return n >= 2 && n <= 10000 ? null : "Enter 2-10,000";
        },
    });
    if (!deptCount)
        return;
    const totalBudget = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Budget Optimization",
        prompt: "Total budget (millions USD)",
        value: "1000",
        validateInput: (v) => {
            const n = parseFloat(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!totalBudget)
        return;
    const target = await vscode.window.showQuickPick(["balanced", "efficiency", "equity", "growth"], { title: "Optimization Target" });
    if (!target)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/government/budget", {
            departments: Array(parseInt(deptCount)).fill({
                department: "Ministry",
                current_allocation: 100.0,
                min_required: 50.0,
                priority_score: 7.0,
                efficiency_score: 6.0,
            }),
            total_budget: parseFloat(totalBudget),
            optimization_target: target,
        });
        const panel = vscode.window.createWebviewPanel("absoluteBudget", "A.B.S.O.L.U.T.E. Budget Optimization", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = budgetHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Budget optimization failed: ${msg}`);
    }
}
async function detectFraud() {
    const recordCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Fraud Detection",
        prompt: "Number of procurement records",
        value: "500",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!recordCount)
        return;
    const sensitivity = await vscode.window.showQuickPick(["low", "medium", "high"], { title: "Detection Sensitivity" });
    if (!sensitivity)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/government/audit", {
            records: Array(parseInt(recordCount)).fill({
                record_id: "proc_1",
                price: 100000,
                bidders: 3,
                award_time_days: 30,
                category: "infrastructure",
            }),
            sensitivity: sensitivity,
        });
        const panel = vscode.window.createWebviewPanel("absoluteAudit", "A.B.S.O.L.U.T.E. Fraud Detection", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = auditHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Fraud detection failed: ${msg}`);
    }
}
async function optimizeUrban() {
    const nodeCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Urban Planning",
        prompt: "Number of infrastructure nodes",
        value: "100",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!nodeCount)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/government/urban", {
            nodes: Array(parseInt(nodeCount)).fill({
                node_id: "node_1",
                node_type: "bridge",
                capacity: 1000,
                current_load: 800,
                condition: 0.7,
            }),
            population: 1000000,
            goals: ["safety", "efficiency"],
            budget: 500,
        });
        const panel = vscode.window.createWebviewPanel("absoluteUrbanPlan", "A.B.S.O.L.U.T.E. Urban Planning", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = urbanPlanHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Urban optimization failed: ${msg}`);
    }
}
async function dispatchEmergency() {
    const unitCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Emergency Dispatch",
        prompt: "Number of response units",
        value: "20",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!unitCount)
        return;
    const incidentCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Emergency Dispatch",
        prompt: "Number of incidents",
        value: "10",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!incidentCount)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/government/emergency", {
            units: Array(parseInt(unitCount)).fill({
                unit_id: "unit_1",
                unit_type: "ambulance",
                lat: 50.45,
                lon: 30.52,
                status: "available",
                response_time_min: 5,
            }),
            incidents: Array(parseInt(incidentCount)).fill({
                incident_id: "inc_1",
                incident_type: "medical",
                severity: 4,
                lat: 50.46,
                lon: 30.53,
                people_affected: 5,
            }),
        });
        const panel = vscode.window.createWebviewPanel("absoluteEmergency", "A.B.S.O.L.U.T.E. Emergency Dispatch", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = emergencyHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Emergency dispatch failed: ${msg}`);
    }
}
// ─── Defense Module Commands ──────────────────────────────────────────────────
async function detectThreats() {
    const eventCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Threat Detection",
        prompt: "Number of network events",
        value: "1000",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!eventCount)
        return;
    const depth = await vscode.window.showQuickPick(["quick", "standard", "deep"], { title: "Analysis Depth" });
    if (!depth)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/defense/threat", {
            events: Array(parseInt(eventCount)).fill({
                event_id: "evt_1",
                source_ip: "192.168.1.100",
                dest_port: 443,
                protocol: "TCP",
                bytes_transferred: 5000,
                duration_ms: 1000,
                packets_per_sec: 100,
                is_encrypted: true,
            }),
            analysis_depth: depth,
        });
        const panel = vscode.window.createWebviewPanel("absoluteThreat", "A.B.S.O.L.U.T.E. Threat Detection", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = threatHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Threat detection failed: ${msg}`);
    }
}
async function analyzeIntelligence() {
    const sourceCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Intelligence Analysis",
        prompt: "Number of intelligence sources",
        value: "50",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!sourceCount)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/defense/intel", {
            sources: Array(parseInt(sourceCount)).fill({
                source_id: "src_1",
                type: "signals",
                content: "intelligence_data",
                confidence: 0.8,
            }),
        });
        vscode.window.showInformationMessage(`Intelligence analysis complete. Patterns: ${result.result?.patterns_identified || 0}`);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Intelligence analysis failed: ${msg}`);
    }
}
async function assessCrypto() {
    const algoCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Crypto Assessment",
        prompt: "Number of algorithms to test",
        value: "10",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!algoCount)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/defense/crypto", {
            algorithms: Array(parseInt(algoCount)).fill({
                algorithm: "RSA",
                key_size: 2048,
            }),
        });
        vscode.window.showInformationMessage(`Crypto assessment complete. Risk: ${result.result?.overall_risk_score || "N/A"}`);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Crypto assessment failed: ${msg}`);
    }
}
// ─── Energy Grid Module Commands ──────────────────────────────────────────────
async function optimizeEnergyGrid() {
    const nodeCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Energy Grid Optimization",
        prompt: "Number of grid nodes",
        value: "100",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!nodeCount)
        return;
    const goal = await vscode.window.showQuickPick(["cost", "stability", "renewable", "balanced"], { title: "Optimization Goal" });
    if (!goal)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/energy/grid/optimize", {
            nodes: Array(parseInt(nodeCount)).fill({
                node_id: "node_1",
                node_type: "substation",
                current_load_mw: 50.0,
                capacity_mw: 100.0,
                renewable_pct: 30.0,
            }),
            optimization_goal: goal,
        });
        const panel = vscode.window.createWebviewPanel("absoluteEnergy", "A.B.S.O.L.U.T.E. Energy Grid Optimization", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = energyGridHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Energy grid optimization failed: ${msg}`);
    }
}
async function benchmarkEnergyGrid() {
    const iterations = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: Energy Grid Benchmark",
        prompt: "Number of iterations",
        value: "10",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!iterations)
        return;
    try {
        await apiRequest("POST", "/api/v1/energy/grid/benchmark", {
            iterations: parseInt(iterations),
            node_sizes: [10, 100, 1000],
        });
        vscode.window.showInformationMessage(`Energy grid benchmark complete.`);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`Energy grid benchmark failed: ${msg}`);
    }
}
// ─── UIT Module Commands ──────────────────────────────────────────────────────
async function synthesizeUIT() {
    const channelCount = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: UIT Synthesis",
        prompt: "Number of input/output channels",
        value: "8",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!channelCount)
        return;
    const transType = await vscode.window.showQuickPick(["linear", "nonlinear", "adaptive", "optimal"], { title: "Transformation Type" });
    if (!transType)
        return;
    try {
        const result = await apiRequest("POST", "/api/v1/uit/synthesize", {
            input_channels: parseInt(channelCount),
            output_channels: parseInt(channelCount),
            transformation_type: transType,
        });
        const panel = vscode.window.createWebviewPanel("absoluteUIT", "A.B.S.O.L.U.T.E. UIT Synthesis", vscode.ViewColumn.Two, { enableScripts: false });
        panel.webview.html = uitHtml(result.result);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`UIT synthesis failed: ${msg}`);
    }
}
async function benchmarkUIT() {
    const iterations = await vscode.window.showInputBox({
        title: "A.B.S.O.L.U.T.E.: UIT Benchmark",
        prompt: "Number of iterations",
        value: "10",
        validateInput: (v) => {
            const n = parseInt(v);
            return n > 0 ? null : "Enter positive number";
        },
    });
    if (!iterations)
        return;
    try {
        await apiRequest("POST", "/api/v1/uit/benchmark", {
            iterations: parseInt(iterations),
            channel_sizes: [4, 8, 16, 32],
        });
        vscode.window.showInformationMessage(`UIT benchmark complete.`);
    }
    catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        vscode.window.showErrorMessage(`UIT benchmark failed: ${msg}`);
    }
}
// ─── Status Bar ───────────────────────────────────────────────────────────────
let statusBarItem;
let statusBarTimer;
function createStatusBar(context) {
    statusBarItem = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
    statusBarItem.command = "absolute.setEngineMode";
    context.subscriptions.push(statusBarItem);
    updateStatusBar();
    const cfg = getConfig();
    if (cfg.showStatusBar) {
        statusBarItem.show();
        startStatusBarTimer(cfg.statusBarInterval);
    }
}
function startStatusBarTimer(intervalSeconds) {
    if (statusBarTimer) {
        clearInterval(statusBarTimer);
    }
    statusBarTimer = setInterval(updateStatusBar, intervalSeconds * 1000);
}
async function updateStatusBar() {
    const cfg = getConfig();
    if (!cfg.showStatusBar) {
        statusBarItem.hide();
        return;
    }
    statusBarItem.text = "$(loading~spin) ABSOLUTE";
    statusBarItem.tooltip = "A.B.S.O.L.U.T.E. — checking server…";
    const modeShort = engineModeLabel(cfg.engineMode);
    const modeDisplay = cfg.engineMode === "auto" ? "" : `|${modeShort}`;
    try {
        const health = await apiRequest("GET", "/health");
        const engineShort = health.engine === "rust_native"
            ? "Rust"
            : health.engine === "wasm_log_tensor"
                ? "WASM-LT"
                : health.engine === "wasm_unlimited_sovereign"
                    ? "WASM-US"
                    : health.engine === "asymptotic_crossover"
                        ? "Rust∞"
                        : health.engine;
        // Format: "⚡ ABSOLUTE [Rust]" or "⚡ ABSOLUTE [Rust|Rust]" when forced
        statusBarItem.text = `$(zap) ABSOLUTE [${engineShort}${modeDisplay}]`;
        statusBarItem.tooltip = [
            `A.B.S.O.L.U.T.E. — ${health.status}`,
            `Active engine : ${health.engine}`,
            `Mode override : ${cfg.engineMode === "auto" ? "auto (Poincaré)" : cfg.engineMode}`,
            `Computations  : ${health.total_computations.toLocaleString()}`,
            `Uptime        : ${Math.floor(health.uptime_seconds / 60)}m`,
            `Redis         : ${health.redis_connected ? "✓" : "✗"}`,
            `v${health.version}`,
            "",
            "Click to change engine mode",
        ].join("\n");
        statusBarItem.backgroundColor = undefined;
    }
    catch {
        statusBarItem.text = `$(warning) ABSOLUTE [offline${modeDisplay}]`;
        statusBarItem.tooltip = `A.B.S.O.L.U.T.E. server unreachable at ${cfg.apiUrl}`;
        statusBarItem.backgroundColor = new vscode.ThemeColor("statusBarItem.warningBackground");
    }
}
async function setEngineMode() {
    const cfg = getConfig();
    const items = [
        {
            label: "$(sync) Auto (Poincaré routing)",
            description: "auto",
            detail: "Engine selected automatically by qubit count via Poincaré disk geometry",
            picked: cfg.engineMode === "auto",
        },
        {
            label: "$(zap) Rust Native",
            description: "rust_native",
            detail: "363.6M ops/sec peak — forces Rust for N≤1023, WASM fallback for N>1023",
            picked: cfg.engineMode === "rust_native",
        },
        {
            label: "$(server-process) WASM SIMD128",
            description: "wasm",
            detail: "14.6M ops/sec peak — forces WASM log-scalar for any qubit count",
            picked: cfg.engineMode === "wasm",
        },
        {
            label: "$(terminal) Python Fallback",
            description: "python",
            detail: "Pure Python — slowest, but no Rust/WASM dependency",
            picked: cfg.engineMode === "python",
        },
    ];
    const selected = await vscode.window.showQuickPick(items, {
        title: "A.B.S.O.L.U.T.E. — Select Compute Engine",
        placeHolder: `Current: ${cfg.engineMode}`,
        matchOnDescription: true,
    });
    if (!selected || !selected.description) {
        return;
    }
    const newMode = selected.description;
    await vscode.workspace
        .getConfiguration("absolute")
        .update("engineMode", newMode, vscode.ConfigurationTarget.Global);
    updateStatusBar();
    vscode.window.showInformationMessage(`AQOE engine mode set to: ${newMode === "auto" ? "auto (Poincaré)" : newMode}`);
}
// ─── Webview HTML helpers ─────────────────────────────────────────────────────
function baseStyle() {
    return `
    <style>
      body { font-family: var(--vscode-font-family); font-size: 13px;
             color: var(--vscode-editor-foreground); padding: 16px; }
      h1 { font-size: 18px; margin-bottom: 12px; }
      h2 { font-size: 14px; color: var(--vscode-descriptionForeground); }
      table { border-collapse: collapse; width: 100%; margin-top: 12px; }
      th, td { text-align: left; padding: 6px 12px;
               border-bottom: 1px solid var(--vscode-panel-border); }
      th { font-weight: 600; color: var(--vscode-descriptionForeground); }
      .ok { color: #4ec9b0; }
      .warn { color: #ce9178; }
      .error { color: #f44747; }
      .badge { display: inline-block; padding: 2px 8px; border-radius: 4px;
               font-size: 11px; font-weight: 600; }
      .badge-ok { background: #1e3a2e; color: #4ec9b0; }
      .badge-warn { background: #3a2a1e; color: #ce9178; }
      .badge-error { background: #3a1e1e; color: #f44747; }
    </style>`;
}
function loadingHtml(message) {
    return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. Quantum Engine</h1>
    <p>$(loading~spin) ${message}</p>
  </body></html>`;
}
function errorHtml(title, message) {
    return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. — ${title}</h1>
    <p class="error">${escHtml(message)}</p>
    <p>Check that the API server is running and your license key is valid.</p>
  </body></html>`;
}
function healthHtml(h) {
    const statusClass = h.status === "healthy" ? "ok" : "warn";
    const rows = [
        ["Status", `<span class="${statusClass} badge badge-${statusClass}">${h.status}</span>`],
        ["Engine", h.engine],
        ["Version", h.version],
        ["Rust Native", h.rust_available ? '<span class="ok">✓ available</span>' : '<span class="warn">✗ unavailable</span>'],
        ["WASM Log-Tensor", h.wasm_available ? '<span class="ok">✓ available</span>' : '<span class="warn">✗ unavailable</span>'],
        ["Redis", h.redis_connected ? '<span class="ok">✓ connected</span>' : '<span class="warn">✗ in-memory fallback</span>'],
        ["Total Computations", h.total_computations.toLocaleString()],
        ["Uptime", `${Math.floor(h.uptime_seconds / 3600)}h ${Math.floor((h.uptime_seconds % 3600) / 60)}m`],
    ];
    const tableRows = rows
        .map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)
        .join("");
    return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. System Health</h1>
    <table>${tableRows}</table>
  </body></html>`;
}
function benchmarkHtml(benchmarks) {
    if (!benchmarks || benchmarks.length === 0) {
        return errorHtml("No benchmark data", "Server returned empty results.");
    }
    const rows = benchmarks
        .map((b) => `<tr>
      <td>${escHtml(b.engine)}</td>
      <td>${b.qubits.toLocaleString()}</td>
      <td>${b.ops_per_sec.toLocaleString()}</td>
      <td>${b.execution_time_ms.toFixed(3)} ms</td>
      <td><span class="badge badge-ok">${b.complexity}</span></td>
    </tr>`)
        .join("");
    return `<!DOCTYPE html><html><head>${baseStyle()}</head><body>
    <h1>A.B.S.O.L.U.T.E. Engine Benchmark</h1>
    <table>
      <thead><tr>
        <th>Engine</th><th>Qubits</th><th>Ops/sec</th><th>Latency</th><th>Complexity</th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table>
  </body></html>`;
}
function escHtml(s) {
    return s
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}
// ─── Activate / Deactivate ────────────────────────────────────────────────────
function activate(context) {
    // Register all commands
    const commands = [
        // Core commands
        ["absolute.computeSelection", computeAmplitudeForSelection],
        ["absolute.runBenchmark", runBenchmark],
        ["absolute.showHealth", showHealth],
        ["absolute.openDocs", openDocs],
        ["absolute.setApiUrl", setApiUrl],
        ["absolute.setLicenseKey", setLicenseKey],
        // Industrial modules (existing)
        ["absolute.computeLogistics", computeLogistics],
        ["absolute.computeFinance", computeFinance],
        // P0+P1+P2 Math Tools
        ["absolute.computePoincare", computePoincare],
        ["absolute.computeRicci", computeRicci],
        ["absolute.computeRiemann", computeRiemann],
        // Climate Module
        ["absolute.computeClimatePrediction", computeClimatePrediction],
        ["absolute.computeOceanTurbulence", computeOceanTurbulence],
        ["absolute.computeUrbanHeat", computeUrbanHeat],
        // Pharma Module
        ["absolute.computePharmaScreen", computePharmaScreen],
        ["absolute.computeProteinFold", computeProteinFold],
        ["absolute.computeVQE", computeVQE],
        // Government Module
        ["absolute.optimizeBudget", optimizeBudget],
        ["absolute.detectFraud", detectFraud],
        ["absolute.optimizeUrban", optimizeUrban],
        ["absolute.dispatchEmergency", dispatchEmergency],
        // Defense Module
        ["absolute.detectThreats", detectThreats],
        ["absolute.analyzeIntelligence", analyzeIntelligence],
        ["absolute.assessCrypto", assessCrypto],
        // Energy Grid Module
        ["absolute.optimizeEnergyGrid", optimizeEnergyGrid],
        ["absolute.benchmarkEnergyGrid", benchmarkEnergyGrid],
        // UIT Module
        ["absolute.synthesizeUIT", synthesizeUIT],
        ["absolute.benchmarkUIT", benchmarkUIT],
        // Engine Mode (Etap 3 v3.1.0)
        ["absolute.setEngineMode", setEngineMode],
    ];
    for (const [id, handler] of commands) {
        context.subscriptions.push(vscode.commands.registerCommand(id, handler));
    }
    // Status bar
    createStatusBar(context);
    // Refresh status bar when configuration changes
    context.subscriptions.push(vscode.workspace.onDidChangeConfiguration((e) => {
        if (e.affectsConfiguration("absolute")) {
            const cfg = getConfig();
            updateStatusBar();
            // Restart timer if interval changed
            if (e.affectsConfiguration("absolute.statusBarInterval")) {
                startStatusBarTimer(cfg.statusBarInterval);
            }
        }
    }));
    // Cleanup decorations when editor closes
    context.subscriptions.push(vscode.window.onDidChangeActiveTextEditor((editor) => {
        if (!editor) {
            return;
        }
        clearDecorations(editor);
    }));
}
// ─── Webview HTML Helpers ─────────────────────────────────────────────────────
function poincareHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Poincaré</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Poincaré Disk Geometric Regime</h1>
    <div class="metric"><span class="label">Qubits:</span> <span class="value">${result.qubits}</span></div>
    <div class="metric"><span class="label">Hyperbolic Radius:</span> <span class="value">${result.hyperbolic_radius.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Regime:</span> <span class="value">${result.regime}</span></div>
    <div class="metric"><span class="label">Engine:</span> <span class="value">${result.selected_engine}</span></div>
    <div class="metric"><span class="label">Formula:</span> <span class="value">${result.formula}</span></div>
    </body></html>`;
}
function ricciHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Ricci Flow</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Ricci Flow Energy Landscape Smoothing</h1>
    <div class="metric"><span class="label">Grid Size:</span> <span class="value">${result.grid_size.join('x')}</span></div>
    <div class="metric"><span class="label">Iterations:</span> <span class="value">${result.iterations}</span></div>
    <div class="metric"><span class="label">Convergence:</span> <span class="value ${result.convergence ? 'success' : ''}">${result.convergence ? '✓ YES' : '✗ NO'}</span></div>
    <div class="metric"><span class="label">Variance Reduction:</span> <span class="value">${result.variance_reduction.toFixed(2)}%</span></div>
    </body></html>`;
}
function riemannHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Riemann Gradient</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Riemann Sphere VQE Gradient</h1>
    <div class="metric"><span class="label">Epsilon:</span> <span class="value">${result.epsilon}</span></div>
    <div class="metric"><span class="label">Theta:</span> <span class="value">${result.theta}</span></div>
    <div class="metric"><span class="label">Gradient:</span> <span class="value">${result.gradient.toFixed(6)}</span></div>
    <div class="metric"><span class="label">Chart:</span> <span class="value">${result.chart}</span></div>
    <div class="metric"><span class="label">Continuity:</span> <span class="value">${result.continuity}</span></div>
    </body></html>`;
}
function climatePredictionHtml(result) {
    const risks = result.risk_assessments.map(r => `
    <div class="metric">
      <div><span class="label">Disaster:</span> <span class="value">${r.disaster_type}</span></div>
      <div><span class="label">Probability:</span> <span class="value">${(r.probability * 100).toFixed(2)}%</span></div>
      <div><span class="label">Risk Level:</span> <span class="value">${r.risk_level}</span></div>
    </div>`).join('');
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Climate</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Climate Disaster Prediction — ${result.region}</h1>
    <div class="metric"><span class="label">Horizon:</span> <span class="value">${result.horizon_hours}h</span></div>
    ${risks}
    <div class="metric"><span class="label">Sensors Processed:</span> <span class="value">${result.total_sensors_processed}</span></div>
    </body></html>`;
}
function oceanTurbulenceHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Ocean</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .warning{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Ocean Turbulence Analysis</h1>
    <div class="metric"><span class="label">Location:</span> <span class="value">${result.region.lat.toFixed(2)}, ${result.region.lon.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Spiral Deviation:</span> <span class="value">${result.spiral_deviation.toFixed(4)}</span></div>
    <div class="metric"><span class="label">Turbulence:</span> <span class="value">${result.turbulence_intensity.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Anomaly:</span> <span class="value ${result.anomaly_detected ? 'warning' : ''}">${result.anomaly_detected ? '⚠ DETECTED' : '✓ Normal'}</span></div>
    </body></html>`;
}
function urbanHeatHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Urban Heat</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Urban Heat Island — ${result.city_name}</h1>
    <div class="metric"><span class="label">Current Heat Index:</span> <span class="value">${result.current_heat_index.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Optimized Heat Index:</span> <span class="value">${result.optimized_heat_index.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Reduction:</span> <span class="value success">${result.heat_reduction_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Lives Impacted:</span> <span class="value">${result.lives_impacted}</span></div>
    </body></html>`;
}
function pharmaScreenHtml(result) {
    const hits = result.hits.slice(0, 10).map(h => `
    <tr><td>${h.id}</td><td>${h.binding_energy_kcal_mol.toFixed(2)}</td><td>${h.lipinski_compliant ? '✓' : '✗'}</td><td>${h.drug_likeness_score.toFixed(2)}</td></tr>`).join('');
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Pharma</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      table{width:100%;border-collapse:collapse;margin-top:10px}
      th,td{padding:4px 8px;text-align:left;border-bottom:1px solid #3c3c3c}
      th{color:#569cd6}
    </style></head><body>
    <h1>Drug Screening — ${result.status}</h1>
    <div class="metric"><span class="label">Compounds Screened:</span> <span class="value">${result.compounds_screened}</span></div>
    <div class="metric"><span class="label">Hit Rate:</span> <span class="value">${result.hit_rate_pct.toFixed(2)}%</span></div>
    <h2>Top Hits (showing ${Math.min(10, result.hits.length)})</h2>
    <table><tr><th>ID</th><th>Binding Energy</th><th>Lipinski</th><th>Drug Score</th></tr>${hits}</table>
    </body></html>`;
}
function proteinFoldHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Protein Fold</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Protein Folding</h1>
    <div class="metric"><span class="label">Sequence Length:</span> <span class="value">${result.sequence_length}aa</span></div>
    <div class="metric"><span class="label">Folding Energy:</span> <span class="value">${result.folding_energy.toFixed(2)}</span></div>
    <div class="metric"><span class="label">RMSD:</span> <span class="value">${result.rmsd_angstrom.toFixed(2)} Å</span></div>
    <div class="metric"><span class="label">Confidence:</span> <span class="value">${(result.confidence_score * 100).toFixed(2)}%</span></div>
    </body></html>`;
}
function vqeHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. VQE</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>VQE Electronic Structure</h1>
    <div class="metric"><span class="label">Energy Eigenvalue:</span> <span class="value">${result.energy_eigenvalue.toFixed(6)}</span></div>
    <div class="metric"><span class="label">Convergence:</span> <span class="value ${result.convergence ? 'success' : ''}">${result.convergence ? '✓ YES' : '✗ NO'}</span></div>
    <div class="metric"><span class="label">Fidelity:</span> <span class="value">${(result.fidelity * 100).toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Energy Gap:</span> <span class="value">${result.energy_gap.toFixed(6)}</span></div>
    </body></html>`;
}
function budgetHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Budget</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Budget Optimization</h1>
    <div class="metric"><span class="label">Departments:</span> <span class="value">${result.departments_count}</span></div>
    <div class="metric"><span class="label">Efficiency Gain:</span> <span class="value success">${result.budget_efficiency_gain_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Waste Reduction:</span> <span class="value success">${result.waste_reduction_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Equity Index:</span> <span class="value">${result.equity_index.toFixed(2)}</span></div>
    </body></html>`;
}
function auditHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Audit</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .warning{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Fraud Detection</h1>
    <div class="metric"><span class="label">Records Analyzed:</span> <span class="value">${result.records_analyzed}</span></div>
    <div class="metric"><span class="label">Flagged:</span> <span class="value warning">${result.flagged_count}</span></div>
    <div class="metric"><span class="label">Total Flagged Value:</span> <span class="value">$${result.total_flagged_value.toLocaleString()}</span></div>
    <div class="metric"><span class="label">Corruption Risk:</span> <span class="value">${result.corruption_risk_index.toFixed(2)}</span></div>
    </body></html>`;
}
function urbanPlanHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Urban Plan</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
    </style></head><body>
    <h1>Urban Infrastructure Planning</h1>
    <div class="metric"><span class="label">Nodes Analyzed:</span> <span class="value">${result.nodes_analyzed}</span></div>
    <div class="metric"><span class="label">Overloaded:</span> <span class="value">${result.overloaded_nodes}</span></div>
    </body></html>`;
}
function emergencyHtml(result) {
    const dispatch = result.dispatch_plan.slice(0, 10).map(d => `
    <tr><td>${d.incident_id}</td><td>${d.incident_type}</td><td>${d.assigned_unit}</td><td>${d.est_response_time_min.toFixed(1)} min</td><td>${d.priority}</td></tr>`).join('');
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Emergency</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      table{width:100%;border-collapse:collapse;margin-top:10px}
      th,td{padding:4px 8px;text-align:left;border-bottom:1px solid #3c3c3c}
      th{color:#569cd6}
    </style></head><body>
    <h1>Emergency Dispatch Plan</h1>
    <div class="metric"><span class="label">Units:</span> <span class="value">${result.units_count}</span></div>
    <div class="metric"><span class="label">Incidents:</span> <span class="value">${result.incidents_count}</span></div>
    <div class="metric"><span class="label">Avg Response:</span> <span class="value">${result.avg_response_time_min.toFixed(1)} min</span></div>
    <h2>Dispatch Plan (showing ${Math.min(10, result.dispatch_plan.length)})</h2>
    <table><tr><th>Incident</th><th>Type</th><th>Unit</th><th>Response Time</th><th>Priority</th></tr>${dispatch}</table>
    </body></html>`;
}
function threatHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Threats</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .danger{color:#f44747;font-weight:bold}
    </style></head><body>
    <h1>Threat Detection</h1>
    <div class="metric"><span class="label">Events Analyzed:</span> <span class="value">${result.events_analyzed}</span></div>
    <div class="metric"><span class="label">Threats Detected:</span> <span class="value danger">${result.threats_detected}</span></div>
    <div class="metric"><span class="label">Threat Level:</span> <span class="value">${result.threat_level}</span></div>
    <div class="metric"><span class="label">Detection Confidence:</span> <span class="value">${result.detection_confidence_pct.toFixed(2)}%</span></div>
    </body></html>`;
}
function energyGridHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. Energy Grid</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Energy Grid Optimization</h1>
    <div class="metric"><span class="label">Nodes Optimized:</span> <span class="value">${result.nodes_optimized}</span></div>
    <div class="metric"><span class="label">Load Balance:</span> <span class="value">${result.load_balance_score.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Renewable Integration:</span> <span class="value success">${result.renewable_integration_pct.toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Cost Savings:</span> <span class="value">$${result.cost_savings_usd.toFixed(2)}</span></div>
    <div class="metric"><span class="label">Grid Stability:</span> <span class="value">${result.grid_stability_index.toFixed(2)}</span></div>
    </body></html>`;
}
function uitHtml(result) {
    return `
    <!DOCTYPE html><html><head><title>A.B.S.O.L.U.T.E. UIT</title>
    <style>
      body{font-family:monospace;padding:20px;background:#1e1e1e;color:#d4d4d4}
      h1{color:#569cd6;font-size:18px}
      .metric{background:#2d2d2d;padding:8px 12px;margin:4px 0;border-left:3px solid #569cd6}
      .label{color:#9cdcfe}
      .value{color:#ce9178;font-weight:bold}
      .success{color:#4ec9b0}
    </style></head><body>
    <h1>Universal Inverse Transducer</h1>
    <div class="metric"><span class="label">Input Channels:</span> <span class="value">${result.input_channels}</span></div>
    <div class="metric"><span class="label">Output Channels:</span> <span class="value">${result.output_channels}</span></div>
    <div class="metric"><span class="label">Efficiency:</span> <span class="value success">${(result.efficiency_score * 100).toFixed(2)}%</span></div>
    <div class="metric"><span class="label">Inverse Error:</span> <span class="value">${result.inverse_error.toExponential(2)}</span></div>
    </body></html>`;
}
function deactivate() {
    if (statusBarTimer) {
        clearInterval(statusBarTimer);
    }
}
//# sourceMappingURL=extension.js.map