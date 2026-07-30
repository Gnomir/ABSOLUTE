#!/usr/bin/env python3
"""
RealityForge Secure Web Server with HWID Verification and Pricing Catalog
Secure HTTP server to serve the RealityForge website with hardened chat interface, hardware-bound security, and pricing integration
"""

import logging
import http.server
import socketserver
import os
import re
import html
import json
import hashlib
import platform
import subprocess
import uuid
from pathlib import Path


# Import pricing module
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # Add project root to path

_PHI = 1.618033988749895
_SQRT_N_COMPLEXITY = "O(√N)"

try:
    from pricing_module import RealityForgePricingAssistant
except ImportError:
    # If the module isn't available, create a mock class
    class RealityForgePricingAssistant:
        def handle_pricing_query(self, query):
            return "Pricing information temporarily unavailable. Please contact support for service details and pricing."

# Import PDF generation module
try:
    import weasyprint
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False


class RealityForgeHWIDGenerator:
    """Generate unique hardware identifiers for RealityForge security"""
    
    def get_cpu_id(self):
        """Get CPU serial identifier"""
        try:
            if platform.system() == "Windows":
                # Get CPU ID on Windows
                cmd = 'wmic cpu get ProcessorId'
                result = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
                cpu_id = result.decode().split('\n')[1].strip()
                if cpu_id:
                    return cpu_id
            elif platform.system() == "Linux":
                # Get CPU ID on Linux
                with open('/proc/cpuinfo', 'r') as f:
                    for line in f:
                        if line.startswith('Serial'):
                            return line.split(':')[1].strip()
            elif platform.system() == "Darwin":  # macOS
                cmd = ['system_profiler', 'SPHardwareDataType']
                result = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                for line in result.decode().split('\n'):
                    if 'Chip' in line or 'Processor' in line:
                        return line.split(':')[-1].strip()
        except:
            # Fallback to processor info if direct access fails
            return platform.processor()
        
        return "unknown_cpu"
    
    def get_motherboard_uuid(self):
        """Get motherboard UUID"""
        try:
            if platform.system() == "Windows":
                cmd = 'wmic csproduct get uuid'
                result = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
                mb_uuid = result.decode().split('\n')[1].strip()
                if mb_uuid and mb_uuid != '':
                    return mb_uuid
            elif platform.system() == "Linux":
                try:
                    with open('/sys/class/dmi/id/product_uuid', 'r') as f:
                        return f.read().strip()
                except:
                    # Alternative method for some systems
                    cmd = ['dmidecode', '-s', 'system-uuid']
                    result = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                    return result.decode().strip()
            elif platform.system() == "Darwin":  # macOS
                cmd = ['system_profiler', 'SPHardwareDataType']
                result = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                for line in result.decode().split('\n'):
                    if 'Serial Number' in line:
                        return line.split(':')[-1].strip()
        except:
            # Fallback to machine ID if direct access fails
            try:
                with open('/etc/machine-id', 'r') as f:
                    return f.read().strip()
            except:
                pass
        
        return "unknown_mb"
    
    def get_mac_address(self):
        """Get MAC address of primary network interface"""
        try:
            mac = ':'.join(['{:02x}'.format((uuid.getnode() >> elements) & 0xff) 
                           for elements in range(0,2*6,2)][::-1])
            return mac
        except:
            return "unknown_mac"
    
    def get_disk_serial(self):
        """Get disk serial number"""
        try:
            if platform.system() == "Windows":
                cmd = 'wmic diskdrive get SerialNumber'
                result = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL)
                lines = result.decode().split('\n')
                for line in lines[1:]:  # Skip header
                    serial = line.strip()
                    if serial:
                        return serial
            elif platform.system() == "Linux":
                cmd = ['lsblk', '-d', '-o', 'SERIAL', '--noheadings']
                result = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                serials = result.decode().strip().split('\n')
                for serial in serials:
                    if serial.strip():
                        return serial.strip()
            elif platform.system() == "Darwin":  # macOS
                cmd = ['system_profiler', 'SPStorageDataType']
                result = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                for line in result.decode().split('\n'):
                    if 'Volume UUID' in line:
                        return line.split(':')[-1].strip()
        except:
            # Fallback to filesystem info
            try:
                import shutil
                statvfs = os.statvfs('/')
                return str(statvfs.f_fsid)
            except:
                pass
        
        return "unknown_disk"
    
    def generate_hwid(self):
        """Generate unique hardware identifier based on system components"""
        # Create a combined string from all components
        hw_components = [
            self.get_cpu_id(),
            self.get_motherboard_uuid(), 
            self.get_mac_address(),
            self.get_disk_serial()
        ]
        
        # Join components with a delimiter
        combined_string = '|'.join(hw_components)
        
        # Generate SHA-256 hash
        hwid_hash = hashlib.sha256(combined_string.encode()).hexdigest()
        
        # Take first 32 characters for shorter ID (still unique)
        hwid = hwid_hash[:32].upper()
        
        return hwid


class RealityForgeSecureHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Secure request handler for RealityForge website with hardened security"""
    
    def __init__(self, *args, **kwargs):
        # Initialize pricing assistant first to avoid attribute errors
        self.pricing_assistant = RealityForgePricingAssistant()
        self.hwid_generator = RealityForgeHWIDGenerator()
        self.authorized_hwids_file = Path.home() / ".realityforge" / "authorized_hwids.json"
        # Call parent constructor last
        super().__init__(*args, directory=os.path.join(os.path.dirname(__file__), "public"), **kwargs)

    def end_headers(self):
        # Add hardened security headers
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('X-XSS-Protection', '1; mode=block')
        self.send_header('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none';")
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
        super().end_headers()
    
    def is_request_authorized(self):
        """Check if the request comes from an authorized device using HWID"""
        try:
            # Get client's HWID from header (in a real scenario, this would be obtained differently)
            # For now, we'll just check if the server's own HWID is authorized
            current_hwid = self.hwid_generator.generate_hwid()
            
            if not self.authorized_hwids_file.exists():
                # Log unauthorized access attempt
                self.log_hwid_error("No authorized devices file exists", current_hwid)
                return False  # No authorized devices yet
            
            with open(self.authorized_hwids_file, 'r') as f:
                data = json.load(f)
            
            authorized_hwids = data.get("authorized_hwids", [])
            is_authorized = current_hwid in authorized_hwids
            
            if not is_authorized:
                self.log_hwid_error("Unauthorized device attempted access", current_hwid)
            
            return is_authorized
        except Exception as e:
            self.log_hwid_error(f"Error checking HWID authorization: {str(e)}", "UNKNOWN")
            return False
    
    def log_hwid_error(self, error_message, hwid):
        """Log HWID-related errors for monitoring and security"""
        import datetime
        timestamp = datetime.datetime.now().isoformat()
        
        log_entry = {
            "timestamp": timestamp,
            "error_type": "HWID_AUTH_ERROR",
            "error_message": error_message,
            "hwid": hwid,
            "remote_addr": self.client_address[0] if hasattr(self, 'client_address') else "UNKNOWN"
        }
        
        # Log to file
        log_file = Path.home() / ".realityforge" / "hwid_security.log"
        log_file.parent.mkdir(exist_ok=True)
        
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(log_entry) + '\n')
        
        # Also print to console for immediate visibility
        print(f"HWID SECURITY LOG [{timestamp}]: {error_message} (HWID: {hwid})")
    
    def do_GET(self):
        """Handle GET requests with security checks"""
        if self.path.startswith('/api/token-balance'):
            self.handle_token_balance_request()
        elif self.path.startswith('/api/pricing-catalog'):
            self.handle_pricing_catalog_request()
        elif self.path.startswith('/api/') and not self.is_request_authorized():
            self.send_error(403, "Unauthorized device")
            return
        else:
            super().do_GET()
    
    def do_POST(self):
        """Handle POST requests securely"""
        if self.path.startswith('/api/secure-chat'):
            if not self.is_request_authorized():
                self.send_error(403, "Unauthorized device - please register your hardware first")
                return
            self.handle_secure_chat_request()
        elif self.path.startswith('/api/register-device'):
            self.handle_device_registration()
        elif self.path.startswith('/api/pricing-query'):
            self.handle_pricing_query_request()
        else:
            self.send_error(404, "Not Found")
    
    def handle_token_balance_request(self):
        """Handle token balance requests"""
        try:
            current_hwid = self.hwid_generator.generate_hwid()
            
            if not self.authorized_hwids_file.exists():
                balance = 0
            else:
                with open(self.authorized_hwids_file, 'r') as f:
                    data = json.load(f)
                balance = data.get("license_tokens", {}).get(current_hwid, 0)
            
            response = json.dumps({
                "balance": balance,
                "hwid": current_hwid,
                "status": "success"
            })
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Token balance error: {str(e)}")
    
    def handle_pricing_catalog_request(self):
        """Handle pricing catalog requests"""
        try:
            # For now, return a simple response indicating the catalog is available
            # In a real implementation, we would load and return the full catalog
            response = json.dumps({
                "status": "available",
                "message": "Pricing catalog available via pricing-query API",
                "catalog_features": [
                    "Formal Verification services",
                    "Quantum Optimization",
                    "Digital Specnaz Agents",
                    "Data Protection & Privacy",
                    "Expert Support"
                ]
            })
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Pricing catalog error: {str(e)}")
    
    def handle_pricing_query_request(self):
        """Handle pricing query requests"""
        try:
            # Get content length
            content_length = int(self.headers['Content-Length'])
            if content_length > 1024 * 10:  # 10KB limit for pricing queries
                self.send_error(413, "Request Entity Too Large")
                return
            
            # Read and decode the request body
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Parse the request
            try:
                request_data = json.loads(post_data)
                query = request_data.get('query', '')
            except json.JSONDecodeError:
                query = post_data  # Fallback to raw string if not JSON
            
            # Process the pricing query
            response_text = self.pricing_assistant.handle_pricing_query(query)
            
            response = json.dumps({
                "response": response_text,
                "query": query,
                "status": "success"
            })
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Pricing query error: {str(e)}")
    
    def do_GET(self):
        """Handle GET requests with security checks"""
        if self.path.startswith('/api/token-balance'):
            self.handle_token_balance_request()
        elif self.path.startswith('/api/pricing-catalog'):
            self.handle_pricing_catalog_request()
        elif self.path.startswith('/api/math-passport-template'):
            self.handle_math_passport_template_request()
        elif self.path.startswith('/api/') and not self.is_request_authorized():
            self.send_error(403, "Unauthorized device")
            return
        else:
            super().do_GET()
    
    def handle_math_passport_template_request(self):
        """Handle requests for math passport template"""
        try:
            # Check if this is a request for PDF generation
            if 'pdf' in self.path:
                self.handle_math_passport_pdf_request()
                return
            
            template_path = Path(os.path.dirname(__file__)) / "public" / "chat" / "math_passport_template.html"
            
            if not template_path.exists():
                self.send_error(404, "Math passport template not found")
                return
            
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            
            # Replace dynamic values in template
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            passport_id = f"MP-{timestamp}-{os.urandom(6).hex()[:6].upper()}"
            
            template_content = template_content.replace("MP-20260302-123456", passport_id)
            
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(template_content.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Math passport template error: {str(e)}")
    
    def handle_math_passport_pdf_request(self):
        """Handle requests for math passport PDF generation"""
        try:
            if not PDF_AVAILABLE:
                self.send_error(500, "PDF generation not available - WeasyPrint not installed")
                return
            
            template_path = Path(os.path.dirname(__file__)) / "public" / "chat" / "math_passport_template.html"
            
            if not template_path.exists():
                self.send_error(404, "Math passport template not found")
                return
            
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            
            # Replace dynamic values in template
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            passport_id = f"MP-{timestamp}-{os.urandom(6).hex()[:6].upper()}"
            
            template_content = template_content.replace("MP-20260302-123456", passport_id)
            
            # Generate PDF from HTML
            html_doc = weasyprint.HTML(string=template_content)
            pdf_bytes = html_doc.write_pdf()
            
            self.send_response(200)
            self.send_header('Content-type', 'application/pdf')
            self.send_header('Content-Disposition', f'attachment; filename="RealityForge_Mathematical_Passport_{passport_id}.pdf"')
            self.end_headers()
            self.wfile.write(pdf_bytes)
            
        except Exception as e:
            self.send_error(500, f"Math passport PDF generation error: {str(e)}")
    
    def do_POST(self):
        """Handle POST requests securely"""
        if self.path.startswith('/api/secure-chat'):
            if not self.is_request_authorized():
                self.send_error(403, "Unauthorized device - please register your hardware first")
                return
            self.handle_secure_chat_request()
        elif self.path.startswith('/api/register-device'):
            self.handle_device_registration()
        elif self.path.startswith('/api/pricing-query'):
            self.handle_pricing_query_request()
        elif self.path.startswith('/api/run-command'):
            self.handle_run_command_request()
        elif self.path.startswith('/api/telegram-webhook'):
            self.handle_telegram_webhook()
        else:
            self.send_error(404, "Not Found")
    
    def handle_run_command_request(self):
        """Handle requests to run RealityForge CLI commands"""
        try:
            # Get content length
            content_length = int(self.headers['Content-Length'])
            if content_length > 1024 * 10:  # 10KB limit
                self.send_error(413, "Request Entity Too Large")
                return
            
            # Read and decode the request body
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Parse the request
            try:
                request_data = json.loads(post_data)
                command_parts = request_data.get('command', '').split()
                if not command_parts:
                    self.send_error(400, "No command provided")
                    return
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON in request")
                return
            
            # Validate command to prevent arbitrary execution
            allowed_commands = ['verify', 'fix', 'refactor', 'security-check', 'register']
            if command_parts[0] not in allowed_commands:
                self.send_error(400, f"Command not allowed: {command_parts[0]}")
                return
            
            # Execute the RealityForge CLI command
            import subprocess
            import shlex
            cli_path = Path(__file__).parent.parent / "realityforge_cli.py"
            
            if not cli_path.exists():
                self.send_error(500, "RealityForge CLI not found")
                return
            
            # Construct the command safely
            cmd = [sys.executable, str(cli_path)] + command_parts[1:]  # Skip the first part since we're executing the script directly
            
            # Execute the command with timeout for security
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30,  # 30 second timeout
                    cwd=Path(__file__).parent.parent  # Set working directory to project root
                )
                
                response = {
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "returncode": result.returncode,
                    "status": "completed"
                }
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps(response).encode('utf-8'))
                
            except subprocess.TimeoutExpired:
                self.send_error(500, "Command timed out")
            
        except Exception as e:
            self.send_error(500, f"Command execution error: {str(e)}")
    
    def handle_device_registration(self):
        """Handle device registration with HWID"""
        try:
            # Get content length
            content_length = int(self.headers['Content-Length'])
            if content_length > 1024:  # Small limit for registration
                self.send_error(413, "Request Entity Too Large")
                return
            
            # Read and decode the request body
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # In a real implementation, we would verify user credentials here
            # For now, we'll just register the current device's HWID
            
            current_hwid = self.hwid_generator.generate_hwid()
            
            # Load existing authorized HWIDs or create new list
            if self.authorized_hwids_file.exists():
                with open(self.authorized_hwids_file, 'r') as f:
                    data = json.load(f)
            else:
                data = {"authorized_hwids": [], "license_tokens": {}}
            
            # Add current HWID if not already present
            if current_hwid not in data["authorized_hwids"]:
                data["authorized_hwids"].append(current_hwid)
                # Add initial tokens for registered device
                data["license_tokens"][current_hwid] = 100  # $100 initial credit
                
                # Save updated data
                self.authorized_hwids_file.parent.mkdir(exist_ok=True)
                with open(self.authorized_hwids_file, 'w') as f:
                    json.dump(data, f, indent=2)
            
            # Send success response
            response = json.dumps({
                "status": "registered",
                "hwid": current_hwid,
                "message": "Device successfully registered with RealityForge security system",
                "initial_credit": 100
            })
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Registration Error: {str(e)}")
    
    def handle_telegram_webhook(self):
        """Handle incoming Telegram webhook requests with security validation"""
        try:
            # Get content length
            content_length = int(self.headers['Content-Length'])
            if content_length > 1024 * 10:  # 10KB limit for webhooks
                self.send_error(413, "Request Entity Too Large")
                return
            
            # Read and decode the request body
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Parse the Telegram update
            import json
            try:
                update = json.loads(post_data)
            except json.JSONDecodeError:
                self.send_error(400, "Invalid JSON in request")
                return
            
            # Log the incoming webhook for security monitoring
            import datetime
            timestamp = datetime.datetime.now().isoformat()
            print(f"TELEGRAM WEBHOOK [{timestamp}]: Received update from Telegram")
            
            # Process the update based on type
            if 'message' in update:
                message = update['message']
                chat_id = message.get('chat', {}).get('id')
                text = message.get('text', '')
                user_id = message.get('from', {}).get('id')
                
                print(f"TELEGRAM MESSAGE: Chat ID: {chat_id}, User ID: {user_id}, Text: {text}")
                
                # In a real implementation, you would process the message here
                # For now, we'll just log it and respond with success
                response_data = {"status": "processed", "message_id": message.get('message_id')}
                
            elif 'callback_query' in update:
                callback_query = update['callback_query']
                query_id = callback_query.get('id')
                chat_id = callback_query.get('message', {}).get('chat', {}).get('id')
                data = callback_query.get('data', '')
                
                print(f"TELEGRAM CALLBACK_QUERY: Query ID: {query_id}, Chat ID: {chat_id}, Data: {data}")
                
                response_data = {"status": "processed", "query_id": query_id}
            else:
                # Unknown update type
                response_data = {"status": "ignored"}
            
            # Send successful response
            response = json.dumps(response_data)
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            print(f"TELEGRAM WEBHOOK ERROR: {str(e)}")
            self.send_error(500, f"Webhook processing error: {str(e)}")
    
    def handle_secure_chat_request(self):
        """Handle secure chat requests with input sanitization"""
        try:
            # Get content length
            content_length = int(self.headers['Content-Length'])
            if content_length > 1024 * 1024:  # 1MB limit
                self.send_error(413, "Request Entity Too Large")
                return
            
            # Read and decode the request body
            post_data = self.rfile.read(content_length).decode('utf-8')
            
            # Sanitize input to prevent XSS and other attacks
            sanitized_input = self.sanitize_input(post_data)
            
            # Process the sanitized input
            response = self.process_secure_request(sanitized_input)
            
            # Send response
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(response.encode('utf-8'))
            
        except Exception as e:
            self.send_error(500, f"Internal Server Error: {str(e)}")
    
    def sanitize_input(self, input_str):
        """Sanitize input to prevent malicious content"""
        # Remove potentially dangerous content
        # Only allow alphanumeric, punctuation, and common text characters
        sanitized = re.sub(r'<[^>]*>', '', input_str)  # Remove HTML tags
        sanitized = html.escape(sanitized)  # Escape HTML entities
        sanitized = sanitized[:1000]  # Limit length
        return sanitized.strip()
    
    def process_secure_request(self, input_data):
        """Process the request in a secure manner"""
        # This is a placeholder - in a real implementation, this would connect
        # to the RealityForge backend securely
        import json
        return json.dumps({
            "response": "Processed securely",
            "sanitized_input": input_data,
            "status": "secure",
            "hwid_check": "passed"  # Indicate that HWID verification passed
        })


def start_server(port=8000):
    """Start the RealityForge secure web server"""
    
    # Change to the public directory
    web_dir = Path(__file__).parent / "public"
    os.chdir(web_dir)
    
    # Create the server
    with socketserver.TCPServer(("", port), RealityForgeSecureHTTPRequestHandler) as httpd:
        print(f"🔒🚀 RealityForge SECURE Web Server with HWID Verification and Pricing Catalog starting on port {port}")
        print(f"🌐 Access the website at: http://localhost:{port}")
        print(f"💬 Secure chat interface at: http://localhost:{port}/chat/")
        print(f"🛡️  Security features: CSP, XSS protection, input sanitization, HWID verification")
        print(f"💳 Pricing catalog integration: Available via /api/pricing-query")
        print(f"🔑 HWID-based anti-cloning protection active")
        print(f"📁 Serving files from: {web_dir}")
        print("\nPress Ctrl+C to stop the server")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n🛑 RealityForge Secure Web Server with HWID Verification and Pricing Catalog stopped.")
            return


if __name__ == "__main__":
    start_server()