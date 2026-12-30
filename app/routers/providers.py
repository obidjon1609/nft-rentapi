from fastapi import APIRouter, Depends
from app.auth import require_api_key
from app.services.provider_manager import provider_manager

router = APIRouter(tags=["Providers & Health"])


@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.get("/providers/status", dependencies=[Depends(require_api_key)])
def providers_status():
    """Check live connectivity and block heights across free public EVM RPC providers."""
    return {"chains": provider_manager.check_providers_status()}
