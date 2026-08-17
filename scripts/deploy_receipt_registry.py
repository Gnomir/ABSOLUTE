"""
Deploy ReceiptRegistry smart contract to Polygon.

Usage:
  python scripts/deploy_receipt_registry.py

Requirements:
  pip install web3 py-solc-x python-dotenv

Environment (.env):
  POLYGON_RPC_URL=https://polygon-amoy.g.alchemy.com/v2/YOUR_KEY
  POLYGON_PRIVATE_KEY=your_private_key_hex_without_0x

After deploy, add to .env:
  RECEIPT_REGISTRY_CONTRACT=0x...  (printed by this script)

Testnet MATIC faucet:
  https://faucet.polygon.technology/  (select Amoy, paste your wallet address)

Note: this deploys a SEPARATE contract from LicenseRegistry
(scripts/deploy_blockchain.py). See license_server/receipt_registry.py's
module docstring for why the two are not merged.
"""

import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from dotenv import load_dotenv
load_dotenv()

try:
    from web3 import Web3
    from eth_account import Account
    from solcx import compile_source, install_solc
except ImportError:
    print("ERROR: Missing dependencies. Run:")
    print("  pip install web3 py-solc-x python-dotenv")
    sys.exit(1)

from license_server.receipt_registry import SMART_CONTRACT_CODE

RPC_URL = os.getenv("POLYGON_RPC_URL")
PRIVATE_KEY = os.getenv("POLYGON_PRIVATE_KEY")

if not RPC_URL or not PRIVATE_KEY:
    print("ERROR: Set POLYGON_RPC_URL and POLYGON_PRIVATE_KEY in .env")
    sys.exit(1)

print("=" * 60)
print("  ReceiptRegistry Deploy — A.B.S.O.L.U.T.E.")
print("=" * 60)

w3 = Web3(Web3.HTTPProvider(RPC_URL))
if not w3.is_connected():
    print(f"ERROR: Cannot connect to {RPC_URL}")
    sys.exit(1)

account = Account.from_key(PRIVATE_KEY)
balance = w3.eth.get_balance(account.address)
balance_matic = w3.from_wei(balance, "ether")

print(f"  Network:  chain_id={w3.eth.chain_id}")
print(f"  Account:  {account.address}")
print(f"  Balance:  {balance_matic:.4f} MATIC")

if balance == 0:
    print()
    print("  WARNING: Balance is 0 MATIC — cannot pay gas.")
    print("  For Amoy testnet get free MATIC at:")
    print("    https://faucet.polygon.technology/")
    print("  Select 'Amoy', paste your address:", account.address)
    sys.exit(1)

print("\n  Compiling Solidity contract...")
install_solc("0.8.19")
compiled = compile_source(
    SMART_CONTRACT_CODE,
    output_values=["abi", "bin"],
    solc_version="0.8.19",
)
contract_id, contract_interface = next(iter(compiled.items()))
abi = contract_interface["abi"]
bytecode = contract_interface["bin"]
print(f"  Compiled OK — bytecode size: {len(bytecode)//2} bytes")

print("\n  Deploying to Polygon...")
Contract = w3.eth.contract(abi=abi, bytecode=bytecode)
nonce = w3.eth.get_transaction_count(account.address)
gas_price = w3.eth.gas_price

tx = Contract.constructor().build_transaction({
    "from": account.address,
    "nonce": nonce,
    "gas": 1_000_000,
    "gasPrice": gas_price,
})
signed = account.sign_transaction(tx)
tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
print(f"  TX sent: {tx_hash.hex()}")
print("  Waiting for confirmation...")

receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
contract_address = receipt.contractAddress

if receipt.status != 1:
    print("  ERROR: Deploy failed!")
    sys.exit(1)

gas_used = receipt.gasUsed
cost_wei = gas_used * gas_price
cost_matic = w3.from_wei(cost_wei, "ether")

print()
print("=" * 60)
print("  DEPLOY SUCCESS")
print("=" * 60)
print(f"  Contract address: {contract_address}")
print(f"  TX hash:          {tx_hash.hex()}")
print(f"  Gas used:         {gas_used:,}")
print(f"  Cost:             {cost_matic:.6f} MATIC")
print()
print("  Add to .env:")
print(f"  RECEIPT_REGISTRY_CONTRACT={contract_address}")
print()
print("  Explorer:")
if w3.eth.chain_id == 137:
    print(f"    https://polygonscan.com/address/{contract_address}")
elif w3.eth.chain_id == 80002:
    print(f"    https://amoy.polygonscan.com/address/{contract_address}")
print("=" * 60)
