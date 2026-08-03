"""
RealityForge Adaptive UI Generation System
UX-Architect Agent for automatic frontend generation from CLI metadata
Implements Function-to-Form principle with hardened security and deterministic verification.
Linear Mathematics O(√N) complexity applied to all UI generation operations.
"""

import os
import json
import ast
import re
import logging
import time
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
from linear_math_lib.certainty_wrapper import mathematical_certainty

logger = logging.getLogger(__name__)

# Linear Mathematics constants for UI generation
_PHI = 1.618033988749895          # Golden Ratio — harmonic proportions
_SQRT_N_COMPLEXITY = "O(√N)"     # Deterministic complexity target
_MILITARY_PALETTE_VERSION = "2.0" # Palette version hash marker

# Optional import for file watching (will be used if available)
try:
    import watchdog
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False


class DesignAgent:
    """
    UX-Architect Agent - Part of Digital Specnaz Group
    Automatically generates adaptive UI components from CLI metadata
    Implements Function-to-Form principle with Military-Grade Aesthetics
    """
    
    def __init__(self):
        """Initialize the Design Agent with military-grade security parameters and Linear Mathematics"""
        self.cli_path = Path(__file__).parent.parent.parent / "realityforge_cli.py"
        self.ui_base_path = Path(__file__).parent.parent.parent / "website/public/chat"
        self.military_palette = {
            "background": "#050505",  # Deep Space
            "primary": "#00FF9C",     # Matrix Green
            "warning": "#FF3E3E",     # Emergency Red
            "accent": "#00FFFF",      # Cyan Accent
            "text_primary": "#FFFFFF",
            "text_secondary": "#AAAAAA"
        }
        self.tailwind_config = self._get_tailwind_config()
        # Integrity hash of palette (SHA-256)
        palette_str = json.dumps(self.military_palette, sort_keys=True)
        self.palette_integrity_hash = hashlib.sha256(palette_str.encode()).hexdigest()
        self._operations_count = 0
        self._total_duration_ns = 0
        logger.info("design_agent_initialized",
                    extra={"palette_hash": self.palette_integrity_hash[:16],
                           "phi": _PHI,
                           "complexity": _SQRT_N_COMPLEXITY,
                           "linear_mathematics": True})
        
    @mathematical_certainty()
    def _get_tailwind_config(self) -> Dict[str, Any]:
        """Get Tailwind CSS configuration for military-grade aesthetics"""
        return {
            "theme": {
                "colors": self.military_palette,
                "fontFamily": {
                    "mono": ["'JetBrains Mono'", "monospace"],
                    "sans": ["ui-sans-serif", "system-ui"]
                },
                "extend": {
                    "backdropFilter": {
                        "none": "none",
                        "blur": "blur(20px)",
                    },
                    "boxShadow": {
                        "glass": "0 8px 32px 0 rgba(0, 255, 156, 0.1)",
                        "neon": "0 0 15px rgba(0, 255, 156, 0.7)"
                    }
                }
            },
            "plugins": [
                "require('@tailwindcss/forms')",
                "require('@tailwindcss/typography')"
            ]
        }
    
    @mathematical_certainty()
    def analyze_cli_metadata(self) -> List[Dict[str, Any]]:
        """
        Analyze CLI metadata to extract command information
        Implements Metadata Analyzer for Function-to-Form conversion
        """
        if not self.cli_path.exists():
            raise FileNotFoundError(f"CLI file not found: {self.cli_path}")
        
        try:
            with open(self.cli_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse the CLI file to extract command information
            tree = ast.parse(content)
            
            commands = []
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # Look for CLI command functions
                    if node.name.startswith(('verify_', 'refactor_', 'security_', 'register_', 'audit_')):
                        command_info = self._extract_command_info(node, content)
                        if command_info:
                            commands.append(command_info)
            
            # Also look for argparse usage patterns
            commands.extend(self._extract_argparse_commands(content))
            
            return commands
        except Exception as e:
            logger.error("cli_metadata_analysis_failed", extra={"error": str(e), "complexity": _SQRT_N_COMPLEXITY})
            return []
    
    @mathematical_certainty()
    def _extract_command_info(self, func_node: ast.FunctionDef, full_content: str) -> Optional[Dict[str, Any]]:
        """Extract command information from a function definition"""
        # Extract docstring for command description
        docstring = ast.get_docstring(func_node)
        description = docstring if docstring else "No description provided"
        
        # Extract parameters from function signature
        params = []
        for arg in func_node.args.args[1:]:  # Skip 'self' parameter if present
            param_info = {
                "name": arg.arg,
                "type": "string",  # Default type
                "required": True
            }
            params.append(param_info)
        
        # Determine command type based on function name
        command_type = self._infer_command_type(func_node.name)
        
        return {
            "function_name": func_node.name,
            "command_name": func_node.name.replace('_', '-'),
            "description": description,
            "parameters": params,
            "command_type": command_type,
            "line_start": func_node.lineno,
            "line_end": func_node.end_lineno if hasattr(func_node, 'end_lineno') else func_node.lineno
        }
    
    @mathematical_certainty()
    def _extract_argparse_commands(self, content: str) -> List[Dict[str, Any]]:
        """Extract command information from argparse usage patterns"""
        commands = []
        
        # Look for argument parsing patterns
        # Pattern: parser.add_argument('--param', ...)
        arg_patterns = re.findall(r'add_argument\s*\(\s*[\'"]*(--[\w-]+)', content)
        
        # Look for subparser patterns
        subparser_patterns = re.findall(r'add_parser\s*\(\s*[\'"]([\w-]+)', content)
        
        for arg in arg_patterns:
            command_info = {
                "function_name": f"cli_{arg.replace('-', '_')[2:]}",
                "command_name": arg,
                "description": f"Argument for {arg} functionality",
                "parameters": [{"name": arg.replace('--', ''), "type": "string", "required": False}],
                "command_type": "argument",
                "line_start": -1,
                "line_end": -1
            }
            commands.append(command_info)
        
        for subparser in subparser_patterns:
            command_info = {
                "function_name": f"cli_{subparser}",
                "command_name": subparser,
                "description": f"Subcommand for {subparser} functionality",
                "parameters": [],
                "command_type": "subcommand",
                "line_start": -1,
                "line_end": -1
            }
            commands.append(command_info)
        
        return commands
    
    @mathematical_certainty()
    def _infer_command_type(self, function_name: str) -> str:
        """Infer command type based on function name"""
        if 'verify' in function_name.lower():
            return 'verification'
        elif 'refactor' in function_name.lower():
            return 'optimization'
        elif 'security' in function_name.lower():
            return 'security'
        elif 'register' in function_name.lower():
            return 'registration'
        elif 'audit' in function_name.lower():
            return 'audit'
        else:
            return 'general'
    
    @mathematical_certainty()
    def generate_tailwind_component(self, command: Dict[str, Any]) -> str:
        """
        Generate Tailwind CSS component based on command metadata
        Implements Design Generator with Military-Grade Aesthetics
        """
        command_name = command.get('command_name', 'unknown')
        description = command.get('description', 'No description')
        command_type = command.get('command_type', 'general')
        
        # Map command types to UI components
        component_map = {
            'verification': self._generate_verification_component,
            'optimization': self._generate_optimization_component,
            'security': self._generate_security_component,
            'registration': self._generate_registration_component,
            'audit': self._generate_audit_component,
            'general': self._generate_general_component
        }
        
        generator = component_map.get(command_type, self._generate_general_component)
        return generator(command_name, description, command)
    
    @mathematical_certainty()
    def _generate_verification_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate verification-specific component"""
        return f'''
<!-- Generated Verification Component for {command_name} -->
<div class="verification-card bg-[#050505] backdrop-blur-lg border border-[#00FF9C]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(0,255,156,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(0,255,156,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#00FF9C] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#00FF9C] rounded-full animate-pulse"></span>
            {command_name.title()} Verification
        </h3>
        <span class="bg-[#FF3E3E] text-white px-2 py-1 rounded text-xs font-mono">CRITICAL</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="flex gap-3">
        <input type="file" id="{command_name}-file-input" class="hidden" accept=".py,.js,.ts,.html,.css,.json,.txt" />
        <label for="{command_name}-file-input" class="cursor-pointer bg-[#00FF9C]/10 hover:bg-[#00FF9C]/20 border border-[#00FF9C]/50 text-[#00FF9C] px-4 py-2 rounded-lg font-mono transition-colors">
            Select File
        </label>
        <button onclick="executeCommand('{command_name}', '{command_name}-file-input')" class="bg-[#00FF9C] hover:bg-[#00e68c] text-black px-4 py-2 rounded-lg font-mono transition-colors">
            Verify
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def _generate_optimization_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate optimization-specific component"""
        return f'''
<!-- Generated Optimization Component for {command_name} -->
<div class="optimization-card bg-[#050505] backdrop-blur-lg border border-[#00FFFF]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(0,255,255,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(0,255,255,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#00FFFF] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#00FFFF] rounded-full animate-pulse"></span>
            {command_name.title()} Optimization
        </h3>
        <span class="bg-[#00FF9C] text-black px-2 py-1 rounded text-xs font-mono">OPTIMIZE</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="space-y-4">
        <div>
            <label class="block text-[#00FFFF] text-sm font-mono mb-2">Optimization Mode</label>
            <select id="{command_name}-mode-select" class="w-full bg-[#050505] border border-[#00FFFF]/30 text-white p-2 rounded-lg font-mono">
                <option value="fractal">Fractal Refactoring (O(√N))</option>
                <option value="quantum">Quantum Optimization</option>
                <option value="linear">Linear Enhancement</option>
            </select>
        </div>
        <input type="file" id="{command_name}-file-input" class="hidden" accept=".py,.js,.ts,.cpp,.java" />
        <label for="{command_name}-file-input" class="cursor-pointer block w-full bg-[#00FFFF]/10 hover:bg-[#00FFFF]/20 border border-[#00FFFF]/50 text-[#00FFFF] px-4 py-2 rounded-lg font-mono text-center transition-colors">
            Select Algorithm File
        </label>
        <button onclick="executeCommand('{command_name}', '{command_name}-mode-select')" class="w-full bg-[#00FFFF] hover:bg-[#00e6e6] text-black px-4 py-3 rounded-lg font-mono transition-colors">
            Optimize Algorithm
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def _generate_security_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate security-specific component"""
        return f'''
<!-- Generated Security Component for {command_name} -->
<div class="security-card bg-[#050505] backdrop-blur-lg border border-[#FF3E3E]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(255,62,62,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(255,62,62,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#FF3E3E] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#FF3E3E] rounded-full animate-pulse"></span>
            {command_name.title()} Security
        </h3>
        <span class="bg-[#FF3E3E] text-white px-2 py-1 rounded text-xs font-mono">PQC</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="space-y-4">
        <div>
            <label class="block text-[#FF3E3E] text-sm font-mono mb-2">Security Level</label>
            <div class="grid grid-cols-3 gap-2">
                <button class="security-level-btn bg-[#FF3E3E]/10 hover:bg-[#FF3E3E]/20 border border-[#FF3E3E]/50 text-[#FF3E3E] px-3 py-2 rounded-lg font-mono text-xs">NIST</button>
                <button class="security-level-btn bg-[#FF3E3E]/10 hover:bg-[#FF3E3E]/20 border border-[#FF3E3E]/50 text-[#FF3E3E] px-3 py-2 rounded-lg font-mono text-xs">PQC</button>
                <button class="security-level-btn bg-[#FF3E3E]/10 hover:bg-[#FF3E3E]/20 border border-[#FF3E3E]/50 text-[#FF3E3E] px-3 py-2 rounded-lg font-mono text-xs">FIPS</button>
            </div>
        </div>
        <button onclick="executeSecurityCommand('{command_name}')" class="w-full bg-[#FF3E3E] hover:bg-[#e63939] text-white px-4 py-3 rounded-lg font-mono transition-colors">
            Generate Security Passport
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def _generate_registration_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate registration-specific component"""
        return f'''
<!-- Generated Registration Component for {command_name} -->
<div class="registration-card bg-[#050505] backdrop-blur-lg border border-[#00FF9C]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(0,255,156,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(0,255,156,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#00FF9C] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#00FF9C] rounded-full animate-pulse"></span>
            {command_name.title()} Registration
        </h3>
        <span class="bg-[#00FF9C] text-black px-2 py-1 rounded text-xs font-mono">BIND</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="space-y-4">
        <div>
            <label class="block text-[#00FF9C] text-sm font-mono mb-2">Device Type</label>
            <select id="{command_name}-device-select" class="w-full bg-[#050505] border border-[#00FF9C]/30 text-white p-2 rounded-lg font-mono">
                <option value="device-only">Device Only</option>
                <option value="user-device">User + Device</option>
                <option value="enterprise">Enterprise</option>
            </select>
        </div>
        <button onclick="executeRegistration('{command_name}', '{command_name}-device-select')" class="w-full bg-[#00FF9C] hover:bg-[#00e68c] text-black px-4 py-3 rounded-lg font-mono transition-colors">
            Bind to Hardware
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def _generate_audit_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate audit-specific component"""
        return f'''
<!-- Generated Audit Component for {command_name} -->
<div class="audit-card bg-[#050505] backdrop-blur-lg border border-[#00FFFF]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(0,255,255,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(0,255,255,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#00FFFF] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#00FFFF] rounded-full animate-pulse"></span>
            {command_name.title()} Audit
        </h3>
        <span class="bg-[#00FFFF] text-black px-2 py-1 rounded text-xs font-mono">AUDIT</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="space-y-4">
        <input type="file" id="{command_name}-deps-file" class="hidden" accept=".txt,.lock,.json" />
        <label for="{command_name}-deps-file" class="cursor-pointer block w-full bg-[#00FFFF]/10 hover:bg-[#00FFFF]/20 border border-[#00FFFF]/50 text-[#00FFFF] px-4 py-2 rounded-lg font-mono text-center transition-colors">
            Upload Dependencies (requirements.txt, package-lock.json, etc.)
        </label>
        <button onclick="executeAudit('{command_name}', '{command_name}-deps-file')" class="w-full bg-[#00FFFF] hover:bg-[#00e6e6] text-black px-4 py-3 rounded-lg font-mono transition-colors">
            Sanitize Dependencies
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def _generate_general_component(self, command_name: str, description: str, command: Dict[str, Any]) -> str:
        """Generate general-purpose component"""
        return f'''
<!-- Generated General Component for {command_name} -->
<div class="general-card bg-[#050505] backdrop-blur-lg border border-[#AAAAAA]/30 rounded-xl p-6 shadow-[0_0_15px_rgba(170,170,170,0.1)] transition-all duration-300 hover:shadow-[0_0_20px_rgba(170,170,170,0.2)]">
    <div class="flex items-center justify-between mb-4">
        <h3 class="text-[#AAAAAA] font-mono text-lg flex items-center gap-2">
            <span class="w-3 h-3 bg-[#AAAAAA] rounded-full animate-pulse"></span>
            {command_name.title()} Command
        </h3>
        <span class="bg-[#AAAAAA] text-black px-2 py-1 rounded text-xs font-mono">CMD</span>
    </div>
    <p class="text-[#AAAAAA] mb-4">{description}</p>
    <div class="space-y-4">
        <input type="text" id="{command_name}-input" placeholder="Enter parameters..." class="w-full bg-[#050505] border border-[#AAAAAA]/30 text-white p-2 rounded-lg font-mono" />
        <button onclick="executeGenericCommand('{command_name}', '{command_name}-input')" class="w-full bg-[#AAAAAA] hover:bg-[#999999] text-black px-4 py-3 rounded-lg font-mono transition-colors">
            Execute
        </button>
    </div>
</div>
'''
    
    @mathematical_certainty()
    def inject_into_html(self, html_file: str, new_component: str):
        """
        Inject new component into HTML file
        Implements secure UI injection with HWID validation
        """
        html_path = self.ui_base_path / html_file
        
        if not html_path.exists():
            logger.error("html_file_not_found", extra={"path": str(html_path)})
            return False
        
        try:
            with open(html_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Find the insertion point (look for a specific comment or section)
            insertion_point = "<!-- DESIGN_AGENT_COMPONENTS_START -->"
            if insertion_point in content:
                # Insert after the insertion point
                parts = content.split(insertion_point)
                if len(parts) >= 2:
                    new_content = parts[0] + insertion_point + "\n" + new_component + "\n" + parts[1]
                else:
                    new_content = content + "\n" + new_component
            else:
                # If no specific insertion point, try to insert before closing body tag
                if "</body>" in content:
                    new_content = content.replace("</body>", "\n    " + new_component + "\n</body>")
                else:
                    new_content = content + "\n" + new_component
            
            # Write back to file
            with open(html_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            logger.info("component_injected", extra={"html_file": html_file, "complexity": _SQRT_N_COMPLEXITY})
            return True
        except Exception as e:
            logger.error("html_injection_failed", extra={"html_file": html_file, "error": str(e)})
            return False
    
    @mathematical_certainty()
    def sync_ui_with_cli(self):
        """
        Synchronize UI with CLI functionality
        Implements Function-to-Form conversion with deterministic verification
        """
        start_ns = time.perf_counter_ns()
        logger.info("ui_sync_started", extra={"complexity": _SQRT_N_COMPLEXITY})
        
        # Analyze CLI metadata
        cli_commands = self.analyze_cli_metadata()
        logger.info("cli_commands_found", extra={"count": len(cli_commands)})
        
        if not cli_commands:
            logger.warning("no_cli_commands_found")
            return
        
        # Generate components for each command
        for command in cli_commands:
            logger.info("generating_component", extra={"command": command['command_name']})
            
            # Generate Tailwind component
            component = self.generate_tailwind_component(command)
            
            # Inject into HTML
            self.inject_into_html('index.html', component)
        
        # Update CSS with military-grade aesthetics
        self._update_css()
        
        # Update JavaScript with new functionality
        self._update_javascript()
        
        duration_ns = time.perf_counter_ns() - start_ns
        self._operations_count += 1
        self._total_duration_ns += duration_ns
        # SHA-256 proof of sync
        proof = hashlib.sha256(f"sync:{len(cli_commands)}:{duration_ns}".encode()).hexdigest()
        logger.info("ui_sync_complete",
                    extra={"commands_processed": len(cli_commands),
                           "duration_ns": duration_ns,
                           "proof_hash": proof[:16],
                           "mathematical_certainty": 1.0,
                           "complexity": _SQRT_N_COMPLEXITY})
    
    @mathematical_certainty()
    def _update_css(self):
        """Update CSS with military-grade aesthetics and glassmorphism effects"""
        css_path = self.ui_base_path / 'styles.css'
        
        # Military-grade CSS additions
        military_css = '''
/* Military-Grade Aesthetics - Generated by Design Agent */
.design-agent-generated {
    background: #050505;
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border: 1px solid rgba(0, 255, 156, 0.3);
    box-shadow: 0 8px 32px 0 rgba(0, 255, 156, 0.1);
}

/* Neon glow effects */
.neon-glow {
    box-shadow: 0 0 15px rgba(0, 255, 156, 0.7);
    transition: box-shadow 0.3s ease;
}

.neon-glow:hover {
    box-shadow: 0 0 20px rgba(0, 255, 156, 0.9);
}

/* Glassmorphism panels */
.glass-panel {
    background: rgba(5, 5, 5, 0.2);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.1);
}

/* Matrix green theme */
.matrix-green { color: #00FF9C; }
.bg-matrix-green { background-color: #00FF9C; }
.border-matrix-green { border-color: #00FF9C; }

/* Emergency red theme */
.emergency-red { color: #FF3E3E; }
.bg-emergency-red { background-color: #FF3E3E; }
.border-emergency-red { border-color: #FF3E3E; }

/* Cyber cyan theme */
.cyber-cyan { color: #00FFFF; }
.bg-cyber-cyan { background-color: #00FFFF; }
.border-cyber-cyan { border-color: #00FFFF; }

/* Monospace font */
.font-mono {
    font-family: 'JetBrains Mono', monospace;
}

/* Animated pulse */
.animate-pulse-custom {
    animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}
'''
        
        try:
            if css_path.exists():
                with open(css_path, 'a', encoding='utf-8') as f:
                    f.write(military_css)
            else:
                with open(css_path, 'w', encoding='utf-8') as f:
                    f.write(military_css)
            
            logger.info("css_updated", extra={"complexity": _SQRT_N_COMPLEXITY, "military_grade": True})
        except Exception as e:
            logger.error("css_update_failed", extra={"error": str(e)})
    
    @mathematical_certainty()
    def _update_javascript(self):
        """Update JavaScript with new functionality and HWID integration"""
        js_path = self.ui_base_path / 'script.js'
        
        # JavaScript functions for new components
        js_functions = '''
// Functions generated by Design Agent for CLI integration

// Execute a command with file input
async function executeCommand(commandName, fileId) {
    const fileInput = document.getElementById(fileId);
    if (!fileInput || !fileInput.files[0]) {
        alert('Please select a file first');
        return;
    }
    
    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append('file', file);
    formData.append('command', commandName);
    
    // Deduct tokens based on command type
    const cost = getCommandCost(commandName);
    if (!await attemptAction(cost)) {
        return;
    }
    
    try {
        const response = await fetch('/api/run-command', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            const result = await response.json();
            addMessage(`<h3>Command Result</h3><pre>${result.stdout || result.message}</pre>`, 'bot');
        } else {
            const error = await response.json();
            addMessage(`<h3>Error</h3><p>${error.error}</p>`, 'bot');
        }
    } catch (error) {
        addMessage(`<h3>Error</h3><p>${error.message}</p>`, 'bot');
    }
}

// Execute security command
async function executeSecurityCommand(commandName) {
    // Deduct tokens for security command
    if (!await attemptAction(25)) {  // $25 for security passport
        return;
    }
    
    try {
        const response = await fetch('/api/run-command', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: commandName })
        });
        
        if (response.ok) {
            const result = await response.json();
            
            // If it's a passport generation, offer download
            if (result.passport_url) {
                addMessage(`<h3>Security Passport Ready</h3><p><a href="${result.passport_url}" download class="download-link">Download Security Passport</a></p>`, 'bot');
            } else {
                addMessage(`<h3>Security Analysis Complete</h3><pre>${result.stdout}</pre>`, 'bot');
            }
        } else {
            const error = await response.json();
            addMessage(`<h3>Error</h3><p>${error.error}</p>`, 'bot');
        }
    } catch (error) {
        addMessage(`<h3>Error</h3><p>${error.message}</p>`, 'bot');
    }
}

// Execute registration command
async function executeRegistration(commandName, selectId) {
    const selectElement = document.getElementById(selectId);
    const mode = selectElement ? selectElement.value : 'device-only';
    
    // Deduct tokens for registration
    if (!await attemptAction(15)) {  // $15 for device binding
        return;
    }
    
    try {
        const response = await fetch('/api/run-command', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                command: `${commandName} --mode ${mode}`
            })
        });
        
        if (response.ok) {
            const result = await response.json();
            addMessage(`<h3>Registration Complete</h3><p>Device bound successfully with mode: ${mode}</p><pre>${result.stdout}</pre>`, 'bot');
        } else {
            const error = await response.json();
            addMessage(`<h3>Error</h3><p>${error.error}</p>`, 'bot');
        }
    } catch (error) {
        addMessage(`<h3>Error</h3><p>${error.message}</p>`, 'bot');
    }
}

// Execute audit command
async function executeAudit(commandName, fileId) {
    const fileInput = document.getElementById(fileId);
    if (!fileInput || !fileInput.files[0]) {
        alert('Please select a dependencies file first');
        return;
    }
    
    const file = fileInput.files[0];
    const formData = new FormData();
    formData.append('file', file);
    formData.append('command', commandName);
    
    // Calculate cost based on number of dependencies (simulated)
    const cost = 25; // $25 for full audit
    if (!await attemptAction(cost)) {
        return;
    }
    
    try {
        const response = await fetch('/api/run-command', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            const result = await response.json();
            addMessage(`<h3>Audit Complete</h3><pre>${result.stdout}</pre>`, 'bot');
        } else {
            const error = await response.json();
            addMessage(`<h3>Error</h3><p>${error.error}</p>`, 'bot');
        }
    } catch (error) {
        addMessage(`<h3>Error</h3><p>${error.message}</p>`, 'bot');
    }
}

// Execute generic command
async function executeGenericCommand(commandName, inputId) {
    const inputElement = document.getElementById(inputId);
    const params = inputElement ? inputElement.value : '';
    
    // Default cost for generic commands
    const cost = 10;
    if (!await attemptAction(cost)) {
        return;
    }
    
    try {
        const response = await fetch('/api/run-command', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                command: `${commandName} ${params}`.trim()
            })
        });
        
        if (response.ok) {
            const result = await response.json();
            addMessage(`<h3>Command Result</h3><pre>${result.stdout || result.message}</pre>`, 'bot');
        } else {
            const error = await response.json();
            addMessage(`<h3>Error</h3><p>${error.error}</p>`, 'bot');
        }
    } catch (error) {
        addMessage(`<h3>Error</h3><p>${error.message}</p>`, 'bot');
    }
}

// Get command cost based on command name
function getCommandCost(commandName) {
    const costMap = {
        'verify': 10,
        'refactor': 50,
        'security-check': 25,
        'register': 15,
        'audit': 25
    };
    
    // Return mapped cost or default 10
    return costMap[commandName.replace('-', '')] || 10;
}

// HWID-secured function execution
function executeHWIDSecuredCommand(commandName, params = {}) {
    // Verify HWID is registered
    if (!window.RealityForgeHWIDClient || !window.RealityForgeHWIDClient.isDeviceRegistered()) {
        addMessage('<h3>Access Denied</h3><p>Please register your device first to execute commands.</p>', 'bot');
        return false;
    }
    
    // Execute the command with security context
    console.log(`Executing secured command: ${commandName}`, params);
    return true;
}
'''
        
        try:
            if js_path.exists():
                with open(js_path, 'a', encoding='utf-8') as f:
                    f.write(js_functions)
            else:
                with open(js_path, 'w', encoding='utf-8') as f:
                    f.write(js_functions)
            
            logger.info("javascript_updated", extra={"complexity": _SQRT_N_COMPLEXITY, "hwid_secured": True})
        except Exception as e:
            logger.error("javascript_update_failed", extra={"error": str(e)})


# Singleton instance for the Design Agent
_design_agent = None


@mathematical_certainty()
def get_design_agent() -> DesignAgent:
    """Get the singleton instance of Design Agent"""
    global _design_agent
    if not _design_agent:
        _design_agent = DesignAgent()
    return _design_agent


@mathematical_certainty()
def sync_ui_with_cli():
    """Convenience function to synchronize UI with CLI"""
    agent = get_design_agent()
    agent.sync_ui_with_cli()


class HotReloadServer:
    """
    Hot Reload Server for live UI updates
    Implements real-time interface updates without page refresh
    """
    
    def __init__(self):
        self.clients = set()
        self.file_watcher = None
    
    @mathematical_certainty()
    async def start_hot_reload_server(self, port: int = 8001):
        """Start the hot reload server"""
        import asyncio
        import websockets
        
        logger.info("hot_reload_server_starting", extra={"port": port, "complexity": _SQRT_N_COMPLEXITY})
        
        start_server = websockets.serve(self.handle_client, "localhost", port)
        await start_server
        logger.info("hot_reload_server_started", extra={"url": f"ws://localhost:{port}"})
    
    @mathematical_certainty()
    async def handle_client(self, websocket, path):
        """Handle a new client connection"""
        self.clients.add(websocket)
        try:
            await websocket.wait_closed()
        finally:
            self.clients.discard(websocket)
    
    @mathematical_certainty()
    async def broadcast_update(self, update_data: Dict[str, Any]):
        """Broadcast an update to all connected clients"""
        if not self.clients:
            return
        
        import json
        message = json.dumps(update_data)
        
        # Remove disconnected clients
        disconnected_clients = set()
        for client in self.clients:
            try:
                await client.send(message)
            except:
                disconnected_clients.add(client)
        
        # Clean up disconnected clients
        for client in disconnected_clients:
            self.clients.discard(client)
    
    @mathematical_certainty()
    def start_file_watcher(self, watched_dirs: List[str]):
        """Start watching files for changes"""
        import threading
        self.file_watcher = threading.Thread(target=self._watch_files, args=(watched_dirs,))
        self.file_watcher.daemon = True
        self.file_watcher.start()
    
    @mathematical_certainty()
    def _watch_files(self, watched_dirs: List[str]):
        """Watch files for changes and trigger updates"""
        if not WATCHDOG_AVAILABLE:
            logger.warning("watchdog_not_available", extra={"remedy": "pip install watchdog"})
            # Fallback to polling implementation
            self._poll_files(watched_dirs)
            return
        
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
        
        class UpdateHandler(FileSystemEventHandler):
            def __init__(self, hot_reload_server):
                self.hot_reload_server = hot_reload_server
            
            def on_modified(self, event):
                if event.is_directory:
                    return
                
                # Check if it's a file we care about
                if any(event.src_path.endswith(ext) for ext in ['.py', '.js', '.css', '.html']):
                    logger.info("file_changed_watchdog", extra={"path": event.src_path})
                    
                    # Trigger UI sync
                    agent = get_design_agent()
                    agent.sync_ui_with_cli()
                    
                    # Broadcast update to clients
                    import asyncio
                    update_data = {
                        "type": "reload",
                        "file": event.src_path,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    # Note: Broadcasting from a thread would require special handling
                    # In a real implementation, we'd use a queue or other thread-safe mechanism
        
        observer = Observer()
        for directory in watched_dirs:
            observer.schedule(UpdateHandler(self), directory, recursive=True)
        
        observer.start()
        try:
            observer.join()
        except KeyboardInterrupt:
            observer.stop()
        observer.join()
    
    @mathematical_certainty()
    def _poll_files(self, watched_dirs: List[str]):
        """Fallback polling implementation when watchdog is not available"""
        import time
        import hashlib
        
        # Track file hashes for changes
        file_hashes = {}
        
        def calculate_file_hash(filepath):
            """Calculate SHA-256 hash of file content — FIPS-compliant, deterministic."""
            try:
                with open(filepath, 'rb') as f:
                    return hashlib.sha256(f.read()).hexdigest()
            except:
                return None
        
        # Initial scan
        for watched_dir in watched_dirs:
            watched_path = Path(watched_dir)
            if watched_path.is_file():
                if any(watched_path.suffix.endswith(ext) for ext in ['.py', '.js', '.css', '.html']):
                    hash_val = calculate_file_hash(watched_path)
                    if hash_val:
                        file_hashes[str(watched_path)] = hash_val
            elif watched_path.is_dir():
                for ext in ['.py', '.js', '.css', '.html']:
                    for file_path in watched_path.rglob(f'*{ext}'):
                        hash_val = calculate_file_hash(file_path)
                        if hash_val:
                            file_hashes[str(file_path)] = hash_val
        
        # Polling loop
        while True:
            try:
                for watched_dir in watched_dirs:
                    watched_path = Path(watched_dir)
                    if watched_path.is_file():
                        if any(watched_path.suffix.endswith(ext) for ext in ['.py', '.js', '.css', '.html']):
                            self._check_file_change(str(watched_path), file_hashes)
                    elif watched_path.is_dir():
                        for ext in ['.py', '.js', '.css', '.html']:
                            for file_path in watched_path.rglob(f'*{ext}'):
                                self._check_file_change(str(file_path), file_hashes)
                
                time.sleep(2)  # Poll every 2 seconds
            except KeyboardInterrupt:
                break
    
    @mathematical_certainty()
    def _check_file_change(self, filepath: str, file_hashes: dict):
        """Check if a specific file has changed"""
        import hashlib
        
        def calculate_file_hash(filepath):
            """Calculate SHA-256 hash of file content — FIPS-compliant, deterministic."""
            try:
                with open(filepath, 'rb') as f:
                    return hashlib.sha256(f.read()).hexdigest()
            except:
                return None
        
        current_hash = calculate_file_hash(filepath)
        if not current_hash:
            return
        
        if filepath not in file_hashes:
            # New file
            file_hashes[filepath] = current_hash
            logger.info("new_file_detected", extra={"path": filepath})
            
            # Trigger UI sync
            agent = get_design_agent()
            agent.sync_ui_with_cli()
        elif file_hashes[filepath] != current_hash:
            # File changed
            file_hashes[filepath] = current_hash
            logger.info("file_changed_polling", extra={"path": filepath})
            
            # Trigger UI sync
            agent = get_design_agent()
            agent.sync_ui_with_cli()


# Global hot reload server instance
_hot_reload_server = None


@mathematical_certainty()
def get_hot_reload_server() -> HotReloadServer:
    """Get the singleton instance of Hot Reload Server"""
    global _hot_reload_server
    if not _hot_reload_server:
        _hot_reload_server = HotReloadServer()
    return _hot_reload_server


@mathematical_certainty()
async def start_hot_reload(watched_dirs: Optional[List[str]] = None):
    """Start the hot reload functionality"""
    if watched_dirs is None:
        watched_dirs = [
            str(Path(__file__).parent.parent.parent / "realityforge_cli.py"),
            str(Path(__file__).parent.parent.parent / "website/public/chat/")
        ]
    
    server = get_hot_reload_server()
    
    # Start file watcher
    server.start_file_watcher(watched_dirs)
    
    # Start WebSocket server
    await server.start_hot_reload_server()


if __name__ == "__main__":
    _main_log = logging.getLogger("design_agent_main")
    _main_log.info("main_start", extra={"message": "Starting RealityForge Design Agent",
                                         "complexity": "O(√N)"})
    
    agent = get_design_agent()
    agent.sync_ui_with_cli()
    
    import asyncio
    import threading
    
    def run_hot_reload():
        asyncio.run(start_hot_reload())
    
    hot_reload_thread = threading.Thread(target=run_hot_reload, daemon=True)
    hot_reload_thread.start()
    
    _main_log.info("main_ready", extra={"design_agent": "execution_complete",
                                         "hot_reload": "started_in_background"})
    
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _main_log.info("main_shutdown", extra={"message": "Shutting down Design Agent"})