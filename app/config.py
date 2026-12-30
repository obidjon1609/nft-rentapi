import secrets
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "NFT Rent API (ERC-4907)"
    # Without a local .env, never expose the API using a public fallback key.
    api_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    database_url: str = "sqlite:///./nft_rent.db"
    alchemy_api_key: str = ""
    moralis_api_key: str = ""
    rpc_timeout_seconds: float = 8.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


# Free public RPC endpoints with automatic failover order per EVM chain
CHAIN_CONFIG: dict[str, dict] = {
    "sepolia": {
        "chain_id": 11155111,
        "name": "Ethereum Sepolia",
        "rpcs": [
            "https://ethereum-sepolia-rpc.publicnode.com",
            "https://1rpc.io/sepolia",
            "https://rpc.sepolia.org",
        ],
    },
    "polygon": {
        "chain_id": 137,
        "name": "Polygon Mainnet",
        "rpcs": [
            "https://polygon-bor-rpc.publicnode.com",
            "https://1rpc.io/matic",
            "https://polygon-rpc.com",
        ],
    },
    "base": {
        "chain_id": 8453,
        "name": "Base Mainnet",
        "rpcs": [
            "https://base-rpc.publicnode.com",
            "https://1rpc.io/base",
            "https://mainnet.base.org",
        ],
    },
    "base_sepolia": {
        "chain_id": 84532,
        "name": "Base Sepolia",
        "rpcs": [
            "https://base-sepolia-rpc.publicnode.com",
            "https://sepolia.base.org",
        ],
    },
}

IPFS_GATEWAYS: list[str] = [
    "https://ipfs.io/ipfs/",
    "https://dweb.link/ipfs/",
    "https://cloudflare-ipfs.com/ipfs/",
]


@lru_cache
def get_settings() -> Settings:
    return Settings()
