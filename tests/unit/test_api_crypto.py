# -*- coding: utf-8 -*-
"""
Tests for api/routes/crypto.py — Crypto API endpoints

Validates:
- All 7 crypto endpoints respond correctly
- Request validation
- Response structure

Uses a lightweight FastAPI app with only the crypto router mounted,
avoiding the full gateway import chain (kernel, psutil, db, redis).
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a lightweight test client with only the crypto router."""
    from api.routes.crypto import router as crypto_router

    app = FastAPI()
    app.include_router(crypto_router, prefix="/api/v1/crypto")
    return TestClient(app)


class TestCryptoNISTFIPS:
    """POST /api/v1/crypto/nist-fips"""

    def test_default_request(self, client):
        resp = client.post("/api/v1/crypto/nist-fips", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert "standards" in data
        assert "amplitude_context" in data

    def test_specific_standard(self, client):
        resp = client.post("/api/v1/crypto/nist-fips", json={"standard": "FIPS 203"})
        assert resp.status_code == 200
        data = resp.json()
        assert "FIPS 203" in data["standards"]

    def test_custom_qubits(self, client):
        resp = client.post("/api/v1/crypto/nist-fips", json={"qubits": 512})
        assert resp.status_code == 200
        data = resp.json()
        assert data["amplitude_context"]["N"] == 512


class TestCryptoCertVerify:
    """POST /api/v1/crypto/cert-verify"""

    def test_default_request(self, client):
        resp = client.post("/api/v1/crypto/cert-verify", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["cert_type"] == "quality"
        assert data["verification_ok"] is True

    def test_sentinel_cert(self, client):
        resp = client.post("/api/v1/crypto/cert-verify", json={"cert_type": "sentinel"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["cert_type"] == "sentinel"
        assert data["layers"] == 7

    def test_firmware_cert(self, client):
        resp = client.post("/api/v1/crypto/cert-verify", json={"cert_type": "firmware"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["verification_ok"] is True


class TestCryptoPUF:
    """POST /api/v1/crypto/puf"""

    def test_default_request(self, client):
        resp = client.post("/api/v1/crypto/puf", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["chip_id"] == "stm32h743"
        assert len(data["puf_map"]) == 8

    def test_custom_params(self, client):
        resp = client.post("/api/v1/crypto/puf", json={
            "seed": "CAFEBABE", "chip_id": "nrf52", "count": 4
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["chip_id"] == "nrf52"
        assert len(data["puf_map"]) == 4


class TestCryptoFingerprint:
    """POST /api/v1/crypto/fingerprint"""

    def test_default_request(self, client):
        resp = client.post("/api/v1/crypto/fingerprint", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["sentinel"] == "math-invariant"
        assert data["paper"] == 14

    def test_shor_sentinel(self, client):
        resp = client.post("/api/v1/crypto/fingerprint", json={"sentinel": "shor"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["paper"] == 20


class TestCryptoKeyExchange:
    """POST /api/v1/crypto/key-exchange"""

    def test_default_request(self, client):
        resp = client.post("/api/v1/crypto/key-exchange", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["algorithm"] == "ml-kem"
        assert "alice" in data
        assert "bob" in data
        assert "shared_secret" in data

    def test_x25519(self, client):
        resp = client.post("/api/v1/crypto/key-exchange", json={"algorithm": "x25519"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["algorithm"] == "x25519"


class TestCryptoSignature:
    """POST /api/v1/crypto/signature"""

    def test_sign_default(self, client):
        resp = client.post("/api/v1/crypto/signature", json={
            "action": "sign", "message": "Test", "algorithm": "ml-dsa"
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["action"] == "sign"
        assert "signature" in data
        assert data["verified"] is True

    def test_verify(self, client):
        # First sign
        sign_resp = client.post("/api/v1/crypto/signature", json={
            "action": "sign", "message": "Test"
        })
        sign_data = sign_resp.json()

        # Then verify
        verify_resp = client.post("/api/v1/crypto/signature", json={
            "action": "verify", "message": "Test",
            "signature": sign_data["signature"],
        })
        assert verify_resp.status_code == 200


class TestCryptoStatus:
    """GET /api/v1/crypto/status"""

    def test_status(self, client):
        resp = client.get("/api/v1/crypto/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "module" in data
        assert "capabilities" in data
