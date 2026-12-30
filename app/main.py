from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db.database import Base, engine
from app.routers import nfts, providers, rentals, v2

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    description="ERC-4907 NFT Rental API powered by free public EVM RPC & IPFS providers.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root healthcheck + v1 API
app.include_router(providers.router)
app.include_router(providers.router, prefix="/api/v1")
app.include_router(nfts.router, prefix="/api/v1")
app.include_router(rentals.router, prefix="/api/v1")

# v2 API
app.include_router(v2.router)
