"""
A.B.S.O.L.U.T.E. License Server - Two-Factor Authentication
Risk-based 2FA for license activation and suspicious activity

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Security without friction
"""

import hmac
import secrets
from typing import Dict, Optional
from dataclasses import dataclass
import redis.asyncio as redis
import os


@dataclass
class TwoFactorConfig:
    """2FA configuration"""
    sms_enabled: bool = True
    email_enabled: bool = True
    totp_enabled: bool = True  # Time-based OTP
    
    # Code settings
    code_length: int = 6
    code_expiry_seconds: int = 300  # 5 minutes
    max_attempts: int = 3
    
    # Risk thresholds
    low_risk_threshold: float = 0.3
    high_risk_threshold: float = 0.7


class TwoFactorAuthenticator:
    """
    Risk-based Two-Factor Authentication
    
    Triggers 2FA when:
    - New hardware detected
    - Unusual geographic location
    - After license suspension
    - Admin manual trigger
    - Suspicious activity detected
    
    Channels:
    - SMS (Twilio)
    - Email (SendGrid)
    - TOTP (Google Authenticator)
    """
    
    def __init__(
        self,
        config: TwoFactorConfig,
        redis_client: redis.Redis
    ):
        self.config = config
        self.redis = redis_client
        
        # Initialize communication clients
        self.sms_client = None  # Twilio
        self.email_client = None  # SendGrid
        self.totp_clients = {}  # Per-user TOTP secrets
    
    async def should_trigger_2fa(
        self,
        risk_score: float,
        is_new_hardware: bool,
        is_new_location: bool,
        license_suspended: bool
    ) -> bool:
        """
        Determine if 2FA should be triggered
        
        Args:
            risk_score: Overall risk score (0-1)
            is_new_hardware: Unknown hardware ID
            is_new_location: Unusual geographic location
            license_suspended: License was recently suspended
            
        Returns:
            True if 2FA required
        """
        # Always require 2FA for high risk
        if risk_score >= self.config.high_risk_threshold:
            return True
        
        # Require 2FA for new hardware
        if is_new_hardware:
            return True
        
        # Require 2FA for new location
        if is_new_location:
            return True
        
        # Require 2FA after suspension
        if license_suspended:
            return True
        
        # Optional 2FA for medium risk
        if risk_score >= self.config.low_risk_threshold:
            # 50% chance based on risk (SystemRandom — no reason to use
            # the non-cryptographic `random` module in a security module,
            # even for a soft probabilistic gate)
            return secrets.SystemRandom().random() < risk_score
        
        return False
    
    async def send_verification_code(
        self,
        channel: str,  # sms, email, totp
        destination: str,  # phone number or email
        code: Optional[str] = None
    ) -> str:
        """
        Send verification code via specified channel
        
        Args:
            channel: Verification channel (sms/email/totp)
            destination: Phone number or email address
            code: Pre-generated code (for testing)
            
        Returns:
            Verification code (for logging)
        """
        # Generate code if not provided
        if not code:
            code = self._generate_code()
        
        # Store code in Redis
        await self.redis.setex(
            f"2fa_code:{destination}",
            self.config.code_expiry_seconds,
            code
        )
        
        # Reset attempt counter
        await self.redis.set(
            f"2fa_attempts:{destination}",
            0,
            ex=self.config.code_expiry_seconds
        )
        
        # Send via channel
        if channel == "sms" and self.config.sms_enabled:
            await self._send_sms(destination, code)
        elif channel == "email" and self.config.email_enabled:
            await self._send_email(destination, code)
        elif channel == "totp":
            # TOTP doesn't send codes, user generates them
            pass
        
        return code
    
    async def verify_code(
        self,
        destination: str,
        code: str
    ) -> Dict:
        """
        Verify 2FA code
        
        Args:
            destination: Phone number or email
            code: User-provided code
            
        Returns:
            Verification result
        """
        # Check attempt count
        attempts_key = f"2fa_attempts:{destination}"
        attempts = int(await self.redis.get(attempts_key) or 0)
        
        if attempts >= self.config.max_attempts:
            return {
                "success": False,
                "error": "Max attempts exceeded",
                "blocked": True
            }
        
        # Get stored code
        stored_code = await self.redis.get(f"2fa_code:{destination}")
        
        if not stored_code:
            return {
                "success": False,
                "error": "Code expired or not found",
                "blocked": False
            }
        
        # Verify code
        # SEC-01 FIX (2026-08-04 audit): constant-time comparison —
        # `==` on secret-derived strings leaks timing information an
        # attacker can use to guess the code digit-by-digit.
        stored_code_str = (
            stored_code.decode() if isinstance(stored_code, bytes) else stored_code
        )
        if hmac.compare_digest(code, stored_code_str):
            # Success - clear code
            await self.redis.delete(f"2fa_code:{destination}")
            await self.redis.delete(attempts_key)
            
            return {
                "success": True,
                "error": None,
                "blocked": False
            }
        else:
            # Failed - increment attempts
            await self.redis.incr(attempts_key)
            
            return {
                "success": False,
                "error": "Invalid code",
                "attempts_remaining": self.config.max_attempts - attempts - 1,
                "blocked": False
            }
    
    async def setup_totp(self, user_id: str) -> Dict:
        """
        Setup TOTP for user (Google Authenticator)
        
        Returns:
            TOTP secret and QR code URL
        """
        import pyotp
        
        # Generate secret
        secret = pyotp.random_base32()
        
        # Create TOTP URI
        totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=f"A.B.S.O.L.U.T.E.{user_id}",
            issuer_name="A.B.S.O.L.U.T.E."
        )
        
        # Store secret
        await self.redis.set(f"totp_secret:{user_id}", secret)

        # Render QR server-side — never send the provisioning URI
        # (which embeds the raw TOTP secret) to a third-party service.
        # Matches api/routes/auth.py::setup_2fa_totp(), fixed for the
        # same reason 2026-08-03.
        import base64
        import io
        import qrcode

        img = qrcode.make(totp_uri)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qr_data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

        return {
            "secret": secret,
            "uri": totp_uri,
            "qr_code_url": qr_data_url,
        }
    
    async def verify_totp(self, user_id: str, code: str) -> bool:
        """Verify TOTP code"""
        import pyotp
        
        secret = await self.redis.get(f"totp_secret:{user_id}")
        
        if not secret:
            return False
        
        totp = pyotp.TOTP(secret)
        return totp.verify(code, valid_window=1)
    
    def _generate_code(self) -> str:
        """Generate cryptographically secure verification code.

        SEC-01 FIX (2026-08-04 audit): `random.randint()` is a
        Mersenne-Twister PRNG — not cryptographically secure. Its
        internal state can be recovered from ~624 consecutive outputs,
        making 2FA codes predictable. `secrets` uses the OS CSPRNG.
        """
        return ''.join(
            secrets.choice("0123456789") for _ in range(self.config.code_length)
        )
    
    async def _send_sms(self, phone_number: str, code: str):
        """Send SMS via Twilio"""
        try:
            from twilio.rest import Client
            
            if not self.sms_client:
                self.sms_client = Client(
                    os.getenv("TWILIO_ACCOUNT_SID"),
                    os.getenv("TWILIO_AUTH_TOKEN")
                )
            
            self.sms_client.messages.create(
                body=f"Your A.B.S.O.L.U.T.E. verification code is: {code}",
                from_=os.getenv("TWILIO_PHONE_NUMBER"),
                to=phone_number
            )
        except Exception as e:
            # Log error but don't fail
            print(f"SMS sending failed: {e}")
    
    async def _send_email(self, email: str, code: str):
        """Send email via SendGrid"""
        try:
            import sendgrid
            from sendgrid.helpers.mail import Mail
            
            if not self.email_client:
                self.email_client = sendgrid.SendGridAPIClient(
                    api_key=os.getenv("SENDGRID_API_KEY")
                )
            
            message = Mail(
                from_email='noreply@absolute-quantum.com',
                to_emails=email,
                subject='A.B.S.O.L.U.T.E. Verification Code',
                html_content=f'<strong>Your verification code is: {code}</strong>'
            )
            
            self.email_client.send(message)
        except Exception as e:
            # Log error but don't fail
            print(f"Email sending failed: {e}")
