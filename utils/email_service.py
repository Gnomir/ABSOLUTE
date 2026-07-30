# -*- coding: utf-8 -*-
"""
A.B.S.O.L.U.T.E. Email Notification Service

Abstraction layer for transactional emails.
Primary backend: SendGrid (SENDGRID_API_KEY env var).
Fallback: log-only mode for development (always safe to call).

Usage:
    from utils.email_service import email_service

    await email_service.send_welcome(user_email, user_name)
    await email_service.send_subscription_confirmed(user_email, plan, amount)
    await email_service.send_invoice(user_email, invoice_id, pdf_url, amount_cents)
    await email_service.send_low_balance_alert(user_email, balance, threshold)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import os
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

FROM_EMAIL = os.getenv("EMAIL_FROM", "noreply@absolute-quantum.com")
FROM_NAME = os.getenv("EMAIL_FROM_NAME", "A.B.S.O.L.U.T.E. Platform")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "support@absolute-quantum.com")


@dataclass
class EmailMessage:
    to: str
    subject: str
    html_body: str
    text_body: str = ""


class EmailService:
    """
    Transactional email service.

    SendGrid is used when SENDGRID_API_KEY is set.
    In development (no API key), all emails are logged but not sent.
    This guarantees production code never breaks in dev due to missing keys.
    """

    def __init__(self):
        self._api_key = os.getenv("SENDGRID_API_KEY", "")
        self._enabled = bool(self._api_key)
        if not self._enabled:
            logger.info(
                "EmailService: SENDGRID_API_KEY not set — "
                "running in log-only mode. Emails will be logged, not sent."
            )

    async def _send(self, msg: EmailMessage) -> bool:
        """Send an email. Returns True on success, False on failure."""
        if not self._enabled:
            logger.info(
                f"[EMAIL LOG-ONLY] To: {msg.to} | Subject: {msg.subject}"
            )
            return True  # Graceful no-op in development

        try:
            import sendgrid
            from sendgrid.helpers.mail import Mail, Email, To, Content

            sg = sendgrid.SendGridAPIClient(api_key=self._api_key)
            mail = Mail(
                from_email=Email(FROM_EMAIL, FROM_NAME),
                to_emails=To(msg.to),
                subject=msg.subject,
            )
            mail.add_content(Content("text/html", msg.html_body))
            if msg.text_body:
                mail.add_content(Content("text/plain", msg.text_body))

            response = sg.send(mail)
            success = response.status_code in (200, 202)
            if success:
                logger.info(f"Email sent to {msg.to}: {msg.subject}")
            else:
                logger.warning(
                    f"Email to {msg.to} returned status {response.status_code}"
                )
            return success

        except ImportError:
            logger.warning(
                "sendgrid package not installed. "
                "Run: pip install sendgrid"
            )
            return False
        except Exception as e:
            logger.error(f"Failed to send email to {msg.to}: {e}", exc_info=True)
            return False

    # ── Typed email methods ───────────────────────────────────────────────────

    async def send_welcome(self, to_email: str, user_name: str = "") -> bool:
        """Send welcome email after successful registration."""
        name = user_name or to_email.split("@")[0]
        msg = EmailMessage(
            to=to_email,
            subject="Welcome to A.B.S.O.L.U.T.E. Quantum Platform",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#2563eb">Welcome to A.B.S.O.L.U.T.E.</h1>
  <p>Hello {name},</p>
  <p>Your account has been created successfully on the
     <strong>RealityForge Ω-7 MAXIMA</strong> quantum computing platform.</p>
  <h3>Next steps:</h3>
  <ol>
    <li>Add your license key in <a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/settings">Settings</a></li>
    <li>Run your first quantum computation in <a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/compute">Compute</a></li>
    <li>Explore our <a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/analytics">Analytics</a> dashboard</li>
  </ol>
  <hr/>
  <p style="color:#888;font-size:12px">
    60% of all revenue goes to the «Come Back Alive» Foundation (ZSU).<br/>
    {SUPPORT_EMAIL}
  </p>
</div>""",
            text_body=(
                f"Welcome to A.B.S.O.L.U.T.E., {name}!\n\n"
                "Your account is ready. Log in and add your license key to get started.\n\n"
                f"Support: {SUPPORT_EMAIL}"
            ),
        )
        return await self._send(msg)

    async def send_subscription_confirmed(
        self,
        to_email: str,
        plan: str,
        amount_cents: int,
        valid_until: str = "",
    ) -> bool:
        """Send subscription confirmation after payment or admin grant."""
        amount_usd = f"${amount_cents / 100:,.2f}" if amount_cents else "Granted by admin"
        msg = EmailMessage(
            to=to_email,
            subject=f"Subscription confirmed: {plan.capitalize()} Plan",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#16a34a">✅ Subscription Confirmed</h1>
  <p>Your <strong>{plan.capitalize()}</strong> plan is now active.</p>
  <table style="border-collapse:collapse;width:100%">
    <tr><td style="padding:8px;border:1px solid #e5e7eb"><strong>Plan</strong></td>
        <td style="padding:8px;border:1px solid #e5e7eb">{plan.capitalize()}</td></tr>
    <tr><td style="padding:8px;border:1px solid #e5e7eb"><strong>Amount</strong></td>
        <td style="padding:8px;border:1px solid #e5e7eb">{amount_usd}</td></tr>
    <tr><td style="padding:8px;border:1px solid #e5e7eb"><strong>Valid Until</strong></td>
        <td style="padding:8px;border:1px solid #e5e7eb">{valid_until or 'See dashboard'}</td></tr>
  </table>
  <p><a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard">Go to Dashboard →</a></p>
  <hr/>
  <p style="color:#888;font-size:12px">
    60% of all revenue goes to the «Come Back Alive» Foundation (ZSU).<br/>
    {SUPPORT_EMAIL}
  </p>
</div>""",
        )
        return await self._send(msg)

    async def send_invoice(
        self,
        to_email: str,
        invoice_id: str,
        amount_cents: int,
        pdf_url: Optional[str] = None,
        currency: str = "usd",
    ) -> bool:
        """Send invoice notification after payment."""
        amount = f"${amount_cents / 100:,.2f} {currency.upper()}"
        pdf_link = (
            f'<p><a href="{pdf_url}">📄 Download Invoice PDF</a></p>'
            if pdf_url else ""
        )
        msg = EmailMessage(
            to=to_email,
            subject=f"Invoice #{invoice_id[:8]} — {amount}",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#2563eb">Invoice #{invoice_id[:8]}</h1>
  <p>Amount: <strong>{amount}</strong></p>
  <p>Status: <strong style="color:#16a34a">Paid</strong></p>
  {pdf_link}
  <hr/>
  <p style="color:#888;font-size:12px">{SUPPORT_EMAIL}</p>
</div>""",
        )
        return await self._send(msg)

    async def send_payment_failed(
        self,
        to_email: str,
        invoice_id: str,
        amount_cents: int,
        currency: str = "usd",
        retry_date: str = "",
    ) -> bool:
        """Send notification when a Stripe payment attempt fails."""
        amount = f"${amount_cents / 100:,.2f} {currency.upper()}"
        retry_info = (
            f"<p>Next retry: <strong>{retry_date}</strong></p>"
            if retry_date else
            "<p>Stripe will automatically retry this payment.</p>"
        )
        msg = EmailMessage(
            to=to_email,
            subject=f"⚠️ Payment failed — invoice #{invoice_id[:8]}",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#dc2626">⚠️ Payment Failed</h1>
  <p>We were unable to process your payment of <strong>{amount}</strong>
     (invoice #{invoice_id[:8]}).</p>
  {retry_info}
  <p>To avoid service interruption, please update your payment method:</p>
  <p><a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/billing"
        style="background:#2563eb;color:#fff;padding:10px 20px;text-decoration:none;border-radius:6px">
    Update Payment Method →
  </a></p>
  <hr/>
  <p style="color:#888;font-size:12px">
    Questions? Contact us at <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>
  </p>
</div>""",
            text_body=(
                f"Payment failed: {amount} (invoice #{invoice_id[:8]}).\n"
                "Please update your payment method at your billing dashboard.\n\n"
                f"Support: {SUPPORT_EMAIL}"
            ),
        )
        return await self._send(msg)

    async def send_low_balance_alert(
        self,
        to_email: str,
        balance: int,
        threshold: int,
    ) -> bool:
        """Send alert when Quantum Credits balance is low."""
        msg = EmailMessage(
            to=to_email,
            subject=f"⚠️ Low Quantum Credits: {balance} QC remaining",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#d97706">⚠️ Low Balance Alert</h1>
  <p>Your Quantum Credits balance is <strong>{balance} QC</strong>
     (threshold: {threshold} QC).</p>
  <p>Top up now to avoid service interruption:</p>
  <p><a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/billing"
        style="background:#2563eb;color:#fff;padding:10px 20px;text-decoration:none;border-radius:6px">
    Add Credits →
  </a></p>
  <hr/>
  <p style="color:#888;font-size:12px">{SUPPORT_EMAIL}</p>
</div>""",
        )
        return await self._send(msg)

    async def send_expiry_warning(
        self,
        to_email: str,
        days_remaining: int,
        expires_at: str,
    ) -> bool:
        """Send warning N days before license/subscription expires."""
        msg = EmailMessage(
            to=to_email,
            subject=f"⚠️ Your subscription expires in {days_remaining} days",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#d97706">Subscription Expiry Warning</h1>
  <p>Your A.B.S.O.L.U.T.E. subscription expires on
     <strong>{expires_at}</strong> ({days_remaining} days remaining).</p>
  <p><a href="{os.getenv('WEB_URL','http://localhost:3000')}/dashboard/billing"
        style="background:#2563eb;color:#fff;padding:10px 20px;text-decoration:none;border-radius:6px">
    Renew Now →
  </a></p>
  <hr/>
  <p style="color:#888;font-size:12px">{SUPPORT_EMAIL}</p>
</div>""",
        )
        return await self._send(msg)

    async def send_password_changed(self, to_email: str) -> bool:
        """Security notification after password change."""
        msg = EmailMessage(
            to=to_email,
            subject="🔒 Password changed on your A.B.S.O.L.U.T.E. account",
            html_body=f"""
<div style="font-family:sans-serif;max-width:600px;margin:0 auto">
  <h1 style="color:#2563eb">Password Changed</h1>
  <p>Your password was successfully changed.</p>
  <p>If you did not make this change, contact us immediately at
     <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>.</p>
</div>""",
        )
        return await self._send(msg)


# Process-wide singleton — import and use directly
email_service = EmailService()
