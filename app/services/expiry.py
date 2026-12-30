from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.models import RentalRecord


def sync_expired_rentals(db: Session) -> None:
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
