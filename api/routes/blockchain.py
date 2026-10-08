"""
A.B.S.O.L.U.T.E. Blockchain Registry API Routes
Integrates Polygon blockchain with main quantum computing system

Author: Inventor Mironov Mykhailo Viktorovych
Mission: Blockchain-level integrity for quantum computations
"""

import os
import re
import time
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

# 2026-08-14: this import used to rely entirely on api/routes/__init__.py's
# TEST_MODE-gated try/except to gracefully degrade when license_server (a
# separate, optional service) isn't installed -- that works ONLY when this
# module is first imported at another module's top level (e.g. `from
# api.routes import blockchain` inside api/gateway.py, itself imported at
# collection time). Found live: any DEFERRED import of api.gateway (e.g.
# inside a function body, executed after collection -- exactly how core/
# pharma_endpoint_health_sentinel.py's _get_client() imports it) bypasses
# that safety net entirely and crashes here with an unguarded
# ModuleNotFoundError, even though the feature is meant to be optional.
# Guarding it directly in this file makes the degradation correct
# regardless of when or how this module gets imported.
try:
    from license_server.blockchain_registry import BlockchainLicenseRegistry
    _BLOCKCHAIN_REGISTRY_AVAILABLE = True
except ImportError as _e:
    logging.getLogger(__name__).warning(
        f"license_server unavailable ({_e}) -- blockchain endpoints will "
        "return 503 instead of registering a real registry."
    )
    BlockchainLicenseRegistry = None
    _BLOCKCHAIN_REGISTRY_AVAILABLE = False

try:
    from license_server.receipt_registry import ReceiptAnchorRegistry
    _RECEIPT_REGISTRY_AVAILABLE = True
except ImportError as _e:
    logging.getLogger(__name__).warning(
        f"license_server.receipt_registry unavailable ({_e}) -- receipt "
        "anchoring endpoints will return 503 instead of registering a "
        "real registry."
    )
    ReceiptAnchorRegistry = None
    _RECEIPT_REGISTRY_AVAILABLE = False

# M-014 FIX: Ethereum tx_hash must be exactly 66 hex chars (0x + 64 hex)
_TX_HASH_RE = re.compile(r'^0x[0-9a-fA-F]{64}$')

# core/reproducibility_receipt.py's receipt_hash is a bare SHA-256 hex digest
# (no 0x prefix) -- 64 hex chars.
_RECEIPT_HASH_RE = re.compile(r'^(0x)?[0-9a-fA-F]{64}$')

logger = logging.getLogger(__name__)

router = APIRouter()

# ═══════════════════════════════════════════════════════════
# BLOCKCHAIN REGISTRY INITIALIZATION
# ═══════════════════════════════════════════════════════════

# Global blockchain registry instance
blockchain_registry: Optional[BlockchainLicenseRegistry] = None

# Global receipt-anchor registry instance (separate contract, see
# license_server/receipt_registry.py docstring for why it's not merged
# with blockchain_registry above).
receipt_registry: Optional["ReceiptAnchorRegistry"] = None


def get_blockchain_registry():
    """Dependency to get blockchain registry instance"""
    global blockchain_registry

    if not _BLOCKCHAIN_REGISTRY_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Модуль blockchain недоступний: залежність license_server "
                   "не встановлена в цьому розгортанні.",
        )

    if blockchain_registry is None:
        # Initialize with environment variables
        blockchain_registry = BlockchainLicenseRegistry(
            rpc_url=os.getenv("POLYGON_RPC_URL"),
            private_key=os.getenv("POLYGON_PRIVATE_KEY"),
            contract_address=os.getenv("LICENSE_REGISTRY_CONTRACT")
        )

    return blockchain_registry


def get_receipt_registry():
    """Dependency to get reproducibility-receipt anchor registry instance"""
    global receipt_registry

    if not _RECEIPT_REGISTRY_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Модуль реєстру розписок недоступний: залежність license_server "
                   "не встановлена в цьому розгортанні.",
        )

    if receipt_registry is None:
        receipt_registry = ReceiptAnchorRegistry(
            rpc_url=os.getenv("POLYGON_RPC_URL"),
            private_key=os.getenv("POLYGON_PRIVATE_KEY"),
            contract_address=os.getenv("RECEIPT_REGISTRY_CONTRACT"),
        )

    return receipt_registry


# ═══════════════════════════════════════════════════════════
# REQUEST/RESPONSE MODELS
# ═══════════════════════════════════════════════════════════

class RegisterLicenseRequest(BaseModel):
    """Request model for license registration"""
    license_key: str
    owner_address: str
    expiry_timestamp: int
    hardware_id_hash: str


class ValidateLicenseRequest(BaseModel):
    """Request model for license validation"""
    license_key: str


class RecordUsageRequest(BaseModel):
    """Request model for usage recording"""
    license_key: str
    usage_hash: str


class BlockchainStatusResponse(BaseModel):
    """Response model for blockchain status"""
    connected: bool
    network: str
    account: Optional[str]
    contract_deployed: bool


class LicenseRegistrationResponse(BaseModel):
    """Response model for license registration"""
    success: bool
    tx_hash: Optional[str]
    message: str


class LicenseValidationResponse(BaseModel):
    """Response model for license validation"""
    valid: bool
    exists: bool
    owner: Optional[str]
    expiry: Optional[int]
    status: Optional[str]
    hardware_hash: Optional[str]
    message: str


class AnchorReceiptRequest(BaseModel):
    """Request model for anchoring a reproducibility_receipt on-chain"""
    receipt_hash: str  # core/reproducibility_receipt.py's receipt_hash field
    method: str        # core/reproducibility_receipt.py's method field


# K-469 (09.10.2026, audit/findings/K.md): found while re-auditing a
# skeptic/advocate podcast transcript about the platform -- the
# skeptic's concrete worry was that a small lab/startup could read a
# bare "anchored successfully" response as implied safety/regulatory
# assurance. api/utils/eu_ai_act.py::build_evidence_package() already
# states this explicitly via its own legalStatus field for the pharma-
# specific evidence-package flow, but this general-purpose /anchor-
# receipt and /verify-receipt pair (used directly, outside that flow)
# had no equivalent disclosure anywhere in the actual response body --
# only in docstrings/comments a caller never sees. Same honest-
# boundary principle (WORK_DISCIPLINE.md Principle 4), now stated on
# every response, not just in documentation.
_RECEIPT_LEGAL_DISCLAIMER = (
    "Це доказ існування хеша на блокчейні у визначений момент часу "
    "(cryptographic proof-of-existence), НЕ офіційний сертифікат "
    "безпеки чи регуляторної відповідності. Лише уповноважені органи "
    "(напр. Notified Body за EU AI Act Article 43) можуть видавати "
    "такі сертифікати."
)


class AnchorReceiptResponse(BaseModel):
    """Response model for receipt anchoring"""
    success: bool
    tx_hash: Optional[str]
    message: str
    legal_disclaimer: str = _RECEIPT_LEGAL_DISCLAIMER


class VerifyReceiptResponse(BaseModel):
    """Response model for receipt anchor lookup"""
    exists: bool
    anchored_by: Optional[str]
    anchored_at: Optional[int]
    method: Optional[str]
    message: str
    legal_disclaimer: str = _RECEIPT_LEGAL_DISCLAIMER


# ═══════════════════════════════════════════════════════════
# BLOCKCHAIN REGISTRY ENDPOINTS
# ═══════════════════════════════════════════════════════════

@router.get("/status", response_model=BlockchainStatusResponse)
async def get_blockchain_status(
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Get blockchain registry connection status

    Returns connection details without exposing sensitive information
    """
    try:
        # Check Web3 connection
        is_connected = registry.web3.is_connected()

        # Get network info
        if is_connected:
            chain_id = registry.web3.eth.chain_id
            network_name = {
                1: "Ethereum Mainnet",
                137: "Polygon Mainnet",
                80001: "Polygon Mumbai Testnet",
                1337: "Local Development"
            }.get(chain_id, f"Chain ID: {chain_id}")
        else:
            network_name = "Disconnected"

        return BlockchainStatusResponse(
            connected=is_connected,
            network=network_name,
            account=registry.account.address if registry.account else None,
            contract_deployed=registry.contract is not None
        )

    except Exception as e:
        # BUG #26 FIX: Log full error internally, generic message to client
        logger.error(f"Blockchain status check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося отримати стан blockchain. Спробуйте пізніше."
        )


@router.post("/register", response_model=LicenseRegistrationResponse)
async def register_license(
    request: RegisterLicenseRequest,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Register new license on Polygon blockchain

    Creates immutable record of license issuance
    """
    try:
        # Register license on blockchain
        tx_hash = await registry.register_license(
            license_key=request.license_key,
            owner_address=request.owner_address,
            expiry_timestamp=request.expiry_timestamp,
            hardware_id_hash=request.hardware_id_hash
        )

        return LicenseRegistrationResponse(
            success=True,
            tx_hash=tx_hash,
            message="License registered successfully on Polygon"
        )

    except RuntimeError as e:
        logger.error(f"Blockchain not configured: {e}")
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"License registration failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося зареєструвати ліцензію. Спробуйте пізніше."
        )


@router.post("/validate", response_model=LicenseValidationResponse)
async def validate_license(
    request: ValidateLicenseRequest,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Validate license against blockchain registry

    Checks if license exists and is active on-chain
    """
    try:
        # Query blockchain for license
        license_data = await registry.validate_license(
            license_key=request.license_key
        )

        # Determine validity
        is_valid = (
            license_data["exists"] and
            license_data["status"] == 0 and  # 0 = active
            license_data["expiry"] > int(time.time())
        )

        status_map = {
            0: "active",
            1: "suspended",
            2: "revoked"
        }

        status_text = (
            "License is valid and active"
            if is_valid
            else "License is invalid or inactive"
        )

        return LicenseValidationResponse(
            valid=is_valid,
            exists=license_data["exists"],
            owner=license_data["owner"],
            expiry=license_data["expiry"],
            status=status_map.get(license_data["status"], "unknown"),
            hardware_hash=license_data["hardware_hash"],
            message=status_text
        )

    except RuntimeError as e:
        logger.error(f"Blockchain not configured: {e}")
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"License validation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося перевірити ліцензію. Спробуйте пізніше."
        )


@router.post("/suspend")
async def suspend_license(
    request: ValidateLicenseRequest,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Suspend license on blockchain (temporary)

    Creates immutable record of suspension
    """
    try:
        tx_hash = await registry.suspend_license(
            license_key=request.license_key
        )

        return {
            "success": True,
            "tx_hash": tx_hash,
            "message": "License suspended successfully"
        }

    except RuntimeError as e:
        # M-013 FIX: Log full error internally, generic message to client
        logger.error(
            f"Blockchain not configured for suspend: {e}", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"License suspension failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося призупинити ліцензію. Спробуйте пізніше."
        )


@router.post("/revoke")
async def revoke_license(
    request: ValidateLicenseRequest,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Revoke license on blockchain (permanent)

    Creates immutable record of revocation
    """
    try:
        tx_hash = await registry.revoke_license(
            license_key=request.license_key
        )

        return {
            "success": True,
            "tx_hash": tx_hash,
            "message": "License revoked permanently"
        }

    except RuntimeError as e:
        # M-013 FIX: Log full error internally, generic message to client
        logger.error(
            f"Blockchain not configured for revoke: {e}", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"License revocation failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося відкликати ліцензію. Спробуйте пізніше."
        )


@router.post("/usage")
async def record_usage(
    request: RecordUsageRequest,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Record quantum computation usage on blockchain

    Creates immutable audit trail of license usage
    """
    try:
        tx_hash = await registry.record_usage(
            license_key=request.license_key,
            usage_hash=request.usage_hash
        )

        return {
            "success": True,
            "tx_hash": tx_hash,
            "message": "Usage recorded on blockchain"
        }

    except RuntimeError as e:
        # M-013 FIX: Log full error internally, generic message to client
        logger.error(
            f"Blockchain not configured for usage: {e}", exc_info=True)
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"Usage recording failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося записати використання. Спробуйте пізніше."
        )


@router.get("/tx/{tx_hash}")
async def get_transaction_details(
    tx_hash: str,
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Get blockchain transaction details

    Returns transaction receipt and status
    """
    # M-014 FIX: Validate tx_hash format before passing to web3.
    # Previously passed raw user input directly — enables injection / DoS.
    if not re.match(r'^0x[0-9a-fA-F]{64}$', tx_hash):
        raise HTTPException(
            status_code=400,
            detail="Недійсний формат хешу транзакції (очікується 0x + 64 hex-символи)"
        )

    try:
        # Get transaction receipt
        receipt = registry.web3.eth.get_transaction_receipt(tx_hash)

        # Get transaction details
        tx = registry.web3.eth.get_transaction(tx_hash)

        return {
            "tx_hash": tx_hash,
            "block_number": receipt.blockNumber,
            "status": "success" if receipt.status == 1 else "failed",
            "gas_used": receipt.gasUsed,
            "from": tx["from"],
            "timestamp": int(time.time())
        }

    except HTTPException:
        raise
    except Exception as e:
        # M-013 FIX: Log internally, generic message to client
        logger.error(
            f"Transaction lookup failed for {tx_hash[:10]}...: {e}", exc_info=True)
        raise HTTPException(
            status_code=404,
            detail="Транзакцію не знайдено або вона недоступна."
        )


# ═══════════════════════════════════════════════════════════
# REPRODUCIBILITY RECEIPT ANCHOR ENDPOINTS
#
# Permissionless proof-of-existence for core/reproducibility_receipt.py
# receipt_hash values. Separate contract/registry from the license
# endpoints above -- see license_server/receipt_registry.py docstring.
# ═══════════════════════════════════════════════════════════

@router.post("/anchor-receipt", response_model=AnchorReceiptResponse)
async def anchor_receipt(
    request: AnchorReceiptRequest,
    registry: "ReceiptAnchorRegistry" = Depends(get_receipt_registry)
):
    """
    Anchor a reproducibility_receipt.receipt_hash on Polygon.

    Any caller can anchor any receipt_hash (permissionless by design --
    the contract itself only rejects re-anchoring an already-anchored
    hash, so the first anchor time is the proof-of-existence timestamp).
    """
    if not _RECEIPT_HASH_RE.match(request.receipt_hash):
        raise HTTPException(
            status_code=400,
            detail="Недійсний формат receipt_hash (очікується 64 hex-символи, "
                   "опційно з префіксом 0x -- дайджест SHA-256)."
        )
    if not request.method or len(request.method) > 128:
        raise HTTPException(
            status_code=400,
            detail="method має бути непорожнім рядком довжиною не більше 128 символів."
        )

    try:
        tx_hash = await registry.anchor_receipt(
            receipt_hash_hex=request.receipt_hash,
            method=request.method,
        )

        return AnchorReceiptResponse(
            success=True,
            tx_hash=tx_hash,
            message="Receipt anchored successfully on Polygon"
        )

    except RuntimeError as e:
        logger.error(f"Blockchain not configured for receipt anchor: {e}")
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except ValueError as e:
        # 2026-08-19: live-verified on Polygon Amoy -- the contract's own
        # require(!exists) revert surfaces as ValueError from
        # ReceiptAnchorRegistry.anchor_receipt() (estimate_gas() catches it
        # before any real transaction/gas is spent). This is a normal,
        # expected outcome for a permissionless registry (someone already
        # anchored this exact hash), not a service failure -- 409, not 500.
        logger.info(f"Receipt already anchored: {e}")
        raise HTTPException(
            status_code=409,
            detail="Цей receipt_hash вже закріплено в блокчейні."
        )
    except Exception as e:
        logger.error(f"Receipt anchoring failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося закріпити розписку. Спробуйте пізніше."
        )


@router.get("/verify-receipt/{receipt_hash}", response_model=VerifyReceiptResponse)
async def verify_receipt(
    receipt_hash: str,
    registry: "ReceiptAnchorRegistry" = Depends(get_receipt_registry)
):
    """
    Look up whether a reproducibility_receipt.receipt_hash was anchored on-chain.

    Anyone (auditor, regulator, customer) can call this without trusting
    A.B.S.O.L.U.T.E.'s own servers or database -- the answer comes straight
    from the Polygon contract state.
    """
    if not _RECEIPT_HASH_RE.match(receipt_hash):
        raise HTTPException(
            status_code=400,
            detail="Недійсний формат receipt_hash (очікується 64 hex-символи, "
                   "опційно з префіксом 0x -- дайджест SHA-256)."
        )

    try:
        result = await registry.verify_anchor(receipt_hash_hex=receipt_hash)

        return VerifyReceiptResponse(
            exists=result["exists"],
            anchored_by=result["anchored_by"] if result["exists"] else None,
            anchored_at=result["anchored_at"] if result["exists"] else None,
            method=result["method"] if result["exists"] else None,
            message=(
                "Receipt found on-chain" if result["exists"]
                else "Receipt not anchored on-chain"
            ),
        )

    except RuntimeError as e:
        logger.error(f"Blockchain not configured for receipt verify: {e}")
        raise HTTPException(
            status_code=503,
            detail="Сервіс blockchain недоступний. Зверніться до підтримки."
        )
    except Exception as e:
        logger.error(f"Receipt verification failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не вдалося перевірити розписку. Спробуйте пізніше."
        )


# ═══════════════════════════════════════════════════════════
# HEALTH CHECK
# ═══════════════════════════════════════════════════════════

@router.get("/health")
async def blockchain_health(
    registry: BlockchainLicenseRegistry = Depends(get_blockchain_registry)
):
    """
    Blockchain registry health check

    Returns detailed health status
    """
    try:
        is_connected = registry.web3.is_connected()

        if is_connected:
            chain_id = registry.web3.eth.chain_id
            latest_block = registry.web3.eth.block_number
        else:
            chain_id = None
            latest_block = None

        return {
            "status": "healthy" if is_connected else "degraded",
            "blockchain_connected": is_connected,
            "chain_id": chain_id,
            "latest_block": latest_block,
            "contract_loaded": registry.contract is not None,
            "account_configured": registry.account is not None,
            "timestamp": int(time.time())
        }

    except Exception as e:
        # SECURITY FIX: Generic error to client, log full details
        logger.error(f"Blockchain health check failed: {e}", exc_info=True)
        return {
            "status": "unhealthy",
            "error": "Health check failed",
            "timestamp": int(time.time())
        }
