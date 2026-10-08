"""
Tests for license_server/receipt_registry.py (ReceiptAnchorRegistry) and
the /blockchain/anchor-receipt + /blockchain/verify-receipt/{hash} endpoints
in api/routes/blockchain.py.

No real Polygon RPC/private key is ever used here -- web3/Account/Contract
are mocked, mirroring how the rest of the project tests blockchain-adjacent
code without live network calls.
"""
import re
from unittest.mock import MagicMock, AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from license_server.receipt_registry import (
    ReceiptAnchorRegistry,
    SMART_CONTRACT_CODE,
)


VALID_RECEIPT_HASH = "a" * 64
VALID_RECEIPT_HASH_0X = "0x" + "b" * 64


class TestReceiptAnchorRegistryInit:
    # 2026-08-19: __init__ correctly falls back to os.getenv(...) when
    # private_key/contract_address are None (real config-via-env behavior,
    # not a bug) -- but that means these "unconfigured" tests are only
    # actually testing the unconfigured case if POLYGON_PRIVATE_KEY /
    # RECEIPT_REGISTRY_CONTRACT are genuinely absent from the environment.
    # After this session's real Amoy testnet deployment, .env has both set
    # for real -- discovered live when this test started failing only when
    # run alongside test_pharma_discovery.py (whose app creation triggers
    # load_dotenv()). monkeypatch.delenv guarantees isolation regardless of
    # what the developer's own .env happens to contain.
    def test_unconfigured_registry_has_no_contract(self, monkeypatch):
        monkeypatch.delenv("POLYGON_PRIVATE_KEY", raising=False)
        monkeypatch.delenv("RECEIPT_REGISTRY_CONTRACT", raising=False)
        registry = ReceiptAnchorRegistry(
            rpc_url="http://localhost:8545",
            private_key=None,
            contract_address=None,
        )
        assert registry.contract is None
        assert registry.account is None

    def test_configured_registry_builds_contract(self, monkeypatch):
        monkeypatch.delenv("POLYGON_PRIVATE_KEY", raising=False)
        registry = ReceiptAnchorRegistry(
            rpc_url="http://localhost:8545",
            private_key=None,
            contract_address="0x" + "1" * 40,
        )
        # web3 is a real dependency (installed this session) -- Web3() with
        # an HTTPProvider constructs successfully without a live connection,
        # and .eth.contract(...) only needs a valid address + ABI, no RPC call.
        assert registry.contract is not None
        assert registry.account is None  # no private_key supplied


class TestReceiptAnchorRegistryAbiMatchesContract:
    def test_hand_written_abi_functions_are_subset_of_compiled_contract(self):
        """
        Real compile (not mocked) -- proves the Solidity source is valid AND
        that every function name the Python module calls actually exists in
        the compiled contract. `anchors` (the auto-generated public-mapping
        getter) is intentionally excluded from the hand-written ABI since
        the module never calls it (verifyAnchor covers the same lookup).
        """
        solcx = pytest.importorskip("solcx")
        from solcx import compile_source, install_solc

        install_solc("0.8.19")
        compiled = compile_source(
            SMART_CONTRACT_CODE, output_values=["abi"], solc_version="0.8.19"
        )
        _, iface = next(iter(compiled.items()))
        compiled_fn_names = {x["name"] for x in iface["abi"] if x["type"] == "function"}

        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address=None)
        manual_fn_names = {
            x["name"] for x in registry._get_contract_abi() if x["type"] == "function"
        }

        assert manual_fn_names <= compiled_fn_names
        assert manual_fn_names == {"anchorReceipt", "verifyAnchor"}


class TestAnchorReceipt:
    @pytest.mark.asyncio
    async def test_raises_when_not_configured(self, monkeypatch):
        monkeypatch.delenv("RECEIPT_REGISTRY_CONTRACT", raising=False)
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address=None)
        with pytest.raises(RuntimeError, match="Blockchain not configured"):
            await registry.anchor_receipt(VALID_RECEIPT_HASH, "pharma_admet")

    @pytest.mark.asyncio
    async def test_rejects_wrong_length_hash(self):
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.account = MagicMock()
        with pytest.raises(ValueError, match="32-byte"):
            await registry.anchor_receipt("deadbeef", "pharma_admet")

    @pytest.mark.asyncio
    async def test_builds_and_sends_transaction(self):
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.account = MagicMock(address="0xabc")
        registry.web3 = MagicMock()
        registry.web3.eth.get_transaction_count.return_value = 5
        registry.web3.eth.gas_price = 1_000_000_000
        # Real HexBytes.hex() (the installed web3/hexbytes version) returns
        # WITHOUT a "0x" prefix -- mocking it with the prefix already baked
        # in let a real formatting bug (missing "0x" in the returned
        # tx_hash) stay hidden behind a green test. See receipt_registry.py.
        registry.web3.eth.wait_for_transaction_receipt.return_value = MagicMock(
            status=1, transactionHash=MagicMock(hex=lambda: "f" * 64)
        )
        registry.account.sign_transaction.return_value = MagicMock(raw_transaction=b"signed")

        fn = MagicMock()
        fn.estimate_gas.return_value = 90_000
        fn.build_transaction.return_value = {"nonce": 5}
        registry.contract = MagicMock()
        registry.contract.functions.anchorReceipt.return_value = fn

        tx_hash = await registry.anchor_receipt(VALID_RECEIPT_HASH, "pharma_admet")

        assert tx_hash == "0x" + "f" * 64
        registry.contract.functions.anchorReceipt.assert_called_once()
        called_args = registry.contract.functions.anchorReceipt.call_args[0]
        assert called_args[0] == bytes.fromhex(VALID_RECEIPT_HASH)
        assert called_args[1] == "pharma_admet"

    @pytest.mark.asyncio
    async def test_raises_valueerror_when_already_anchored(self):
        """2026-08-19: live-verified on Polygon Amoy -- a duplicate
        receipt_hash makes estimate_gas() itself raise ContractLogicError
        (the contract's require(!exists) reverts during simulation, before
        any real transaction/gas is spent). Must surface as ValueError
        (distinguishable from RuntimeError's "not configured"/generic
        failures), so api/routes/blockchain.py can return 409, not 500."""
        from web3.exceptions import ContractLogicError

        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.account = MagicMock(address="0xabc")
        registry.web3 = MagicMock()
        registry.contract = MagicMock()
        registry.contract.functions.anchorReceipt.return_value.estimate_gas.side_effect = (
            ContractLogicError("execution reverted: Receipt already anchored")
        )

        with pytest.raises(ValueError, match="already anchored"):
            await registry.anchor_receipt(VALID_RECEIPT_HASH, "pharma_admet")

    @pytest.mark.asyncio
    async def test_raises_when_tx_status_failed(self):
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.account = MagicMock(address="0xabc")
        registry.web3 = MagicMock()
        registry.web3.eth.get_transaction_count.return_value = 5
        registry.web3.eth.gas_price = 1_000_000_000
        registry.web3.eth.wait_for_transaction_receipt.return_value = MagicMock(status=0)
        registry.account.sign_transaction.return_value = MagicMock(raw_transaction=b"signed")
        registry.contract = MagicMock()
        registry.contract.functions.anchorReceipt.return_value.estimate_gas.return_value = 90_000
        registry.contract.functions.anchorReceipt.return_value.build_transaction.return_value = {}

        with pytest.raises(RuntimeError, match="Receipt anchoring failed"):
            await registry.anchor_receipt(VALID_RECEIPT_HASH, "pharma_admet")


class TestVerifyAnchor:
    @pytest.mark.asyncio
    async def test_raises_when_not_configured(self, monkeypatch):
        monkeypatch.delenv("RECEIPT_REGISTRY_CONTRACT", raising=False)
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address=None)
        with pytest.raises(RuntimeError, match="Blockchain not configured"):
            await registry.verify_anchor(VALID_RECEIPT_HASH)

    @pytest.mark.asyncio
    async def test_returns_existing_anchor(self):
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.contract = MagicMock()
        registry.contract.functions.verifyAnchor.return_value.call.return_value = (
            True, "0xabc", 1723900000, "pharma_admet",
        )

        result = await registry.verify_anchor(VALID_RECEIPT_HASH)

        assert result == {
            "exists": True,
            "anchored_by": "0xabc",
            "anchored_at": 1723900000,
            "method": "pharma_admet",
        }
        called_args = registry.contract.functions.verifyAnchor.call_args[0]
        assert called_args[0] == bytes.fromhex(VALID_RECEIPT_HASH)

    @pytest.mark.asyncio
    async def test_accepts_0x_prefixed_hash(self):
        registry = ReceiptAnchorRegistry(rpc_url="http://x", contract_address="0x" + "1" * 40)
        registry.contract = MagicMock()
        registry.contract.functions.verifyAnchor.return_value.call.return_value = (
            False, "0x" + "0" * 40, 0, "",
        )
        result = await registry.verify_anchor(VALID_RECEIPT_HASH_0X)
        assert result["exists"] is False
        called_args = registry.contract.functions.verifyAnchor.call_args[0]
        assert called_args[0] == bytes.fromhex(VALID_RECEIPT_HASH_0X[2:])


# ═══════════════════════════════════════════════════════════
# API endpoint tests (isolated FastAPI app, no full gateway boot)
# ═══════════════════════════════════════════════════════════

def _make_app_with_mock_registry(mock_registry):
    from api.routes import blockchain as blockchain_routes

    app = FastAPI()
    app.include_router(blockchain_routes.router, prefix="/api/v1/blockchain")
    app.dependency_overrides[blockchain_routes.get_receipt_registry] = lambda: mock_registry
    return app


class TestAnchorReceiptEndpoint:
    def test_rejects_malformed_hash(self):
        mock_registry = MagicMock()
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": "not-a-hash", "method": "pharma_admet"},
        )
        assert resp.status_code == 400

    def test_rejects_empty_method(self):
        mock_registry = MagicMock()
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": VALID_RECEIPT_HASH, "method": ""},
        )
        assert resp.status_code == 400

    def test_success_path(self):
        mock_registry = MagicMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "f" * 64)
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": VALID_RECEIPT_HASH, "method": "pharma_admet"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["tx_hash"] == "0x" + "f" * 64

    def test_success_response_carries_legal_disclaimer(self):
        """K-469 (09.10.2026, audit/findings/K.md): found while re-auditing
        a skeptic/advocate podcast transcript -- a bare 'anchored
        successfully' message risked being read as implied safety/
        regulatory assurance by a small lab/startup. Every response now
        states explicitly that this is proof-of-existence, not a safety
        certificate."""
        mock_registry = MagicMock()
        mock_registry.anchor_receipt = AsyncMock(return_value="0x" + "f" * 64)
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": VALID_RECEIPT_HASH, "method": "pharma_admet"},
        )
        body = resp.json()
        assert "legal_disclaimer" in body
        assert "НЕ офіційний сертифікат" in body["legal_disclaimer"]

    def test_returns_503_when_not_configured(self):
        mock_registry = MagicMock()
        mock_registry.anchor_receipt = AsyncMock(side_effect=RuntimeError("Blockchain not configured"))
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": VALID_RECEIPT_HASH, "method": "pharma_admet"},
        )
        assert resp.status_code == 503

    def test_returns_409_when_already_anchored(self):
        mock_registry = MagicMock()
        mock_registry.anchor_receipt = AsyncMock(
            side_effect=ValueError("Receipt anchoring reverted: already anchored")
        )
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.post(
            "/api/v1/blockchain/anchor-receipt",
            json={"receipt_hash": VALID_RECEIPT_HASH, "method": "pharma_admet"},
        )
        assert resp.status_code == 409


class TestVerifyReceiptEndpoint:
    def test_rejects_malformed_hash(self):
        mock_registry = MagicMock()
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.get("/api/v1/blockchain/verify-receipt/not-a-hash")
        assert resp.status_code == 400

    def test_found(self):
        mock_registry = MagicMock()
        mock_registry.verify_anchor = AsyncMock(return_value={
            "exists": True, "anchored_by": "0xabc",
            "anchored_at": 1723900000, "method": "pharma_admet",
        })
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.get(f"/api/v1/blockchain/verify-receipt/{VALID_RECEIPT_HASH}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["exists"] is True
        assert body["anchored_by"] == "0xabc"

    def test_found_response_carries_legal_disclaimer(self):
        """K-469 (09.10.2026) -- same disclosure as the anchor endpoint,
        for a third party verifying an existing anchor."""
        mock_registry = MagicMock()
        mock_registry.verify_anchor = AsyncMock(return_value={
            "exists": True, "anchored_by": "0xabc",
            "anchored_at": 1723900000, "method": "pharma_admet",
        })
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.get(f"/api/v1/blockchain/verify-receipt/{VALID_RECEIPT_HASH}")
        body = resp.json()
        assert "legal_disclaimer" in body
        assert "НЕ офіційний сертифікат" in body["legal_disclaimer"]

    def test_not_found(self):
        mock_registry = MagicMock()
        mock_registry.verify_anchor = AsyncMock(return_value={
            "exists": False, "anchored_by": "0x" + "0" * 40,
            "anchored_at": 0, "method": "",
        })
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.get(f"/api/v1/blockchain/verify-receipt/{VALID_RECEIPT_HASH}")
        assert resp.status_code == 200
        body = resp.json()
        assert body["exists"] is False
        assert body["anchored_by"] is None
        assert body["anchored_at"] is None

    def test_returns_503_when_not_configured(self):
        mock_registry = MagicMock()
        mock_registry.verify_anchor = AsyncMock(side_effect=RuntimeError("Blockchain not configured"))
        app = _make_app_with_mock_registry(mock_registry)
        client = TestClient(app)

        resp = client.get(f"/api/v1/blockchain/verify-receipt/{VALID_RECEIPT_HASH}")
        assert resp.status_code == 503
