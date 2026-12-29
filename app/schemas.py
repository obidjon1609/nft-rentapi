from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class ListingCreateRequest(BaseModel):
    chain: str = Field(..., examples=["sepolia"])
    contract_address: str = Field(..., examples=["0x1234567890abcdef1234567890abcdef12345678"])
    token_id: int = Field(..., ge=0)
    owner_address: str = Field(..., examples=["0xabcdefabcdefabcdefabcdefabcdefabcdefabcd"])
    price_per_day_wei: str = Field(..., examples=["10000000000000000"])
    min_days: int = Field(default=1, ge=1)
    max_days: int = Field(default=30, ge=1, le=365)
    skip_owner_check: bool = Field(
        default=False,
        description="Optional flag for local testing; in production keep False to verify on-chain ownerOf.",
    )


class ListingResponse(BaseModel):
    id: int
    chain: str
    contract_address: str
    token_id: int
    owner_address: str
    price_per_day_wei: str
    min_days: int
    max_days: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RentPrepareRequest(BaseModel):
    listing_id: int
    renter_address: str
    days: int = Field(..., ge=1, le=365)


class RentPrepareResponse(BaseModel):
    rental_id: int
    listing_id: int
    renter_address: str
    days: int
    expires_timestamp: int
    total_price_wei: str
    tx_payload: dict[str, Any]


class RentConfirmRequest(BaseModel):
    rental_id: int
    tx_hash: str


class RentalResponse(BaseModel):
    id: int
    listing_id: int
    renter_address: str
    tx_hash: str | None
    started_at: datetime
    expires_at: datetime
    total_price_wei: str
    status: str

    model_config = {"from_attributes": True}
