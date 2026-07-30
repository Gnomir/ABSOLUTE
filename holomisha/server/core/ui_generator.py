import hashlib
import json
import logging
import time
from typing import Dict, Any, List
from pathlib import Path
import re

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"
logger = logging.getLogger(__name__)


class ComponentFactory:
    """Generates Tailwind/CSS components based on endpoint metadata"""
    
    def __init__(self, theme_config_path: str = "../../static/theme.json"):
        self.theme_config = self._load_theme_config(theme_config_path)
        
    def _load_theme_config(self, theme_config_path: str) -> Dict[str, Any]:
        """Load theme configuration"""
        try:
            with open(theme_config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            # Return default theme if file not found
            return {
                "colors": {
                    "primary": "#00FF41",  # Matrix green
                    "secondary": "#00FFFF",  # Cyber cyan
                    "accent": "#FF003C",  # Emergency red
                    "background": "#0A0A0A",  # Dark matrix background
                    "text": "#FFFFFF"
                },
                "fonts": {
                    "primary": "'Courier New', monospace",
                    "secondary": "'Consolas', monospace"
                },
                "effects": {
                    "glow_intensity": "10px",
                    "border_radius": "4px"
                }
            }
    
    def generate_verification_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate component for verification transactions"""
        return f'''
<div class="verification-card bg-gray-900 border border-green-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-green-400">{endpoint_data["name"].title()} Verification</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-green-900 text-green-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-green-500 text-green-400 hover:bg-green-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Verify System
    </button>
</div>
'''
    
    def generate_optimization_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate component for optimization transactions"""
        return f'''
<div class="optimization-card bg-gray-900 border border-cyan-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-cyan-400">{endpoint_data["name"].title()} Optimization</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-cyan-900 text-cyan-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-cyan-500 text-cyan-400 hover:bg-cyan-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Optimize Performance
    </button>
</div>
'''
    
    def generate_security_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate component for security transactions"""
        return f'''
<div class="security-card bg-gray-900 border border-red-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-red-400">{endpoint_data["name"].title()} Security</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-red-900 text-red-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-red-500 text-red-400 hover:bg-red-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Run Security Scan
    </button>
</div>
'''
    
    def generate_registration_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate component for registration transactions"""
        return f'''
<div class="registration-card bg-gray-900 border border-pink-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-pink-400">{endpoint_data["name"].title()} Registration</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-pink-900 text-pink-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-pink-500 text-pink-400 hover:bg-pink-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Register Device
    </button>
</div>
'''
    
    def generate_audit_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate component for audit transactions"""
        return f'''
<div class="audit-card bg-gray-900 border border-yellow-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-yellow-400">{endpoint_data["name"].title()} Audit</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-yellow-900 text-yellow-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-yellow-500 text-yellow-400 hover:bg-yellow-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Perform Audit
    </button>
</div>
'''
    
    def generate_generic_component(self, endpoint_data: Dict[str, Any]) -> str:
        """Generate generic component for other transaction types"""
        color_map = {
            "low": "green",
            "medium": "cyan", 
            "high": "red",
            "critical": "purple"
        }
        color = color_map.get(endpoint_data["security_level"], "gray")
        
        return f'''
<div class="generic-card bg-gray-900 border border-{color}-500 rounded p-4 mb-4 transition-all duration-300 hover:bg-gray-800">
    <div class="flex items-center justify-between">
        <div>
            <h3 class="text-lg font-mono text-{color}-400">{endpoint_data["name"].title()}</h3>
            <p class="text-sm text-gray-400 mt-1">{endpoint_data["description"]}</p>
        </div>
        <span class="bg-{color}-900 text-{color}-300 px-2 py-1 rounded text-xs font-mono">${endpoint_data["cost"]}</span>
    </div>
    <button onclick="executeEndpoint('{endpoint_data["name"]}', '{endpoint_data["cli_command"]}')"
            class="mt-3 w-full bg-transparent border border-{color}-500 text-{color}-400 hover:bg-{color}-500 hover:text-black font-mono py-2 px-4 rounded transition-all duration-200 transform hover:scale-[1.02]">
        Execute Command
    </button>
</div>
'''


class DynamicInjector:
    """Injects HTML components into target files"""
    
    def __init__(self, target_file_path: str = "../../static/index.html"):
        self.target_file_path = target_file_path
        
    def inject_components(self, components: List[str], section_id: str = "dynamic-components"):
        """Inject components into target HTML file"""
        try:
            with open(self.target_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            # Look for the injection point
            injection_point = f"<!-- {section_id} -->"
            if injection_point in content:
                # Replace the injection point with the components
                components_html = "\n".join(components)
                updated_content = content.replace(injection_point, f"{components_html}\n<!-- {section_id} -->")
                
                # Write back to file
                with open(self.target_file_path, 'w', encoding='utf-8') as f:
                    f.write(updated_content)
                    
                return True
            else:
                # If injection point doesn't exist, append to body
                if "</body>" in content:
                    components_html = "\n".join(components)
                    updated_content = content.replace("</body>", f"\n    {components_html}\n</body>")
                    
                    with open(self.target_file_path, 'w', encoding='utf-8') as f:
                        f.write(updated_content)
                        
                    return True
                else:
                    logger.warning("no_injection_point", extra={"target": self.target_file_path,
                                                                  "complexity": _SQRT_N_COMPLEXITY})
                    return False
                    
        except FileNotFoundError:
            logger.error("target_file_not_found", extra={"target": self.target_file_path})
            return False
        except Exception as e:
            logger.error("inject_components_error", extra={"error": str(e),
                                                            "target": self.target_file_path})
            return False


class VisualFeedbackMapper:
    """Maps status results to visual feedback animations"""
    
    @staticmethod
    def get_feedback_animation(status: str) -> str:
        """Get animation class based on status"""
        animation_map = {
            "success": "animate-fractal-success",
            "error": "animate-fractal-error",
            "warning": "animate-fractal-warning",
            "pending": "animate-fractal-pending",
            "completed": "animate-fractal-completed"
        }
        return animation_map.get(status.lower(), "animate-fractal-default")
    
    @staticmethod
    def get_status_color(status: str) -> str:
        """Get color class based on status"""
        color_map = {
            "success": "text-green-400",
            "error": "text-red-400",
            "warning": "text-yellow-400",
            "pending": "text-blue-400",
            "completed": "text-cyan-400"
        }
        return color_map.get(status.lower(), "text-gray-400")


class UIGenerator:
    """Main UI generation system that combines all components"""
    
    def __init__(self):
        self.component_factory = ComponentFactory()
        self.dynamic_injector = DynamicInjector()
        self.visual_feedback_mapper = VisualFeedbackMapper()
        
    def generate_ui_components(self, endpoints_data: List[Dict[str, Any]]) -> List[str]:
        """Generate UI components based on endpoint metadata"""
        components = []
        
        for endpoint in endpoints_data:
            transaction_type = endpoint.get("transaction_type", "generic")
            
            if transaction_type == "verification":
                component = self.component_factory.generate_verification_component(endpoint)
            elif transaction_type == "optimization":
                component = self.component_factory.generate_optimization_component(endpoint)
            elif transaction_type == "security":
                component = self.component_factory.generate_security_component(endpoint)
            elif transaction_type == "registration":
                component = self.component_factory.generate_registration_component(endpoint)
            elif transaction_type == "audit":
                component = self.component_factory.generate_audit_component(endpoint)
            else:
                component = self.component_factory.generate_generic_component(endpoint)
                
            components.append(component)
            
        return components
    
    def update_ui_with_endpoints(self, endpoints_data: List[Dict[str, Any]]):
        """Generate and inject UI components based on endpoint data"""
        components = self.generate_ui_components(endpoints_data)
        success = self.dynamic_injector.inject_components(components)
        
        return {
            "success": success,
            "component_count": len(components),
            "components": components
        }
    
    def get_visual_feedback_class(self, status: str) -> str:
        """Get visual feedback class for given status"""
        return self.visual_feedback_mapper.get_feedback_animation(status)
    
    def get_status_color_class(self, status: str) -> str:
        """Get color class for given status"""
        return self.visual_feedback_mapper.get_status_color(status)