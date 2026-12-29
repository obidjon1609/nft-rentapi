import base64
import json
import time
from typing import Any

import httpx
from web3 import Web3
from web3.exceptions import ContractLogicError

from app.config import IPFS_GATEWAYS, get_settings
from app.contracts.erc4907_abi import ERC4907_ABI, ERC4907_INTERFACE_ID, ZERO_ADDRESS
from app.services.provider_manager import FreeProviderManager, provider_manager


class NFTService:
    """Reads ERC-4907 on-chain state, resolves metadata via free IPFS/HTTP, and builds rent txs."""

    def __init__(self, manager: FreeProviderManager | None = None) -> None:
        self._manager = manager or provider_manager
        self._settings = get_settings()

    @staticmethod
    def checksum(address: str) -> str:
        return Web3.to_checksum_address(address)

    def _get_contract(self, w3: Web3, contract_address: str):
        return w3.eth.contract(address=self.checksum(contract_address), abi=ERC4907_ABI)

    def get_onchain_nft_state(self, chain: str, contract_address: str, token_id: int) -> dict[str, Any]:
        """Fetch ownerOf, tokenURI, userOf, userExpires, and ERC-4907 support from free RPC."""

        def _query(w3: Web3) -> dict[str, Any]:
            contract = self._get_contract(w3, contract_address)
            owner = contract.functions.ownerOf(token_id).call()

            token_uri = ""
            try:
                token_uri = contract.functions.tokenURI(token_id).call()
            except Exception:
                token_uri = ""

            supports_erc4907 = False
            try:
                supports_erc4907 = contract.functions.supportsInterface(ERC4907_INTERFACE_ID).call()
            except Exception:
                supports_erc4907 = False

            current_user = ZERO_ADDRESS
            user_expires = 0
            try:
                current_user = contract.functions.userOf(token_id).call()
                user_expires = int(contract.functions.userExpires(token_id).call())
                supports_erc4907 = True
            except (ContractLogicError, Exception):
                # Contract may only implement ERC-721 without ERC-4907
                pass

            now = int(time.time())
            is_currently_rented = (
                current_user != ZERO_ADDRESS and user_expires > now
            )

            return {
                "owner": owner,
                "token_uri": token_uri,
                "supports_erc4907": supports_erc4907,
                "current_user": current_user,
                "user_expires": user_expires,
                "is_currently_rented": is_currently_rented,
            }

        state, used_rpc = self._manager.execute_with_failover(chain, _query)
        state["rpc_used"] = used_rpc
        return state

    async def fetch_metadata(self, token_uri: str) -> dict[str, Any] | None:
        """Resolve tokenURI from base64 data URI, HTTP(S), or free IPFS gateways."""
        if not token_uri:
            return None

        if token_uri.startswith("data:application/json;base64,"):
            encoded = token_uri.split(",", 1)[1]
            return json.loads(base64.b64decode(encoded).decode("utf-8"))

        urls: list[str] = []
        if token_uri.startswith("ipfs://"):
            cid_path = token_uri.removeprefix("ipfs://").lstrip("/")
            urls = [f"{gw}{cid_path}" for gw in IPFS_GATEWAYS]
        elif token_uri.startswith(("http://", "https://")):
            urls = [token_uri]
        else:
            return None

        async with httpx.AsyncClient(timeout=self._settings.rpc_timeout_seconds, follow_redirects=True) as client:
            for url in urls:
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        return resp.json()
                except Exception:
                    continue
        return None

    def build_set_user_tx(
        self,
        chain: str,
        contract_address: str,
        token_id: int,
        renter_address: str,
        expires_timestamp: int,
    ) -> dict[str, Any]:
        """Build an unsigned ERC-4907 setUser(tokenId, user, expires) transaction payload."""
        chain_id = self._manager.get_chain_id(chain)
        checksum_contract = self.checksum(contract_address)
        checksum_renter = self.checksum(renter_address)

        def _encode(w3: Web3) -> str:
            contract = self._get_contract(w3, checksum_contract)
            return contract.encode_abi(
                "setUser",
                args=[token_id, checksum_renter, expires_timestamp],
            )

        calldata, used_rpc = self._manager.execute_with_failover(chain, _encode)
        return {
            "chain": chain,
            "chain_id": chain_id,
            "to": checksum_contract,
            "data": calldata,
            "value": "0",
            "rpc_used": used_rpc,
        }

    def verify_tx_success(self, chain: str, tx_hash: str) -> dict[str, Any]:
        """Verify on-chain transaction receipt via free RPC."""

        def _get_receipt(w3: Web3) -> dict[str, Any]:
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            return {
                "status": receipt["status"],
                "block_number": receipt["blockNumber"],
                "from": receipt["from"],
                "to": receipt["to"],
            }

        receipt_info, used_rpc = self._manager.execute_with_failover(chain, _get_receipt)
        receipt_info["rpc_used"] = used_rpc
        return receipt_info


nft_service = NFTService()
