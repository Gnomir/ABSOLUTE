# AQOE Excel Add-in

Office.js add-in that brings AQOE quantum optimization functions directly into Excel cells.

## Functions

| Formula | Description | Returns |
|---------|-------------|---------|
| `=AQOE.COMPUTE(qubits)` | O(1) quantum amplitude | Probability 0–1 |
| `=AQOE.SCREEN(smiles, target)` | Virtual drug screening | IC50 (nM) |
| `=AQOE.QED(smiles)` | Drug-likeness score | QED 0–1 |
| `=AQOE.ADMET(smiles, property)` | ADMET prediction | Property value |
| `=AQOE.IC50(smiles, target)` | IC50 shorthand | IC50 (nM) |
| `=AQOE.HEALTH()` | API health check | "ok" / error |

## Requirements

- Microsoft Excel 2016+ (Windows or Mac) or Excel on the web
- AQOE API server running and reachable (see [LAB_INTEGRATION_GUIDE.md](../docs/LAB_INTEGRATION_GUIDE.md))
- A static file server for the add-in assets (e.g. `npx serve` or nginx)

## Sideloading (Development)

### Step 1 — Serve the add-in files

```bash
cd aqoe-excel
npx serve -l 3000 --cors
```

Or use any HTTPS-capable static server — Excel on the web requires HTTPS.

### Step 2 — Sideload in Excel (Windows)

1. Copy `manifest.xml` to the shared folder you've configured in Excel:  
   **File → Options → Trust Center → Trust Center Settings → Trusted Add-in Catalogs**  
   Add a network share path, e.g. `\\localhost\aqoe-excel-catalog\`
2. Copy `manifest.xml` into that folder.
3. In Excel: **Insert → Get Add-ins → Shared Folder** → select **AQOE Quantum** → **Add**.

### Step 2 (alternative) — Sideload via Office Add-ins Developer Tools

```bash
npm install -g office-addin-debugging
office-addin-debugging start manifest.xml desktop
```

### Step 3 — Configure API connection

1. Click **AQOE Settings** in the Home ribbon.
2. Enter your **API Base URL** (e.g. `http://localhost:8000`).
3. Enter your **API Key** (`aqoe_live_...` or a license key).
4. Click **Save Settings**, then **Test Connection** to verify.

## Production Deployment

For production, host the add-in on an HTTPS server and update all `localhost:3000` URLs in `manifest.xml` to your domain, e.g.:

```xml
<bt:Url id="TaskpaneUrl" DefaultValue="https://excel.your-aqoe.com/taskpane/taskpane.html"/>
<bt:Url id="CustomFunctionsScript" DefaultValue="https://excel.your-aqoe.com/functions/functions.js"/>
```

## File Structure

```
aqoe-excel/
├── manifest.xml                  # Office Add-in manifest
├── functions/
│   ├── functions.html            # Custom Functions runtime loader
│   ├── functions.js              # Custom Function implementations
│   └── functions.json            # Function metadata (IntelliSense)
├── taskpane/
│   ├── taskpane.html             # Settings panel HTML
│   ├── taskpane.css              # Settings panel styles
│   └── taskpane.js               # Settings panel logic
└── tests/
    └── test_aqoe_excel.py        # Structural pytest (no Excel required)
```

## Running Tests

```bash
cd aqoe-excel
python -m pytest tests/test_aqoe_excel.py -v
```

All tests are structural (file content checks) — no Excel installation needed.
