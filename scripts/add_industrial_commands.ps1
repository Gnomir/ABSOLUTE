# Script to add all missing industrial commands to extension.ts

$filePath = "d:\A.B.S.O.L.U.T.E\vscode-extension\src\extension.ts"
$content = Get-Content $filePath -Raw

# Find the line before "// ─── Status Bar"
$insertPoint = $content.IndexOf("// ─── Status Bar ───────────────────────────────────────────────────────────────")

if ($insertPoint -eq -1) {
    Write-Host "ERROR: Cannot find insertion point!" -ForegroundColor Red
    exit 1
}

# All 14 command functions
$commandsCode = @'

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
  if (!compoundCount) return;

  const target = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Drug Screening",
    prompt: "Target protein (PDB ID or name)",
    value: "ACE2",
    validateInput: (v) => (v.trim().length === 0 ? "Enter target" : null),
  });
  if (!target) return;

  try {
    const result = await apiRequest<{ result: PharmaScreenResult }>(
      "POST",
      "/api/v1/pharma/screen",
      {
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
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absolutePharma",
      `A.B.S.O.L.U.T.E. Pharma Screen — ${target}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = pharmaScreenHtml(result.result);
  } catch (err: unknown) {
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
  if (!seqLength) return;

  try {
    const result = await apiRequest<{ result: ProteinFoldResult }>(
      "POST",
      "/api/v1/pharma/fold",
      {
        sequence_length: parseInt(seqLength),
        qubits: parseInt(seqLength) * 10,
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteFold",
      `A.B.S.O.L.U.T.E. Protein Fold — ${seqLength}aa`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = proteinFoldHtml(result.result);
  } catch (err: unknown) {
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
  if (!qubits) return;

  const molecule = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: VQE Electronic Structure",
    prompt: "Molecule name",
    value: "H2O",
    validateInput: (v) => (v.trim().length === 0 ? "Enter molecule" : null),
  });
  if (!molecule) return;

  try {
    const result = await apiRequest<{ result: VQEResult }>(
      "POST",
      "/api/v1/pharma/vqe",
      {
        qubits: parseInt(qubits),
        molecule: molecule,
        optimizer: "gradient_descent",
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteVQE",
      `A.B.S.O.L.U.T.E. VQE — ${molecule}`,
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = vqeHtml(result.result);
  } catch (err: unknown) {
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
  if (!deptCount) return;

  const totalBudget = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Budget Optimization",
    prompt: "Total budget (millions USD)",
    value: "1000",
    validateInput: (v) => {
      const n = parseFloat(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!totalBudget) return;

  const target = await vscode.window.showQuickPick(
    ["balanced", "efficiency", "equity", "growth"],
    { title: "Optimization Target" }
  );
  if (!target) return;

  try {
    const result = await apiRequest<{ result: BudgetResult }>(
      "POST",
      "/api/v1/government/budget",
      {
        departments: Array(parseInt(deptCount)).fill({
          department: "Ministry",
          current_allocation: 100.0,
          min_required: 50.0,
          priority_score: 7.0,
          efficiency_score: 6.0,
        }),
        total_budget: parseFloat(totalBudget),
        optimization_target: target,
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteBudget",
      "A.B.S.O.L.U.T.E. Budget Optimization",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = budgetHtml(result.result);
  } catch (err: unknown) {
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
  if (!recordCount) return;

  const sensitivity = await vscode.window.showQuickPick(
    ["low", "medium", "high"],
    { title: "Detection Sensitivity" }
  );
  if (!sensitivity) return;

  try {
    const result = await apiRequest<{ result: AuditResult }>(
      "POST",
      "/api/v1/government/audit",
      {
        records: Array(parseInt(recordCount)).fill({
          record_id: "proc_1",
          price: 100000,
          bidders: 3,
          award_time_days: 30,
          category: "infrastructure",
        }),
        sensitivity: sensitivity,
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteAudit",
      "A.B.S.O.L.U.T.E. Fraud Detection",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = auditHtml(result.result);
  } catch (err: unknown) {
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
  if (!nodeCount) return;

  try {
    const result = await apiRequest<{ result: UrbanResult }>(
      "POST",
      "/api/v1/government/urban",
      {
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
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteUrban",
      "A.B.S.O.L.U.T.E. Urban Planning",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = urbanPlanHtml(result.result);
  } catch (err: unknown) {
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
  if (!unitCount) return;

  const incidentCount = await vscode.window.showInputBox({
    title: "A.B.S.O.L.U.T.E.: Emergency Dispatch",
    prompt: "Number of incidents",
    value: "10",
    validateInput: (v) => {
      const n = parseInt(v);
      return n > 0 ? null : "Enter positive number";
    },
  });
  if (!incidentCount) return;

  try {
    const result = await apiRequest<{ result: EmergencyResult }>(
      "POST",
      "/api/v1/government/emergency",
      {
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
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteEmergency",
      "A.B.S.O.L.U.T.E. Emergency Dispatch",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = emergencyHtml(result.result);
  } catch (err: unknown) {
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
  if (!eventCount) return;

  const depth = await vscode.window.showQuickPick(
    ["quick", "standard", "deep"],
    { title: "Analysis Depth" }
  );
  if (!depth) return;

  try {
    const result = await apiRequest<{ result: ThreatResult }>(
      "POST",
      "/api/v1/defense/threat",
      {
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
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteThreat",
      "A.B.S.O.L.U.T.E. Threat Detection",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = threatHtml(result.result);
  } catch (err: unknown) {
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
  if (!sourceCount) return;

  try {
    const result = await apiRequest<{ result: any }>(
      "POST",
      "/api/v1/defense/intel",
      {
        sources: Array(parseInt(sourceCount)).fill({
          source_id: "src_1",
          type: "signals",
          content: "intelligence_data",
          confidence: 0.8,
        }),
      }
    );

    vscode.window.showInformationMessage(
      `Intelligence analysis complete. Patterns identified: ${result.result.patterns_identified || 0}`
    );
  } catch (err: unknown) {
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
  if (!algoCount) return;

  try {
    const result = await apiRequest<{ result: any }>(
      "POST",
      "/api/v1/defense/crypto",
      {
        algorithms: Array(parseInt(algoCount)).fill({
          algorithm: "RSA",
          key_size: 2048,
        }),
      }
    );

    vscode.window.showInformationMessage(
      `Crypto assessment complete. Risk score: ${result.result.overall_risk_score || "N/A"}`
    );
  } catch (err: unknown) {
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
  if (!nodeCount) return;

  const goal = await vscode.window.showQuickPick(
    ["cost", "stability", "renewable", "balanced"],
    { title: "Optimization Goal" }
  );
  if (!goal) return;

  try {
    const result = await apiRequest<{ result: EnergyGridResult }>(
      "POST",
      "/api/v1/energy/grid/optimize",
      {
        nodes: Array(parseInt(nodeCount)).fill({
          node_id: "node_1",
          node_type: "substation",
          current_load_mw: 50.0,
          capacity_mw: 100.0,
          renewable_pct: 30.0,
        }),
        optimization_goal: goal,
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteEnergy",
      "A.B.S.O.L.U.T.E. Energy Grid Optimization",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = energyGridHtml(result.result);
  } catch (err: unknown) {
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
  if (!iterations) return;

  try {
    const result = await apiRequest<{ result: any }>(
      "POST",
      "/api/v1/energy/grid/benchmark",
      {
        iterations: parseInt(iterations),
        node_sizes: [10, 100, 1000],
      }
    );

    vscode.window.showInformationMessage(
      `Energy grid benchmark complete. Results available in dashboard.`
    );
  } catch (err: unknown) {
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
  if (!channelCount) return;

  const transType = await vscode.window.showQuickPick(
    ["linear", "nonlinear", "adaptive", "optimal"],
    { title: "Transformation Type" }
  );
  if (!transType) return;

  try {
    const result = await apiRequest<{ result: UITResult }>(
      "POST",
      "/api/v1/uit/synthesize",
      {
        input_channels: parseInt(channelCount),
        output_channels: parseInt(channelCount),
        transformation_type: transType,
      }
    );

    const panel = vscode.window.createWebviewPanel(
      "absoluteUIT",
      "A.B.S.O.L.U.T.E. UIT Synthesis",
      vscode.ViewColumn.Two,
      { enableScripts: false }
    );

    panel.webview.html = uitHtml(result.result);
  } catch (err: unknown) {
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
  if (!iterations) return;

  try {
    const result = await apiRequest<{ result: any }>(
      "POST",
      "/api/v1/uit/benchmark",
      {
        iterations: parseInt(iterations),
        channel_sizes: [4, 8, 16, 32],
      }
    );

    vscode.window.showInformationMessage(
      `UIT benchmark complete. Results available in dashboard.`
    );
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    vscode.window.showErrorMessage(`UIT benchmark failed: ${msg}`);
  }
}

'@

# Insert the code
$newContent = $content.Insert($insertPoint, $commandsCode)

# Write back
Set-Content -Path $filePath -Value $newContent -NoNewline

Write-Host "✅ Successfully added 14 industrial module commands!" -ForegroundColor Green
Write-Host "📝 File: $filePath" -ForegroundColor Cyan
Write-Host "📊 Lines added: $($commandsCode -split "`n" | Measure-Object | Select-Object -ExpandProperty Count)" -ForegroundColor Yellow
