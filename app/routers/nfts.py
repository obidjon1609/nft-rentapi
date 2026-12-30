from fastapi import APIRouter, Depends, HTTPException
from app.auth import require_api_key
from app.services.nft_service import nft_service
from app.services.provider_manager import AllProvidersFailedError, UnsupportedChainError

router = APIRouter(
    prefix="/nfts",
    tags=["NFT On-Chain State"],
    dependencies=[Depends(require_api_key)],
)


@router.get("/{chain}/{contract_address}/{token_id}")
async def get_nft_details(chain: str, contract_address: str, token_id: int):
    """Fetch live ERC-4907 ownership, renter, expiration, and metadata via free RPC + IPFS."""
    try:
        state = nft_service.get_onchain_nft_state(chain, contract_address, token_id)
    except UnsupportedChainError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AllProvidersFailedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid address or tokenId: {exc}") from exc

    metadata = await nft_service.fetch_metadata(state["token_uri"])
    return {
        "chain": chain,
        "contract_address": nft_service.checksum(contract_address),
        "token_id": token_id,
        **state,
        "metadata": metadata,
    }
