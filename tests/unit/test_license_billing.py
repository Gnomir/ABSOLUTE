# -*- coding: utf-8 -*-
"""
Billing tests for license_server

Covers:
- billing.py stub module structure
- Billing router disabled in main.py (FUNC-001)
- Subscription model schema validation

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
"""

import pytest


# ── Billing Module Structure Tests ───────────────────────────────────────────

class TestBillingModuleStructure:
    """FUNC-001: billing.py is a stub — router should be disabled."""

    def test_billing_module_exists(self):
        """billing.py module should exist and be importable."""
        from license_server.routes import billing
        assert billing is not None

    def test_billing_router_defined(self):
        """billing module should have a router attribute."""
        from license_server.routes import billing
        assert hasattr(billing, 'router')

    def test_billing_router_is_api_router(self):
        """billing router should be a FastAPI APIRouter."""
        from fastapi import APIRouter
        from license_server.routes import billing
        assert isinstance(billing.router, APIRouter)


# ── Billing Router Disabled Tests ────────────────────────────────────────────

class TestBillingRouterDisabled:
    """FUNC-001: Billing router should NOT be registered in main.py."""

    def test_billing_not_in_app_routes(self):
        """Billing routes should not be registered in the app."""
        from license_server.main import app
        billing_paths = [
            getattr(route, 'path', '') for route in app.routes
            if 'billing' in getattr(route, 'path', '')
        ]
        assert len(billing_paths) == 0, (
            f"Billing routes should be disabled but found: {billing_paths}"
        )


# ── Subscription Schema Tests ────────────────────────────────────────────────

class TestSubscriptionSchema:
    """Verify subscription table schema matches expected billing fields."""

    def test_init_db_creates_subscriptions_table(self):
        """init_db.py should create a subscriptions table."""
        import inspect
        from license_server.init_db import initialize_database
        source = inspect.getsource(initialize_database)
        assert "subscriptions" in source.lower()
        assert "stripe_customer_id" in source
        assert "stripe_subscription_id" in source

    def test_subscription_fields_present(self):
        """Subscriptions table should have required billing fields."""
        import inspect
        from license_server.init_db import initialize_database
        source = inspect.getsource(initialize_database)
        required_fields = [
            "plan_tier",
            "billing_cycle",
            "amount_cents",
            "currency",
            "status",
            "current_period_start",
            "current_period_end",
        ]
        for field in required_fields:
            assert field in source, f"Missing subscription field: {field}"
