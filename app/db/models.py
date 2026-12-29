from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class RentalListing(Base):
    __tablename__ = "rental_listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    chain: Mapped[str] = mapped_column(String(32), index=True)
    contract_address: Mapped[str] = mapped_column(String(64), index=True)
    token_id: Mapped[int] = mapped_column(Integer, index=True)
    owner_address: Mapped[str] = mapped_column(String(64), index=True)
    price_per_day_wei: Mapped[str] = mapped_column(String(78))
    min_days: Mapped[int] = mapped_column(Integer, default=1)
    max_days: Mapped[int] = mapped_column(Integer, default=30)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    rentals: Mapped[list["RentalRecord"]] = relationship("RentalRecord", back_populates="listing")


class RentalRecord(Base):
    __tablename__ = "rental_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("rental_listings.id"), index=True)
    renter_address: Mapped[str] = mapped_column(String(64), index=True)
    tx_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    total_price_wei: Mapped[str] = mapped_column(String(78))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)

    listing: Mapped["RentalListing"] = relationship("RentalListing", back_populates="rentals")
