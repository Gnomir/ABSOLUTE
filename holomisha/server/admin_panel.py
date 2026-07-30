import hashlib
import logging
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from typing import Dict, Any, List, Optional
import structlog
import json

from .config import CONFIG, set_config


_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

logger = structlog.get_logger()

admin_app = FastAPI(title="RealityForge Master Control Ultra", version="2.5.0")

@admin_app.get("/", response_class=HTMLResponse)
async def admin_root():
    current_blocks = CONFIG.to_dict().get("microBlocks", {
        "HOME_HERO": True,
        "HACKER_ARCHIVE": True,
        "SPECNAZ_MONITOR": True,
        "PQC_SHIELD": True,
        "LINEAR_MATH_VIZ": True,
        "AGENT_COMMAND": True,
        "RELIABILITY_MONITOR": True,
        "QUANTUM_VERIFIER": True
    })
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>RF | Master Control Ultra</title>
        <style>
            :root {{ --bg: #0a0b10; --panel: #15171e; --accent: #00f2ff; --text: #e0e0e0; --dim: #a0a0a0; }}
            body {{ background: var(--bg); color: var(--text); font-family: 'Segoe UI', sans-serif; margin: 0; padding: 20px; }}
            .card {{ background: var(--panel); padding: 25px; border-radius: 12px; border-left: 5px solid var(--accent); max-width: 800px; margin: 0 auto; box-shadow: 0 10px 30px rgba(0,0,0,0.5); }}
            .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 20px; }}
            .control-item {{ display: flex; justify-content: space-between; align-items: center; padding: 10px; background: rgba(255,255,255,0.03); border-radius: 8px; }}
            h1 {{ color: var(--accent); margin-top: 0; border-bottom: 1px solid #333; padding-bottom: 10px; }}
            .switch {{ position: relative; display: inline-block; width: 44px; height: 22px; }}
            .switch input {{ opacity: 0; width: 0; height: 0; }}
            .slider {{ position: absolute; cursor: pointer; top: 0; left: 0; right: 0; bottom: 0; background-color: #333; transition: .4s; border-radius: 22px; }}
            .slider:before {{ position: absolute; content: ""; height: 16px; width: 16px; left: 3px; bottom: 3px; background-color: white; transition: .4s; border-radius: 50%; }}
            input:checked + .slider {{ background-color: var(--accent); }}
            input:checked + .slider:before {{ transform: translateX(22px); }}
            .status-bar {{ margin-top: 30px; font-size: 0.8rem; color: var(--dim); display: flex; justify-content: space-between; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>MICRO-BLOCK ARCHITECTURE CONTROL</h1>
            <p>Inventor's Workspace: Activate or Deactivate system modules in real-time.</p>
            
            <div class="grid">
                <div class="control-item"><span>HOME_HERO</span><label class="switch"><input type="checkbox" id="check-HOME_HERO" { 'checked' if current_blocks.get('HOME_HERO') else '' } onchange="toggle('HOME_HERO')"><span class="slider"></span></label></div>
                <div class="control-item"><span>HACKER_ARCHIVE</span><label class="switch"><input type="checkbox" id="check-HACKER_ARCHIVE" { 'checked' if current_blocks.get('HACKER_ARCHIVE') else '' } onchange="toggle('HACKER_ARCHIVE')"><span class="slider"></span></label></div>
                <div class="control-item"><span>SPECNAZ_MONITOR</span><label class="switch"><input type="checkbox" id="check-SPECNAZ_MONITOR" { 'checked' if current_blocks.get('SPECNAZ_MONITOR') else '' } onchange="toggle('SPECNAZ_MONITOR')"><span class="slider"></span></label></div>
                <div class="control-item"><span>PQC_SHIELD</span><label class="switch"><input type="checkbox" id="check-PQC_SHIELD" { 'checked' if current_blocks.get('PQC_SHIELD') else '' } onchange="toggle('PQC_SHIELD')"><span class="slider"></span></label></div>
                <div class="control-item"><span>LINEAR_MATH_VIZ</span><label class="switch"><input type="checkbox" id="check-LINEAR_MATH_VIZ" { 'checked' if current_blocks.get('LINEAR_MATH_VIZ') else '' } onchange="toggle('LINEAR_MATH_VIZ')"><span class="slider"></span></label></div>
                <div class="control-item"><span>AGENT_COMMAND</span><label class="switch"><input type="checkbox" id="check-AGENT_COMMAND" { 'checked' if current_blocks.get('AGENT_COMMAND') else '' } onchange="toggle('AGENT_COMMAND')"><span class="slider"></span></label></div>
                <div class="control-item"><span>RELIABILITY_MONITOR</span><label class="switch"><input type="checkbox" id="check-RELIABILITY_MONITOR" { 'checked' if current_blocks.get('RELIABILITY_MONITOR') else '' } onchange="toggle('RELIABILITY_MONITOR')"><span class="slider"></span></label></div>
                <div class="control-item"><span>QUANTUM_VERIFIER</span><label class="switch"><input type="checkbox" id="check-QUANTUM_VERIFIER" { 'checked' if current_blocks.get('QUANTUM_VERIFIER') else '' } onchange="toggle('QUANTUM_VERIFIER')"><span class="slider"></span></label></div>
            </div>

            <div class="status-bar">
                <span>CORE: Dilithium Ω-Ψ</span>
                <span id="sync-status">STATE: SYNCHRONIZED</span>
                <span>OS: Win32</span>
            </div>
        </div>

        <script>
            async function toggle(name) {{
                const status = document.getElementById('check-' + name).checked;
                const indicator = document.getElementById('sync-status');
                indicator.innerText = "SYNCING...";
                indicator.style.color = "var(--accent)";
                
                try {{
                    const r = await fetch('/admin/api/unified-configuration', {{
                        method: 'PUT',
                        headers: {{ 'Content-Type': 'application/json' }},
                        body: JSON.stringify({{ microBlocks: {{ [name]: status }} }})
                    }});
                    if(r.ok) {{
                        indicator.innerText = "STATE: SYNCHRONIZED";
                        indicator.style.color = "#00ff88";
                    }}
                }} catch(e) {{ 
                    indicator.innerText = "SYNC FAILED"; 
                    indicator.style.color = "#ff0055";
                }}
            }}
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@admin_app.put("/api/unified-configuration")
async def update_unified_config(data: Dict[str, Any]):
    current = CONFIG.to_dict().get("microBlocks", {})
    if "microBlocks" in data:
        current.update(data["microBlocks"])
    set_config({"microBlocks": current})
    return {"status": "success"}
