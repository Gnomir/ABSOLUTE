"""
A.B.S.O.L.U.T.E. License Server - Blockchain Registry
Immutable license audit trail on Polygon (Ethereum L2)

Author: Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
Mission: Tamper-proof license tracking
"""

from typing import Dict, Optional
import os

try:
    from web3 import Web3
    from eth_account import Account
    _WEB3_AVAILABLE = True
except ImportError:
    Web3 = None
    Account = None
    _WEB3_AVAILABLE = False


class BlockchainLicenseRegistry:
    """
    Blockchain-based license registry on Polygon
    
    Architecture:
    - Ethereum L2 (Polygon) for low gas fees ($0.001-0.01/tx)
    - Smart contract for license management
    - Events for immutable audit trail
    - IPFS for metadata storage (optional)
    
    What's stored on-chain:
    - License key hash (NOT the key itself)
    - Owner address
    - Issue date
    - Expiry date
    - Status (active/suspended/revoked)
    - Hardware ID hash
    
    What's stored off-chain:
    - Customer PII (name, email, etc.)
    - Payment information
    - Detailed usage logs
    """
    
    def __init__(
        self,
        rpc_url: Optional[str] = None,
        private_key: Optional[str] = None,
        contract_address: Optional[str] = None
    ):
        """
        Initialize blockchain registry
        
        Args:
            rpc_url: Polygon RPC endpoint
            private_key: Server's private key for transactions
            contract_address: Deployed LicenseRegistry contract
        """
        self.rpc_url = rpc_url or os.getenv(
            "POLYGON_RPC_URL",
            "https://polygon-rpc.com"
        )
        
        self.private_key = private_key or os.getenv("POLYGON_PRIVATE_KEY")
        self.contract_address = contract_address or os.getenv(
            "LICENSE_REGISTRY_CONTRACT"
        )
        
        # Initialize Web3
        if not _WEB3_AVAILABLE:
            self.web3 = None
            self.account = None
            self.contract = None
            return

        self.web3 = Web3(Web3.HTTPProvider(self.rpc_url))

        # Load account
        if self.private_key:
            self.account = Account.from_key(self.private_key)
        else:
            self.account = None
        
        # Load contract
        if self.contract_address and self.web3:
            self.contract = self.web3.eth.contract(
                address=self.contract_address,
                abi=self._get_contract_abi()
            )
        else:
            self.contract = None
    
    async def register_license(
        self,
        license_key: str,
        owner_address: str,
        expiry_timestamp: int,
        hardware_id_hash: str
    ) -> str:
        """
        Register new license on blockchain
        
        Creates immutable record that cannot be altered
        
        Args:
            license_key: Customer's license key
            owner_address: Ethereum address of owner
            expiry_timestamp: Unix timestamp of expiry
            hardware_id_hash: SHA-256 hash of hardware fingerprint
            
        Returns:
            Transaction hash
        """
        if not self.contract or not self.account:
            raise RuntimeError("Blockchain not configured")
        
        # Hash license key (never store plaintext on-chain)
        license_hash = self.web3.keccak(text=license_key)
        
        # Build transaction
        tx = self.contract.functions.registerLicense(
            license_hash,
            owner_address,
            expiry_timestamp,
            hardware_id_hash
        ).build_transaction({
            'from': self.account.address,
            'nonce': self.web3.eth.get_transaction_count(
                self.account.address
            ),
            'gas': 200000,
            'gasPrice': self.web3.eth.gas_price
        })
        
        # Sign transaction
        signed_tx = self.account.sign_transaction(tx)
        
        # Send transaction
        tx_hash = self.web3.eth.send_raw_transaction(
            signed_tx.rawTransaction
        )
        
        # Wait for confirmation
        receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)
        
        if receipt.status != 1:
            raise RuntimeError("License registration failed")
        
        # 2026-08-20: HexBytes.hex() (installed web3/hexbytes version)
        # returns WITHOUT a "0x" prefix -- same bug found+fixed live in
        # receipt_registry.py::anchor_receipt(). Not yet deployed (no
        # LICENSE_REGISTRY_CONTRACT configured), fixed for correctness
        # before first use rather than left for a future live incident.
        h = receipt.transactionHash.hex()
        return h if h.startswith("0x") else "0x" + h
    
    async def validate_license(self, license_key: str) -> Dict:
        """
        Validate license against blockchain registry
        
        Returns:
            License status from blockchain
        """
        if not self.contract:
            raise RuntimeError("Blockchain not configured")
        
        # Hash license key
        license_hash = self.web3.keccak(text=license_key)
        
        # Query smart contract
        license_data = self.contract.functions.getLicense(
            license_hash
        ).call()
        
        return {
            "exists": license_data[0],
            "owner": license_data[1],
            "expiry": license_data[2],
            "status": license_data[3],  # 0=active, 1=suspended, 2=revoked
            "hardware_hash": license_data[4]
        }
    
    async def suspend_license(self, license_key: str) -> str:
        """
        Suspend license on blockchain
        
        Creates immutable record of suspension
        
        Returns:
            Transaction hash
        """
        if not self.contract or not self.account:
            raise RuntimeError("Blockchain not configured")
        
        license_hash = self.web3.keccak(text=license_key)
        
        tx = self.contract.functions.suspendLicense(
            license_hash
        ).build_transaction({
            'from': self.account.address,
            'nonce': self.web3.eth.get_transaction_count(
                self.account.address
            ),
            'gas': 100000,
            'gasPrice': self.web3.eth.gas_price
        })
        
        signed_tx = self.account.sign_transaction(tx)
        tx_hash = self.web3.eth.send_raw_transaction(
            signed_tx.rawTransaction
        )
        
        receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)
        
        # 2026-08-20: HexBytes.hex() (installed web3/hexbytes version)
        # returns WITHOUT a "0x" prefix -- same bug found+fixed live in
        # receipt_registry.py::anchor_receipt(). Not yet deployed (no
        # LICENSE_REGISTRY_CONTRACT configured), fixed for correctness
        # before first use rather than left for a future live incident.
        h = receipt.transactionHash.hex()
        return h if h.startswith("0x") else "0x" + h
    
    async def revoke_license(self, license_key: str) -> str:
        """
        Revoke license on blockchain (permanent)
        
        Returns:
            Transaction hash
        """
        if not self.contract or not self.account:
            raise RuntimeError("Blockchain not configured")
        
        license_hash = self.web3.keccak(text=license_key)
        
        tx = self.contract.functions.revokeLicense(
            license_hash
        ).build_transaction({
            'from': self.account.address,
            'nonce': self.web3.eth.get_transaction_count(
                self.account.address
            ),
            'gas': 100000,
            'gasPrice': self.web3.eth.gas_price
        })
        
        signed_tx = self.account.sign_transaction(tx)
        tx_hash = self.web3.eth.send_raw_transaction(
            signed_tx.rawTransaction
        )
        
        receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)
        
        # 2026-08-20: HexBytes.hex() (installed web3/hexbytes version)
        # returns WITHOUT a "0x" prefix -- same bug found+fixed live in
        # receipt_registry.py::anchor_receipt(). Not yet deployed (no
        # LICENSE_REGISTRY_CONTRACT configured), fixed for correctness
        # before first use rather than left for a future live incident.
        h = receipt.transactionHash.hex()
        return h if h.startswith("0x") else "0x" + h
    
    async def record_usage(
        self,
        license_key: str,
        usage_hash: str
    ) -> str:
        """
        Record usage event on blockchain
        
        Creates immutable audit trail of license usage
        
        Args:
            license_key: License being used
            usage_hash: Hash of usage data (timestamp + hardware + action)
            
        Returns:
            Transaction hash
        """
        if not self.contract or not self.account:
            raise RuntimeError("Blockchain not configured")
        
        license_hash = self.web3.keccak(text=license_key)
        
        tx = self.contract.functions.recordUsage(
            license_hash,
            usage_hash
        ).build_transaction({
            'from': self.account.address,
            'nonce': self.web3.eth.get_transaction_count(
                self.account.address
            ),
            'gas': 100000,
            'gasPrice': self.web3.eth.gas_price
        })
        
        signed_tx = self.account.sign_transaction(tx)
        tx_hash = self.web3.eth.send_raw_transaction(
            signed_tx.rawTransaction
        )
        
        h = tx_hash.hex()
        return h if h.startswith("0x") else "0x" + h
    
    def is_license_valid_on_chain(self, license_key: str) -> bool:
        """
        Check if license is valid on blockchain
        
        Returns:
            True if license exists, active, and not expired
        """
        if not self.contract:
            return False
        
        license_hash = self.web3.keccak(text=license_key)
        
        return self.contract.functions.isLicenseValid(
            license_hash
        ).call()
    
    def _get_contract_abi(self) -> list:
        """
        Get smart contract ABI
        
        This defines the interface to interact with the contract
        """
        return [
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"},
                    {"internalType": "address", "name": "owner", "type": "address"},
                    {"internalType": "uint256", "name": "expiryTimestamp", "type": "uint256"},
                    {"internalType": "bytes32", "name": "hardwareIdHash", "type": "bytes32"}
                ],
                "name": "registerLicense",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"}
                ],
                "name": "suspendLicense",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"}
                ],
                "name": "revokeLicense",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"},
                    {"internalType": "bytes32", "name": "usageHash", "type": "bytes32"}
                ],
                "name": "recordUsage",
                "outputs": [],
                "stateMutability": "nonpayable",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"}
                ],
                "name": "getLicense",
                "outputs": [
                    {"internalType": "bool", "name": "exists", "type": "bool"},
                    {"internalType": "address", "name": "owner", "type": "address"},
                    {"internalType": "uint256", "name": "expiryTimestamp", "type": "uint256"},
                    {"internalType": "uint8", "name": "status", "type": "uint8"},
                    {"internalType": "bytes32", "name": "hardwareIdHash", "type": "bytes32"}
                ],
                "stateMutability": "view",
                "type": "function"
            },
            {
                "inputs": [
                    {"internalType": "bytes32", "name": "licenseHash", "type": "bytes32"}
                ],
                "name": "isLicenseValid",
                "outputs": [
                    {"internalType": "bool", "name": "", "type": "bool"}
                ],
                "stateMutability": "view",
                "type": "function"
            }
        ]


# Solidity smart contract code (for deployment)
SMART_CONTRACT_CODE = """
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.0;

/**
 * @title LicenseRegistry
 * @notice Immutable license registry for A.B.S.O.L.U.T.E. engine
 * @author Chief Architect (for Inventor Mironov Mykhailo Viktorovych)
 */
contract LicenseRegistry {
    struct License {
        bool exists;
        address owner;
        uint256 expiryTimestamp;
        uint8 status; // 0=active, 1=suspended, 2=revoked
        bytes32 hardwareIdHash;
        uint256 registeredAt;
    }
    
    mapping(bytes32 => License) public licenses;
    mapping(bytes32 => bool) public usageRecords;
    
    event LicenseRegistered(
        bytes32 indexed licenseHash,
        address indexed owner,
        uint256 expiryTimestamp,
        bytes32 hardwareIdHash
    );
    
    event LicenseSuspended(bytes32 indexed licenseHash);
    event LicenseRevoked(bytes32 indexed licenseHash);
    event UsageRecorded(bytes32 indexed licenseHash, bytes32 usageHash);
    
    modifier onlyLicenseOwner(bytes32 licenseHash) {
        require(
            licenses[licenseHash].owner == msg.sender,
            "Not license owner"
        );
        _;
    }
    
    /**
     * @notice Register new license
     */
    function registerLicense(
        bytes32 licenseHash,
        address owner,
        uint256 expiryTimestamp,
        bytes32 hardwareIdHash
    ) external {
        require(!licenses[licenseHash].exists, "License already exists");
        require(expiryTimestamp > block.timestamp, "Invalid expiry");
        
        licenses[licenseHash] = License({
            exists: true,
            owner: owner,
            expiryTimestamp: expiryTimestamp,
            status: 0, // active
            hardwareIdHash: hardwareIdHash,
            registeredAt: block.timestamp
        });
        
        emit LicenseRegistered(
            licenseHash,
            owner,
            expiryTimestamp,
            hardwareIdHash
        );
    }
    
    /**
     * @notice Suspend license (temporary)
     */
    function suspendLicense(bytes32 licenseHash)
        external
        onlyLicenseOwner(licenseHash)
    {
        require(licenses[licenseHash].exists, "License doesn't exist");
        licenses[licenseHash].status = 1;
        
        emit LicenseSuspended(licenseHash);
    }
    
    /**
     * @notice Revoke license (permanent)
     */
    function revokeLicense(bytes32 licenseHash)
        external
        onlyLicenseOwner(licenseHash)
    {
        require(licenses[licenseHash].exists, "License doesn't exist");
        licenses[licenseHash].status = 2;
        
        emit LicenseRevoked(licenseHash);
    }
    
    /**
     * @notice Record usage event
     */
    function recordUsage(bytes32 licenseHash, bytes32 usageHash)
        external
        onlyLicenseOwner(licenseHash)
    {
        require(licenses[licenseHash].exists, "License doesn't exist");
        require(licenses[licenseHash].status == 0, "License not active");
        
        usageRecords[usageHash] = true;
        
        emit UsageRecorded(licenseHash, usageHash);
    }
    
    /**
     * @notice Get license details
     */
    function getLicense(bytes32 licenseHash)
        external
        view
        returns (
            bool exists,
            address owner,
            uint256 expiryTimestamp,
            uint8 status,
            bytes32 hardwareIdHash
        )
    {
        License storage lic = licenses[licenseHash];
        return (
            lic.exists,
            lic.owner,
            lic.expiryTimestamp,
            lic.status,
            lic.hardwareIdHash
        );
    }
    
    /**
     * @notice Check if license is valid
     */
    function isLicenseValid(bytes32 licenseHash)
        external
        view
        returns (bool)
    {
        License storage lic = licenses[licenseHash];
        
        return lic.exists &&
               lic.status == 0 &&
               block.timestamp <= lic.expiryTimestamp;
    }
}
"""
