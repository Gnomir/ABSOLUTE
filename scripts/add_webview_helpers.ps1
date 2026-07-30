# Script to add webview HTML helpers to extension.ts

$filePath = "e:\A.B.S.O.L.U.T.E\vscode-extension\src\extension.ts"
$lines = Get-Content $filePath

# Find line 1668 (0-indexed = 1667)
$insertLine = 1667

if ($insertLine -lt 0 -or $insertLine -ge $lines.Count) {
    Write-Host "ERROR: Invalid line number!" -ForegroundColor Red
    exit 1
}

# All webview HTML helper functions
$htmlHelpers = @'

// ─── Webview HTML Helpers for Industrial Modules ──────────────────────────────

function pharmaScreenHtml(result: PharmaScreenResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
table { border-collapse: collapse; width: 100%; margin-top: 20px; }
th, td { border: 1px solid #3c3c3c; padding: 8px; text-align: left; }
th { background: #2d2d30; color: #4ec9b0; } tr:hover { background: #2a2d2e; }
</style></head><body>
<h1>🔬 A.B.S.O.L.U.T.E. Pharma Screening</h1>
<p><b>Engine:</b> ${result.quantum_engine}</p>
<p><b>Compounds Screened:</b> ${result.compounds_screened.toLocaleString()}</p>
<p><b>Hits Found:</b> ${result.hits.length} (${result.hit_rate_pct.toFixed(2)}%)</p>
<p><b>Best Binding Energy:</b> ${result.best_binding_energy.toFixed(4)} kcal/mol</p>
<p><b>Qubits Used:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
<h2>Top Hits</h2>
<table><tr><th>ID</th><th>Binding Energy</th><th>Lipinski</th><th>Score</th></tr>
${result.hits.slice(0, 10).map(h => `<tr><td>${h.id}</td><td>${h.binding_energy_kcal_mol.toFixed(4)}</td><td>${h.lipinski_compliant ? '✅' : '❌'}</td><td>${h.drug_likeness_score.toFixed(4)}</td></tr>`).join('')}
</table></body></html>`;
}

function proteinFoldHtml(result: ProteinFoldResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>🧬 A.B.S.O.L.U.T.E. Protein Folding</h1>
<p><b>Sequence Length:</b> ${result.sequence_length} amino acids</p>
<p><b>Folding Energy:</b> ${result.folding_energy.toFixed(4)}</p>
<p><b>RMSD:</b> ${result.rmsd_angstrom.toFixed(3)} Å</p>
<p><b>Confidence:</b> ${(result.confidence_score * 100).toFixed(2)}%</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function vqeHtml(result: VQEResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>⚛️ A.B.S.O.L.U.T.E. VQE Electronic Structure</h1>
<p><b>Energy Eigenvalue:</b> ${result.energy_eigenvalue.toFixed(8)}</p>
<p><b>Iterations:</b> ${result.iterations}</p>
<p><b>Converged:</b> ${result.convergence ? '✅ Yes' : '❌ No'}</p>
<p><b>Energy Gap:</b> ${result.energy_gap.toFixed(6)}</p>
<p><b>Fidelity:</b> ${(result.fidelity * 100).toFixed(2)}%</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function budgetHtml(result: BudgetResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
table { border-collapse: collapse; width: 100%; margin-top: 20px; }
th, td { border: 1px solid #3c3c3c; padding: 8px; text-align: left; }
th { background: #2d2d30; color: #4ec9b0; } tr:hover { background: #2a2d2e; }
</style></head><body>
<h1>🏛️ A.B.S.O.L.U.T.E. Budget Optimization</h1>
<p><b>Departments:</b> ${result.departments_count}</p>
<p><b>Total Budget:</b> $${result.total_budget.toLocaleString()}M</p>
<p><b>Optimization Score:</b> ${result.optimization_score.toFixed(2)}%</p>
<p><b>Efficiency Gain:</b> +${result.budget_efficiency_gain_pct.toFixed(2)}%</p>
<p><b>Equity Index:</b> ${result.equity_index.toFixed(4)}</p>
<p><b>Waste Reduction:</b> -${result.waste_reduction_pct.toFixed(2)}%</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function auditHtml(result: AuditResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>🔍 A.B.S.O.L.U.T.E. Fraud Detection</h1>
<p><b>Records Analyzed:</b> ${result.records_analyzed.toLocaleString()}</p>
<p><b>Flagged:</b> ${result.flagged_count} (${((result.flagged_count / result.records_analyzed) * 100).toFixed(2)}%)</p>
<p><b>Total Flagged Value:</b> $${result.total_flagged_value.toLocaleString()}</p>
<p><b>Corruption Risk Index:</b> ${(result.corruption_risk_index * 100).toFixed(2)}%</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function urbanPlanHtml(result: UrbanResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>🏗️ A.B.S.O.L.U.T.E. Urban Planning</h1>
<p><b>Nodes Analyzed:</b> ${result.nodes_analyzed}</p>
<p><b>Overloaded:</b> ${result.overloaded_nodes}</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function emergencyHtml(result: EmergencyResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
table { border-collapse: collapse; width: 100%; margin-top: 20px; }
th, td { border: 1px solid #3c3c3c; padding: 8px; text-align: left; }
th { background: #2d2d30; color: #4ec9b0; } tr:hover { background: #2a2d2e; }
</style></head><body>
<h1>🚨 A.B.S.O.L.U.T.E. Emergency Dispatch</h1>
<p><b>Units:</b> ${result.units_count} | <b>Incidents:</b> ${result.incidents_count}</p>
<p><b>Efficiency Score:</b> ${result.response_efficiency_score.toFixed(2)}%</p>
<p><b>Avg Response Time:</b> ${result.avg_response_time_min.toFixed(1)} min</p>
<p><b>Critical Incidents:</b> ${result.critical_incidents}</p>
<p><b>Unassigned:</b> ${result.unassigned_incidents.length}</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
<h2>Dispatch Plan</h2>
<table><tr><th>Incident</th><th>Type</th><th>Severity</th><th>Unit</th><th>Distance</th><th>Response Time</th><th>Priority</th></tr>
${result.dispatch_plan.slice(0, 10).map(d => `<tr><td>${d.incident_id}</td><td>${d.incident_type}</td><td>${d.severity}</td><td>${d.assigned_unit}</td><td>${d.distance_km.toFixed(1)} km</td><td>${d.est_response_time_min.toFixed(1)} min</td><td>${d.priority}</td></tr>`).join('')}
</table></body></html>`;
}

function threatHtml(result: ThreatResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
table { border-collapse: collapse; width: 100%; margin-top: 20px; }
th, td { border: 1px solid #3c3c3c; padding: 8px; text-align: left; }
th { background: #2d2d30; color: #4ec9b0; } tr:hover { background: #2a2d2e; }
</style></head><body>
<h1>🛡️ A.B.S.O.L.U.T.E. Threat Detection</h1>
<p><b>Events Analyzed:</b> ${result.events_analyzed.toLocaleString()}</p>
<p><b>Threats Detected:</b> ${result.threats_detected}</p>
<p><b>Threat Level:</b> ${result.threat_level}</p>
<p><b>Confidence:</b> ${result.detection_confidence_pct.toFixed(2)}%</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function energyGridHtml(result: EnergyGridResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>⚡ A.B.S.O.L.U.T.E. Energy Grid Optimization</h1>
<p><b>Nodes Optimized:</b> ${result.nodes_optimized}</p>
<p><b>Load Balance Score:</b> ${result.load_balance_score.toFixed(2)}%</p>
<p><b>Renewable Integration:</b> ${result.renewable_integration_pct.toFixed(2)}%</p>
<p><b>Cost Savings:</b> $${result.cost_savings_usd.toLocaleString()}</p>
<p><b>Peak Reduction:</b> -${result.peak_reduction_pct.toFixed(2)}%</p>
<p><b>Grid Stability:</b> ${result.grid_stability_index.toFixed(4)}</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

function uitHtml(result: UITResult): string {
  return `<!DOCTYPE html><html><head><style>
body { font-family: system-ui; padding: 20px; background: #1e1e1e; color: #d4d4d4; }
h1 { color: #4ec9b0; } p { margin: 8px 0; } b { color: #569cd6; }
</style></head><body>
<h1>🔧 A.B.S.O.L.U.T.E. UIT Synthesis</h1>
<p><b>Input Channels:</b> ${result.input_channels}</p>
<p><b>Output Channels:</b> ${result.output_channels}</p>
<p><b>Efficiency Score:</b> ${(result.efficiency_score * 100).toFixed(2)}%</p>
<p><b>Inverse Error:</b> ${result.inverse_error.toExponential(4)}</p>
<p><b>Transduction Gain:</b> ${result.transduction_gain.toFixed(4)}</p>
<p><b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}

'@

# Insert the code at line 1667
$newLines = @()
$newLines += $lines[0..($insertLine-1)]
$newLines += $htmlHelpers -split "`n"
$newLines += $lines[$insertLine..($lines.Count-1)]

# Write back
Set-Content -Path $filePath -Value $newLines -NoNewline

Write-Host "✅ Successfully added 11 webview HTML helpers!" -ForegroundColor Green
Write-Host "📝 File: $filePath" -ForegroundColor Cyan
Write-Host "📊 Lines added: $(($htmlHelpers -split "`n").Count)" -ForegroundColor Yellow
