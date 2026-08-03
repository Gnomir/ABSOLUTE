#!/usr/bin/env python3
"""
REALITYFORGE Ω-7 MAXIMA - A.B.S.O.L.U.T.E.
Authentication & Cloud Manager

Handles user authentication, JWT tokens, and cloud operations.
"""

import json
import hashlib
import platform
import secrets
import httpx
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict


@dataclass
class UserProfile:
    """User profile data"""
    email: str
    name: str
    company: Optional[str] = None
    role: Optional[str] = None
    plan: str = "free"  # free, pro, enterprise
    api_key: Optional[str] = None
    created_at: Optional[str] = None


class AuthManager:
    """
    Authentication and authorization manager
    
    Features:
    - Local authentication
    - Cloud authentication (JWT)
    - API key management
    - Hardware fingerprinting
    - Session management
    """
    
    def __init__(self, db):
        """
        Initialize auth manager
        
        Args:
            db: LocalDatabase instance
        """
        self.db = db
        self.current_user: Optional[UserProfile] = None
        self.session_token: Optional[str] = None
        
        # Load current session
        self._load_session()
    
    # =========================================================================
    # HARDWARE FINGERPRINTING
    # =========================================================================
    
    @staticmethod
    def get_hardware_fingerprint() -> str:
        """
        Generate unique hardware fingerprint
        
        Combines:
        - Machine ID
        - CPU info
        - MAC address (if available)
        """
        components = []
        
        # Machine ID
        try:
            machine_id = platform.machine()
            components.append(machine_id)
        except Exception:
            pass
        
        # Node name
        try:
            node = platform.node()
            components.append(node)
        except Exception:
            pass
        
        # Processor info
        try:
            processor = platform.processor()
            components.append(processor)
        except Exception:
            pass
        
        # Platform
        components.append(platform.platform())
        
        # Create hash
        fingerprint_str = "|".join(components)
        fingerprint = hashlib.sha256(
            fingerprint_str.encode()
        ).hexdigest()
        
        return fingerprint
    
    # =========================================================================
    # LOCAL AUTHENTICATION
    # =========================================================================
    
    def register_local(self, email: str, name: str,
                      company: Optional[str] = None) -> UserProfile:
        """Register new local user"""
        # Generate API key
        api_key = self._generate_api_key()
        
        # Create profile
        profile = UserProfile(
            email=email,
            name=name,
            company=company,
            plan="free",
            api_key=api_key,
            created_at=datetime.now().isoformat()
        )
        
        # Save to database
        self.db.set_config("user_profile", asdict(profile))
        self.db.set_config("hardware_fingerprint",
                          self.get_hardware_fingerprint())
        
        # Set as current user
        self.current_user = profile
        
        return profile
    
    def login_local(self) -> Optional[UserProfile]:
        """Login with stored credentials"""
        profile_data = self.db.get_config("user_profile")
        
        if profile_data:
            self.current_user = UserProfile(**profile_data)
            return self.current_user
        
        return None
    
    def get_user(self) -> Optional[UserProfile]:
        """Get current user profile"""
        return self.current_user
    
    def update_plan(self, plan: str):
        """Update user plan"""
        if self.current_user:
            self.current_user.plan = plan
            self.db.set_config(
                "user_profile",
                asdict(self.current_user)
            )
    
    # =========================================================================
    # CLOUD AUTHENTICATION
    # =========================================================================
    
    def cloud_login(self, email: str, password: str,
                   server_url: str = "https://api.realityforge.com"
                   ) -> Dict[str, Any]:
        """
        Login to cloud service with REAL HTTP authentication
        
        Features:
        - HTTP POST to auth server
        - Retry logic (3 attempts)
        - Hardware fingerprint binding
        - Error handling
        
        Args:
            email: User email
            password: User password
            server_url: Auth server URL
            
        Returns:
            Token data (access_token, refresh_token, user info)
            
        Raises:
            httpx.HTTPError: If login fails
        """
        # Hardware fingerprint for device binding
        hardware_fingerprint = self.get_hardware_fingerprint()
        
        # Retry logic (3 attempts)
        max_retries = 3
        last_error = None
        
        for attempt in range(max_retries):
            try:
                # Make HTTP POST request to auth server
                with httpx.Client(timeout=10.0) as client:
                    response = client.post(
                        f"{server_url}/auth/login",
                        json={
                            "email": email,
                            "password": password,
                            "hardware_fingerprint": hardware_fingerprint
                        },
                        headers={
                            "Content-Type": "application/json",
                            "User-Agent": "A.B.S.O.L.U.T.E./1.0"
                        }
                    )
                    response.raise_for_status()
                    token_data = response.json()
                    
                    # Validate response format
                    if "access_token" not in token_data:
                        raise ValueError(
                            "Invalid server response: "
                            "missing access_token"
                        )
                    
                    break  # Success!
                    
            except httpx.ConnectError as e:
                last_error = e
                print(
                    f"Cloud login attempt {attempt + 1}/{max_retries} "
                    f"failed: {e}"
                )
                if attempt < max_retries - 1:
                    import time
                    time.sleep(1 * (attempt + 1))  # Exponential backoff
                    
            except httpx.TimeoutException as e:
                last_error = e
                print(f"Login timeout (attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(2 * (attempt + 1))
                    
            except httpx.HTTPStatusError as e:
                # Server returned error (4xx, 5xx)
                raise ValueError(
                    f"Authentication failed: {e.response.status_code} - "
                    f"{e.response.text}"
                ) from e
                
        else:
            # All retries failed
            raise ConnectionError(
                f"Cloud login failed after {max_retries} attempts: "
                f"{last_error}"
            )
        
        # Save tokens securely
        self.db.save_credential(
            service="realityforge_cloud",
            api_key=token_data["access_token"],
            api_secret=token_data.get("refresh_token", ""),
            expires_at=datetime.now() + timedelta(
                seconds=token_data.get("expires_in", 3600)
            )
        )
        
        # Update session
        self.session_token = token_data["access_token"]
        self._save_session()
        
        return token_data
    
    def cloud_logout(self):
        """Logout from cloud service"""
        self.db.delete_credential("realityforge_cloud")
        self.session_token = None
        self._clear_session()
    
    def cloud_status(self) -> Dict[str, Any]:
        """Check cloud authentication status"""
        credentials = self.db.get_credential("realityforge_cloud")
        
        if not credentials:
            return {
                "authenticated": False,
                "message": "Not logged in"
            }
        
        expires_at = datetime.fromisoformat(credentials['expires_at'])
        is_expired = datetime.now() > expires_at
        
        return {
            "authenticated": not is_expired,
            "expires_at": credentials['expires_at'],
            "is_expired": is_expired,
            "message": "Expired" if is_expired else "Active"
        }
    
    def get_cloud_token(self) -> Optional[str]:
        """Get valid cloud token"""
        status = self.cloud_status()
        
        if not status["authenticated"]:
            return None
        
        credentials = self.db.get_credential("realityforge_cloud")
        return credentials['api_key'] if credentials else None
    
    # =========================================================================
    # SESSION MANAGEMENT
    # =========================================================================
    
    def _save_session(self):
        """Save session to database"""
        session_data = {
            "session_token": self.session_token,
            "created_at": datetime.now().isoformat()
        }
        self.db.set_config("current_session", session_data)
    
    def _load_session(self):
        """Load session from database"""
        session_data = self.db.get_config("current_session")
        
        if session_data:
            self.session_token = session_data.get("session_token")
    
    def _clear_session(self):
        """Clear session data"""
        self.db.set_config("current_session", None)
    
    # =========================================================================
    # API KEY MANAGEMENT
    # =========================================================================
    
    @staticmethod
    def _generate_api_key() -> str:
        """Generate secure API key"""
        return f"rf_{secrets.token_urlsafe(32)}"
    
    @staticmethod
    def _generate_token() -> str:
        """Generate JWT-like token (mock)"""
        header = secrets.token_urlsafe(16)
        payload = secrets.token_urlsafe(32)
        signature = secrets.token_urlsafe(16)
        return f"{header}.{payload}.{signature}"
    
    def regenerate_api_key(self) -> str:
        """Regenerate API key"""
        if self.current_user:
            new_key = self._generate_api_key()
            self.current_user.api_key = new_key
            self.db.set_config(
                "user_profile",
                asdict(self.current_user)
            )
            return new_key
        raise ValueError("No user logged in")
    
    # =========================================================================
    # LICENSE MANAGEMENT
    # =========================================================================
    
    def validate_license(self, license_key: str) -> bool:
        """
        Validate license key
        
        Format: ABS-{TIER}-{YEAR}-{UNIQUE_ID}
        Examples:
          - ABS-STR-2026-A7F3C9E2  (Starter)
          - ABS-PRO-2026-B8G4D0F3  (Professional)
          - ABS-ENT-2026-C9H5E1G4  (Enterprise)
          - ABS-ULT-2026-D0I6F2H5  (Unlimited)
        
        Valid Tiers: STR, PRO, ENT, ULT
        """
        # Format validation
        parts = license_key.split("-")
        if len(parts) != 4:
            return False
        
        # Check prefix
        if parts[0] != "ABS":
            return False
        
        # Check tier
        valid_tiers = {"STR", "PRO", "ENT", "ULT"}
        if parts[1] not in valid_tiers:
            return False
        
        # Check year (4 digits)
        year = parts[2]
        if not year.isdigit() or len(year) != 4:
            return False
        
        # Check unique ID (alphanumeric, 8 chars)
        unique_id = parts[3]
        if not unique_id.isalnum() or len(unique_id) != 8:
            return False
        
        # Save license
        self.db.set_config("license_key", license_key)
        self.db.set_config(
            "license_validated_at",
            datetime.now().isoformat()
        )
        
        return True
    
    def get_license_info(self) -> Dict[str, Any]:
        """Get license information"""
        license_key = self.db.get_config("license_key")
        validated_at = self.db.get_config("license_validated_at")
        
        return {
            "has_license": license_key is not None,
            "license_key": license_key,
            "validated_at": validated_at
        }
    
    # =========================================================================
    # TRIAL MODE
    # =========================================================================
    
    def start_trial(self, days: int = 14) -> Dict[str, Any]:
        """Start trial period"""
        trial_start = datetime.now()
        trial_end = trial_start + timedelta(days=days)
        
        self.db.set_config("trial_start", trial_start.isoformat())
        self.db.set_config("trial_end", trial_end.isoformat())
        self.db.set_config("trial_active", True)
        
        return {
            "trial_start": trial_start.isoformat(),
            "trial_end": trial_end.isoformat(),
            "days_remaining": days
        }
    
    def check_trial_status(self) -> Dict[str, Any]:
        """Check trial status"""
        trial_active = self.db.get_config("trial_active", False)
        
        if not trial_active:
            return {
                "active": False,
                "message": "No trial found"
            }
        
        trial_end = datetime.fromisoformat(
            self.db.get_config("trial_end")
        )
        now = datetime.now()
        
        if now > trial_end:
            return {
                "active": False,
                "expired": True,
                "message": "Trial expired"
            }
        
        days_remaining = (trial_end - now).days
        
        return {
            "active": True,
            "expired": False,
            "days_remaining": days_remaining,
            "expires_at": trial_end.isoformat()
        }
