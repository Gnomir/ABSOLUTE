# -*- coding: utf-8 -*-
"""
Unit tests -- api/routes/guest_services.py (K-308, 19.09.2026)

Covers the zero-registration "pay for one service, get an account"
flow: catalog listing, dev-mode purchase (no Stripe key configured,
same fallback as api/routes/credits.py), auto-registration only when
the email is genuinely new, and the generated password's compliance
with auth.py::RegisterRequest.validate_password's exact rule.
"""
import asyncio
import string
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import BackgroundTasks, HTTPException

PACKAGES_DATA = [
    {"id": "svc_screening_cert", "name": "Скринінг + сертифікат", "credits": 20,
     "price_usd": 5.0, "price_per_call_usd": 0.25, "validity_days": 90,
     "best_for": "Один реальний прогін скринінгу з сертифікатом"},
    {"id": "svc_admet", "name": "ADMET-аналіз", "credits": 5,
     "price_usd": 1.0, "price_per_call_usd": 0.2, "validity_days": 90,
     "best_for": "Прогноз ADMET для однієї сполуки"},
]


class TestServicesCatalog:
    @pytest.mark.asyncio
    async def test_catalog_returns_real_packages(self):
        from api.routes.guest_services import services_catalog
        with patch("api.routes.guest_services.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            result = await services_catalog()
        assert result["packages"] == PACKAGES_DATA


class TestGuestPurchase:
    @pytest.mark.asyncio
    async def test_new_email_auto_registers_with_compliant_password(self):
        from api.routes.guest_services import guest_purchase, GuestPurchaseRequest

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = None  # new account
        bg = BackgroundTasks()

        with patch("api.routes.guest_services.get_packages", AsyncMock(return_value=PACKAGES_DATA)), \
             patch("api.routes.guest_services.add_credits", AsyncMock(return_value=20)), \
             patch("api.middleware.jwt_auth.get_auth_manager", return_value=mock_auth), \
             patch.dict("os.environ", {"STRIPE_SECRET_KEY": ""}):
            result = await guest_purchase(
                GuestPurchaseRequest(email="new.lab@pharma.example", package_id="svc_screening_cert"),
                bg,
            )

        assert result["new_account"] is True
        assert result["credits_added"] == 20
        assert result["mode"] == "dev"

        mock_auth.register_user.assert_called_once()
        called_email, called_password = mock_auth.register_user.call_args.args[:2]
        assert called_email == "new.lab@pharma.example"

        # Same policy as auth.py::RegisterRequest.validate_password.
        assert len(called_password) >= 12
        assert any(c.isupper() for c in called_password)
        assert any(c.isdigit() for c in called_password)
        assert any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in called_password)

        # The account-creation email must actually be queued, not just logged.
        queued_funcs = [t.func.__name__ for t in bg.tasks]
        assert "send_guest_account_created" in queued_funcs

    @pytest.mark.asyncio
    async def test_existing_email_does_not_reregister_or_touch_password(self):
        from api.routes.guest_services import guest_purchase, GuestPurchaseRequest

        mock_auth = MagicMock()
        mock_auth._get_user_hash.return_value = "existing-hash"  # already a real account
        bg = BackgroundTasks()

        with patch("api.routes.guest_services.get_packages", AsyncMock(return_value=PACKAGES_DATA)), \
             patch("api.routes.guest_services.add_credits", AsyncMock(return_value=45)), \
             patch("api.middleware.jwt_auth.get_auth_manager", return_value=mock_auth), \
             patch.dict("os.environ", {"STRIPE_SECRET_KEY": ""}):
            result = await guest_purchase(
                GuestPurchaseRequest(email="returning@pharma.example", package_id="svc_admet"),
                bg,
            )

        assert result["new_account"] is False
        mock_auth.register_user.assert_not_called()
        # No account-creation email for a returning customer -- they
        # already know their password.
        queued_funcs = [t.func.__name__ for t in bg.tasks]
        assert "send_guest_account_created" not in queued_funcs

    @pytest.mark.asyncio
    async def test_unknown_package_404s(self):
        from api.routes.guest_services import guest_purchase, GuestPurchaseRequest

        with patch("api.routes.guest_services.get_packages", AsyncMock(return_value=PACKAGES_DATA)):
            with pytest.raises(HTTPException) as exc_info:
                await guest_purchase(
                    GuestPurchaseRequest(email="x@example.com", package_id="not_real"),
                    BackgroundTasks(),
                )
        assert exc_info.value.status_code == 404

    def test_invalid_email_rejected_by_validator(self):
        from api.routes.guest_services import GuestPurchaseRequest
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            GuestPurchaseRequest(email="not-an-email", package_id="svc_admet")


class TestGeneratedPassword:
    def test_meets_policy_across_many_generations(self):
        """Generated by construction, but verified empirically across many
        draws too -- guards against a subtle off-by-one in the character
        pools ever silently breaking the guarantee."""
        from api.routes.guest_services import _generate_secure_password
        specials = set("!@#$%^&*()_+-=[]{}|;:,.<>?")
        for _ in range(200):
            pw = _generate_secure_password()
            assert len(pw) >= 12
            assert any(c.isupper() for c in pw)
            assert any(c.isdigit() for c in pw)
            assert any(c in specials for c in pw)
            assert all(c in string.printable for c in pw)
