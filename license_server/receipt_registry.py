"""
A.B.S.O.L.U.T.E. - Reproducibility Receipt Anchor Registry
Permissionless proof-of-existence for core/reproducibility_receipt.py hashes on Polygon.

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: let any third party (auditor, regulator, customer) verify that a given
reproducibility_receipt.receipt_hash was anchored on-chain at a specific block
time, without trusting A.B.S.O.L.U.T.E.'s own servers or database.

Why a SEPARATE contract from license_server/blockchain_registry.py's
LicenseRegistry: that contract's recordUsage() is gated by onlyLicenseOwner —
correct for license lifecycle (only the license owner should write usage
events for their own license), but wrong for receipt anchoring, where the
whole point is that ANY holder of a receipt_hash can prove it existed at
time T. Repurposing the license-gated contract would either (a) require
every anchoring caller to also own a license record on-chain (nonsensical
for a public "proof of existence" primitive), or (b) require relaxing the
license contract's access control, weakening the actual license-security
guarantee it exists for. A new, minimal, intentionally permissionless
contract is the honest fit.

What's stored on-chain:
- receipt_hash (bytes32, the reproducibility_receipt.receipt_hash — a SHA-256
  digest, NOT the underlying compound/pharma data itself)
- method name (e.g. "pharma_admet", "pharma_cascade_screen")
- anchoring address + block timestamp (both provided by the chain itself,
  not trusted user input)

What is deliberately NOT stored on-chain:
- the receipt's input_hash/output_hash preimages, SMILES strings, patient or
  customer data, or anything else that would need disclosure to verify —
  anchoring proves "this hash existed at this time", not "here is the data".
"""

from typing import Dict, Optional
import os

try:
    from web3 import Web3
    from eth_account import Account
    from web3.exceptions import ContractLogicError
    _WEB3_AVAILABLE = True
except ImportError:
    Web3 = None
    Account = None
    ContractLogicError = Exception
    _WEB3_AVAILABLE = False


# Minimal, permissionless: anchorReceipt() has NO access-control modifier —
# by design, anyone can anchor any receipt_hash. Re-anchoring the same hash
# is rejected (require !exists) so the first anchor time is the one that
# counts as the proof-of-existence timestamp.
SMART_CONTRACT_CODE = """
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

contract ReceiptRegistry {
    struct Anchor {
        bool exists;
        address anchoredBy;
        uint256 anchoredAt;
        string method;
    }

    mapping(bytes32 => Anchor) public anchors;

    event ReceiptAnchored(
        bytes32 indexed receiptHash,
        address indexed anchoredBy,
        uint256 anchoredAt,
        string method
    );

    function anchorReceipt(bytes32 receiptHash, string calldata method) external {
        require(!anchors[receiptHash].exists, "Receipt already anchored");
        anchors[receiptHash] = Anchor({
            exists: true,
            anchoredBy: msg.sender,
            anchoredAt: block.timestamp,
            method: method
        });
        emit ReceiptAnchored(receiptHash, msg.sender, block.timestamp, method);
    }

    function verifyAnchor(bytes32 receiptHash)
        external
        view
        returns (bool exists, address anchoredBy, uint256 anchoredAt, string memory method)
    {
        Anchor memory a = anchors[receiptHash];
        return (a.exists, a.anchoredBy, a.anchoredAt, a.method);
    }
}
"""


class ReceiptAnchorRegistry:
    """
    Blockchain-based reproducibility-receipt anchor on Polygon.

    Mirrors license_server.blockchain_registry.BlockchainLicenseRegistry's
    connection pattern exactly (same env var naming convention, same
    graceful-degrade-when-unconfigured behavior), scoped to a different
    contract for a different, permissionless purpose.
    """

    def __init__(
        self,
        rpc_url: Optional[str] = None,
        private_key: Optional[str] = None,
        contract_address: Optional[str] = None,
    ):
        self.rpc_url = rpc_url or os.getenv("POLYGON_RPC_URL", "https://polygon-rpc.com")
        self.private_key = private_key or os.getenv("POLYGON_PRIVATE_KEY")
        self.contract_address = contract_address or os.getenv("RECEIPT_REGISTRY_CONTRACT")

        if not _WEB3_AVAILABLE:
            self.web3 = None
            self.account = None
            self.contract = None
            return

        self.web3 = Web3(Web3.HTTPProvider(self.rpc_url))

        self.account = Account.from_key(self.private_key) if self.private_key else None

        if self.contract_address and self.web3:
            self.contract = self.web3.eth.contract(
                address=self.contract_address,
                abi=self._get_contract_abi(),
            )
        else:
            self.contract = None

    async def anchor_receipt(self, receipt_hash_hex: str, method: str) -> str:
        """
        Anchor a reproducibility_receipt.receipt_hash on-chain.

        Args:
            receipt_hash_hex: the receipt's `receipt_hash` field (64-char hex
                SHA-256 digest, as produced by core/reproducibility_receipt.py)
            method: the receipt's `method` field (e.g. "pharma_admet")

        Returns:
            Transaction hash
        """
        if not self.contract or not self.account:
            raise RuntimeError("Blockchain not configured")

        receipt_hash_bytes = bytes.fromhex(receipt_hash_hex.removeprefix("0x"))
        if len(receipt_hash_bytes) != 32:
            raise ValueError("receipt_hash must be a 32-byte (64 hex char) SHA-256 digest")

        fn = self.contract.functions.anchorReceipt(receipt_hash_bytes, method)
        # 2026-08-19: live-verified on Polygon Amoy that a fixed gas=100000
        # is too low -- anchorReceipt writes 3 fresh storage slots (bool
        # exists, address anchoredBy, uint256 anchoredAt, packed) plus a
        # dynamic `method` string and emits an indexed event; the first-ever
        # write to a zero-initialized slot costs 20,000 gas each (EIP-2200),
        # which alone exceeds 100000 once combined with call/event overhead.
        # A hardcoded low limit doesn't just fail cleanly -- Ethereum-style
        # chains still charge gas for a revert-by-out-of-gas, so a wrong
        # guess silently burns MATIC on every failed attempt. estimate_gas()
        # asks the node to actually simulate the call and report the real
        # cost; +20% headroom covers minor state changes between estimation
        # and inclusion (e.g. another anchor call landing in an earlier
        # block of the same batch).
        # 2026-08-19: live-verified on Polygon Amoy -- estimate_gas() itself
        # simulates the call, so a revert (e.g. the contract's own
        # `require(!anchors[receiptHash].exists, "Receipt already anchored")`
        # for a duplicate receipt_hash) surfaces HERE as web3's
        # ContractLogicError, before any real transaction (and gas) is
        # spent -- a genuine improvement over the old fixed-gas path, which
        # let a doomed tx reach the chain and burn MATIC on every duplicate
        # attempt. Re-raised as ValueError (not RuntimeError) so callers can
        # tell "this receipt already exists" (a normal, expected outcome
        # for a permissionless registry -- not a service failure) apart
        # from "blockchain not configured" or other real errors.
        try:
            estimated_gas = fn.estimate_gas({"from": self.account.address})
        except ContractLogicError as e:
            raise ValueError(f"Receipt anchoring reverted: {e}") from e
        tx = fn.build_transaction({
            "from": self.account.address,
            "nonce": self.web3.eth.get_transaction_count(self.account.address),
            "gas": int(estimated_gas * 1.2),
            "gasPrice": self.web3.eth.gas_price,
        })

        signed_tx = self.account.sign_transaction(tx)
        tx_hash = self.web3.eth.send_raw_transaction(signed_tx.raw_transaction)
        receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)

        if receipt.status != 1:
            raise RuntimeError("Receipt anchoring failed")

        # 2026-08-20: HexBytes.hex() in the installed web3/hexbytes version
        # returns WITHOUT a "0x" prefix (live-confirmed against a real
        # Polygon Amoy transaction) -- every caller that builds an explorer
        # URL or otherwise treats this as a canonical Ethereum tx hash got a
        # malformed value. The existing unit test's mock (`hex=lambda: "0x"
        # + "f" * 64`) baked in the wrong assumption and stayed green through
        # this bug -- fixed alongside this change.
        tx_hash_hex = receipt.transactionHash.hex()
        return tx_hash_hex if tx_hash_hex.startswith("0x") else "0x" + tx_hash_hex

    async def verify_anchor(self, receipt_hash_hex: str) -> Dict:
        """
        Look up an anchored receipt_hash on-chain.

        Returns:
            {"exists": bool, "anchored_by": address, "anchored_at": unix_ts, "method": str}
        """
        if not self.contract:
            raise RuntimeError("Blockchain not configured")

        receipt_hash_bytes = bytes.fromhex(receipt_hash_hex.removeprefix("0x"))
        result = self.contract.functions.verifyAnchor(receipt_hash_bytes).call()

        return {
            "exists": result[0],
            "anchored_by": result[1],
            "anchored_at": result[2],
            "method": result[3],
        }

    def _get_contract_abi(self) -> list:
        return [
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "receiptHash", "type": "bytes32"},
                    {"internalType": "string", "name": "method", "type": "string"},
                ],
                "name": "anchorReceipt",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function",
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "receiptHash", "type": "bytes32"},
                ],
                "name": "verifyAnchor",
                "outputs": [
                    {"internalType": "bool", "name": "exists", "type": "bool"},
                    {"internalType": "address", "name": "anchoredBy", "type": "address"},
                    {"internalType": "uint256", "name": "anchoredAt", "type": "uint256"},
                    {"internalType": "string", "name": "method", "type": "string"},
                ],
                "stateMutability": "view",
                "type": "function",
            },
            {
                "anonymous": False,
                "inputs": [
                    {"indexed": True, "internalType": "bytes32", "name": "receiptHash", "type": "bytes32"},
                    {"indexed": True, "internalType": "address", "name": "anchoredBy", "type": "address"},
                    {"indexed": False, "internalType": "uint256", "name": "anchoredAt", "type": "uint256"},
                    {"indexed": False, "internalType": "string", "name": "method", "type": "string"},
                ],
                "name": "ReceiptAnchored",
                "type": "event",
            },
        ]
