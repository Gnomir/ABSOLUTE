"use strict";
/**
 * A.B.S.O.L.U.T.E. - New Industrial Module Commands
 * Pharma, Government, Defense, Energy Grid, UIT
 */
Object.defineProperty(exports, "__esModule", { value: true });
exports.pharmaScreenHtml = pharmaScreenHtml;
exports.proteinFoldHtml = proteinFoldHtml;
exports.vqeHtml = vqeHtml;
exports.budgetHtml = budgetHtml;
exports.auditHtml = auditHtml;
exports.urbanPlanHtml = urbanPlanHtml;
exports.emergencyHtml = emergencyHtml;
exports.threatHtml = threatHtml;
exports.energyGridHtml = energyGridHtml;
exports.uitHtml = uitHtml;
// Helper to make API requests
function apiRequest(method, path, body) {
    // This will be replaced with actual implementation from extension.ts
    throw new Error("Not implemented - use extension.ts apiRequest");
}
// Webview HTML helpers
function pharmaScreenHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🔬 A.B.S.O.L.U.T.E. Pharma Screening</h1>
<p><b>Engine:</b> ${result.quantum_engine}</p>
<p><b>Compounds Screened:</b> ${result.compounds_screened.toLocaleString()}</p>
<p><b>Hits Found:</b> ${result.hits.length} (${result.hit_rate_pct.toFixed(2)}%)</p>
<p><b>Best Binding Energy:</b> ${result.best_binding_energy.toFixed(4)} kcal/mol</p>
<p><b>Engine:</b> ${result.quantum_engine} | <b>Qubits:</b> ${result.qubits_used.toLocaleString()}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function proteinFoldHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🧬 A.B.S.O.L.U.T.E. Protein Folding</h1>
<p><b>Sequence Length:</b> ${result.sequence_length} amino acids</p>
<p><b>Folding Energy:</b> ${result.folding_energy.toFixed(4)}</p>
<p><b>RMSD:</b> ${result.rmsd_angstrom.toFixed(3)} Å</p>
<p><b>Confidence:</b> ${(result.confidence_score * 100).toFixed(2)}%</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function vqeHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>⚛️ A.B.S.O.L.U.T.E. VQE Electronic Structure</h1>
<p><b>Energy Eigenvalue:</b> ${result.energy_eigenvalue.toFixed(8)}</p>
<p><b>Iterations:</b> ${result.iterations}</p>
<p><b>Converged:</b> ${result.convergence ? "✅ Yes" : "❌ No"}</p>
<p><b>Energy Gap:</b> ${result.energy_gap.toFixed(6)}</p>
<p><b>Fidelity:</b> ${(result.fidelity * 100).toFixed(2)}%</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function budgetHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🏛️ A.B.S.O.L.U.T.E. Budget Optimization</h1>
<p><b>Departments:</b> ${result.departments_count}</p>
<p><b>Total Budget:</b> $${result.total_budget.toLocaleString()}M</p>
<p><b>Optimization Score:</b> ${result.optimization_score.toFixed(2)}%</p>
<p><b>Efficiency Gain:</b> +${result.budget_efficiency_gain_pct.toFixed(2)}%</p>
<p><b>Equity Index:</b> ${result.equity_index.toFixed(4)}</p>
<p><b>Waste Reduction:</b> -${result.waste_reduction_pct.toFixed(2)}%</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function auditHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🔍 A.B.S.O.L.U.T.E. Fraud Detection</h1>
<p><b>Records Analyzed:</b> ${result.records_analyzed.toLocaleString()}</p>
<p><b>Flagged:</b> ${result.flagged_count} (${((result.flagged_count / result.records_analyzed) * 100).toFixed(2)}%)</p>
<p><b>Total Flagged Value:</b> $${result.total_flagged_value.toLocaleString()}</p>
<p><b>Corruption Risk Index:</b> ${(result.corruption_risk_index * 100).toFixed(2)}%</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function urbanPlanHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🏗️ A.B.S.O.L.U.T.E. Urban Planning</h1>
<p><b>Nodes Analyzed:</b> ${result.nodes_analyzed}</p>
<p><b>Overloaded:</b> ${result.overloaded_nodes}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function emergencyHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🚨 A.B.S.O.L.U.T.E. Emergency Dispatch</h1>
<p><b>Units:</b> ${result.units_count} | <b>Incidents:</b> ${result.incidents_count}</p>
<p><b>Efficiency Score:</b> ${result.response_efficiency_score.toFixed(2)}%</p>
<p><b>Avg Response Time:</b> ${result.avg_response_time_min.toFixed(1)} min</p>
<p><b>Critical Incidents:</b> ${result.critical_incidents}</p>
<p><b>Unassigned:</b> ${result.unassigned_incidents.length}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function threatHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🛡️ A.B.S.O.L.U.T.E. Threat Detection</h1>
<p><b>Events Analyzed:</b> ${result.events_analyzed.toLocaleString()}</p>
<p><b>Threats Detected:</b> ${result.threats_detected}</p>
<p><b>Threat Level:</b> ${result.threat_level}</p>
<p><b>Confidence:</b> ${result.detection_confidence_pct.toFixed(2)}%</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function energyGridHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>⚡ A.B.S.O.L.U.T.E. Energy Grid Optimization</h1>
<p><b>Nodes Optimized:</b> ${result.nodes_optimized}</p>
<p><b>Load Balance Score:</b> ${result.load_balance_score.toFixed(2)}%</p>
<p><b>Renewable Integration:</b> ${result.renewable_integration_pct.toFixed(2)}%</p>
<p><b>Cost Savings:</b> $${result.cost_savings_usd.toLocaleString()}</p>
<p><b>Peak Reduction:</b> -${result.peak_reduction_pct.toFixed(2)}%</p>
<p><b>Grid Stability:</b> ${result.grid_stability_index.toFixed(4)}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
function uitHtml(result) {
    return `<!DOCTYPE html>
<html><body>
<h1>🔧 A.B.S.O.L.U.T.E. UIT Synthesis</h1>
<p><b>Input Channels:</b> ${result.input_channels}</p>
<p><b>Output Channels:</b> ${result.output_channels}</p>
<p><b>Efficiency Score:</b> ${(result.efficiency_score * 100).toFixed(2)}%</p>
<p><b>Inverse Error:</b> ${result.inverse_error.toExponential(4)}</p>
<p><b>Transduction Gain:</b> ${result.transduction_gain.toFixed(4)}</p>
<p><b>Time:</b> ${result.computation_time_ms.toFixed(2)} ms</p>
</body></html>`;
}
//# sourceMappingURL=industrial-commands.js.map