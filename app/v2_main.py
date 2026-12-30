"""Render entry point. Keep the v1 write and RPC endpoints off this service."""

import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import Base, engine, get_db
from app.db.models import RentalListing
from app.routers.v2 import router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # A local .env file or a development default must never enable this service.
    key = os.environ.get("API_KEY", "")
    if (
        len(key) < 32
        or not key.isascii()
        or not key.isprintable()
        or key.strip() != key
        or key == "change-me-to-a-secure-random-key"
        or key != get_settings().api_key
    ):
        raise RuntimeError("Set API_KEY to a new random server secret of at least 32 characters")
    Base.metadata.create_all(bind=engine)
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title=get_settings().app_name,
    version="2.0.0",
    description="ERC-4907 chains and paginated listings. Send the API key in X-API-Key.",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/", include_in_schema=False)
@app.get("/api/v2", tags=["Service"])
def index():
    return {
        "version": "v2",
        "docs": "/docs",
        "health": "/health",
        "chains": "/api/v2/chains",
        "listings": "/api/v2/listings",
        "authentication": "X-API-Key",
    }


@app.get("/health", tags=["Service"])
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(RentalListing.id).limit(1)).first()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok"}
