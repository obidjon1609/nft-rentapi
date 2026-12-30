from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.config import CHAIN_CONFIG
from app.db.database import get_db
from app.db.models import RentalListing
from app.schemas import ListingResponse
from app.services.expiry import sync_expired_rentals

router = APIRouter(
    prefix="/api/v2",
    tags=["API v2"],
    dependencies=[Depends(require_api_key)],
)


@router.get("/chains")
def list_supported_chains():
    """Return supported EVM chains and configured free RPC count (v2)."""
    return {
        "version": "v2",
        "chains": [
            {
                "key": key,
                "name": cfg["name"],
                "chain_id": cfg["chain_id"],
                "free_rpc_count": len(cfg["rpcs"]),
            }
            for key, cfg in CHAIN_CONFIG.items()
        ],
    }


@router.get("/listings")
def list_listings_v2(
    chain: str | None = None,
    status: str | None = "active",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """Paginated listings endpoint for API v2."""
    sync_expired_rentals(db)
    query = db.query(RentalListing)
    if chain:
        query = query.filter(RentalListing.chain == chain)
    if status:
        query = query.filter(RentalListing.status == status)

    total = query.count()
    items = (
        query.order_by(RentalListing.created_at.desc(), RentalListing.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "version": "v2",
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [ListingResponse.model_validate(item) for item in items],
    }
