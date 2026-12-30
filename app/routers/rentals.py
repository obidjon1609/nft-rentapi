from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import require_api_key
from app.db.database import get_db
from app.db.models import RentalListing, RentalRecord
from app.schemas import (
    ListingCreateRequest,
    ListingResponse,
    RentConfirmRequest,
    RentPrepareRequest,
    RentPrepareResponse,
    RentalResponse,
)
from app.services.nft_service import nft_service
from app.services.provider_manager import AllProvidersFailedError, UnsupportedChainError

router = APIRouter(tags=["NFT Rentals"], dependencies=[Depends(require_api_key)])


def _sync_expired_rentals(db: Session) -> None:
    """Mark rentals whose expires_at is in the past as expired and reopen their listings."""
    now = datetime.now(timezone.utc)
    active_rentals = db.query(RentalRecord).filter(RentalRecord.status == "active").all()
    changed = False
    for rental in active_rentals:
        expires_at = rental.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            rental.status = "expired"
            if rental.listing and rental.listing.status == "rented":
                rental.listing.status = "active"
            changed = True
    if changed:
        db.commit()


@router.post("/listings", response_model=ListingResponse, status_code=201)
def create_listing(payload: ListingCreateRequest, db: Session = Depends(get_db)):
    if payload.min_days > payload.max_days:
        raise HTTPException(status_code=400, detail="min_days cannot exceed max_days")

    try:
        checksum_contract = nft_service.checksum(payload.contract_address)
        checksum_owner = nft_service.checksum(payload.owner_address)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid EVM address: {exc}") from exc

    if not payload.skip_owner_check:
        try:
            state = nft_service.get_onchain_nft_state(
                payload.chain, checksum_contract, payload.token_id
            )
        except UnsupportedChainError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except AllProvidersFailedError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        if state["owner"].lower() != checksum_owner.lower():
            raise HTTPException(
                status_code=403,
                detail=f"On-chain owner is {state['owner']}, not {checksum_owner}",
            )
        if state["is_currently_rented"]:
            raise HTTPException(
                status_code=409,
                detail="NFT is currently rented on-chain and cannot be listed yet",
            )

    listing = RentalListing(
        chain=payload.chain,
        contract_address=checksum_contract,
        token_id=payload.token_id,
        owner_address=checksum_owner,
        price_per_day_wei=payload.price_per_day_wei,
        min_days=payload.min_days,
        max_days=payload.max_days,
        status="active",
    )
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


@router.get("/listings", response_model=list[ListingResponse])
def list_listings(
    chain: str | None = None,
    status: str | None = "active",
    db: Session = Depends(get_db),
):
    _sync_expired_rentals(db)
    query = db.query(RentalListing)
    if chain:
        query = query.filter(RentalListing.chain == chain)
    if status:
        query = query.filter(RentalListing.status == status)
    return query.order_by(RentalListing.created_at.desc()).all()


@router.delete("/listings/{listing_id}")
def cancel_listing(listing_id: int, db: Session = Depends(get_db)):
    listing = db.query(RentalListing).filter(RentalListing.id == listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.status == "rented":
        raise HTTPException(status_code=409, detail="Cannot cancel an actively rented listing")
    listing.status = "cancelled"
    db.commit()
    return {"id": listing_id, "status": "cancelled"}


@router.post("/rentals/prepare", response_model=RentPrepareResponse)
def prepare_rental(payload: RentPrepareRequest, db: Session = Depends(get_db)):
    _sync_expired_rentals(db)
    listing = db.query(RentalListing).filter(RentalListing.id == payload.listing_id).first()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if listing.status != "active":
        raise HTTPException(status_code=409, detail=f"Listing is not active (status={listing.status})")
    if not (listing.min_days <= payload.days <= listing.max_days):
        raise HTTPException(
            status_code=400,
            detail=f"days must be between {listing.min_days} and {listing.max_days}",
        )

    try:
        checksum_renter = nft_service.checksum(payload.renter_address)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid renter_address: {exc}") from exc

    now = datetime.now(timezone.utc)
    expires_dt = now + timedelta(days=payload.days)
    expires_ts = int(expires_dt.timestamp())
    total_price_wei = str(int(listing.price_per_day_wei) * payload.days)

    try:
        tx_payload = nft_service.build_set_user_tx(
            chain=listing.chain,
            contract_address=listing.contract_address,
            token_id=listing.token_id,
            renter_address=checksum_renter,
            expires_timestamp=expires_ts,
        )
    except UnsupportedChainError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    rental = RentalRecord(
        listing_id=listing.id,
        renter_address=checksum_renter,
        started_at=now,
        expires_at=expires_dt,
        total_price_wei=total_price_wei,
        status="pending",
    )
    db.add(rental)
    db.commit()
    db.refresh(rental)

    return RentPrepareResponse(
        rental_id=rental.id,
        listing_id=listing.id,
        renter_address=checksum_renter,
        days=payload.days,
        expires_timestamp=expires_ts,
        total_price_wei=total_price_wei,
        tx_payload=tx_payload,
    )


@router.post("/rentals/confirm", response_model=RentalResponse)
def confirm_rental(payload: RentConfirmRequest, db: Session = Depends(get_db)):
    rental = db.query(RentalRecord).filter(RentalRecord.id == payload.rental_id).first()
    if not rental:
        raise HTTPException(status_code=404, detail="Rental record not found")
    if rental.status == "active":
        return rental

    listing = rental.listing
    try:
        receipt = nft_service.verify_tx_success(listing.chain, payload.tx_hash)
    except AllProvidersFailedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to verify tx_hash: {exc}") from exc

    if receipt["status"] != 1:
        raise HTTPException(status_code=400, detail="On-chain transaction reverted (status != 1)")

    rental.tx_hash = payload.tx_hash
    rental.status = "active"
    listing.status = "rented"
    db.commit()
    db.refresh(rental)
    return rental


@router.get("/rentals/active", response_model=list[RentalResponse])
def get_active_rentals(db: Session = Depends(get_db)):
    _sync_expired_rentals(db)
    return (
        db.query(RentalRecord)
        .filter(RentalRecord.status == "active")
        .order_by(RentalRecord.expires_at.asc())
        .all()
    )
