from typing import Any, Callable
from web3 import Web3
from web3.exceptions import Web3Exception

from app.config import CHAIN_CONFIG, get_settings


class UnsupportedChainError(ValueError):
    """Raised when an unsupported EVM chain identifier is requested."""


class AllProvidersFailedError(RuntimeError):
    """Raised when all configured free/optional RPC providers fail for a chain."""


class FreeProviderManager:
    """Manages free public EVM RPC providers with automatic failover."""

    def __init__(self) -> None:
        self._settings = get_settings()

    def get_rpc_urls(self, chain: str) -> list[str]:
        if chain not in CHAIN_CONFIG:
            supported = ", ".join(CHAIN_CONFIG.keys())
            raise UnsupportedChainError(f"Unsupported chain '{chain}'. Supported: {supported}")

        urls: list[str] = []
        # Optional free-tier Alchemy endpoint takes priority if user configured an API key
        if self._settings.alchemy_api_key:
            alchemy_hosts = {
                "sepolia": "eth-sepolia.g.alchemy.com",
                "polygon": "polygon-mainnet.g.alchemy.com",
                "base": "base-mainnet.g.alchemy.com",
                "base_sepolia": "base-sepolia.g.alchemy.com",
            }
            if host := alchemy_hosts.get(chain):
                urls.append(f"https://{host}/v2/{self._settings.alchemy_api_key}")

        urls.extend(CHAIN_CONFIG[chain]["rpcs"])
        return urls

    def get_chain_id(self, chain: str) -> int:
        if chain not in CHAIN_CONFIG:
            raise UnsupportedChainError(f"Unsupported chain '{chain}'")
        return CHAIN_CONFIG[chain]["chain_id"]

    def _build_web3(self, rpc_url: str) -> Web3:
        provider = Web3.HTTPProvider(
            rpc_url,
            request_kwargs={"timeout": self._settings.rpc_timeout_seconds},
        )
        return Web3(provider)

    def execute_with_failover(self, chain: str, fn: Callable[[Web3], Any]) -> tuple[Any, str]:
        """Run a Web3 callable across configured RPCs, returning (result, used_rpc_url)."""
        errors: list[str] = []
        for rpc_url in self.get_rpc_urls(chain):
            try:
                w3 = self._build_web3(rpc_url)
                result = fn(w3)
                return result, rpc_url
            except (Web3Exception, OSError, TimeoutError, ValueError) as exc:
                errors.append(f"{rpc_url}: {exc}")
                continue

        raise AllProvidersFailedError(
            f"All RPC providers failed for chain '{chain}': {'; '.join(errors)}"
        )

    def check_providers_status(self) -> dict[str, Any]:
        """Check connectivity and latest block number across all supported chains."""
        status: dict[str, Any] = {}
        for chain, cfg in CHAIN_CONFIG.items():
            try:
                block_number, used_rpc = self.execute_with_failover(
                    chain, lambda w3: w3.eth.block_number
                )
                status[chain] = {
                    "name": cfg["name"],
                    "chain_id": cfg["chain_id"],
                    "healthy": True,
                    "active_rpc": used_rpc,
                    "block_number": block_number,
                }
            except AllProvidersFailedError as exc:
                status[chain] = {
                    "name": cfg["name"],
                    "chain_id": cfg["chain_id"],
                    "healthy": False,
                    "active_rpc": None,
                    "error": str(exc),
                }
        return status


provider_manager = FreeProviderManager()
