import base64
import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db.database import Base, get_db
from app.main import app
from app.services.nft_service import nft_service

# In-memory SQLite for isolated API tests
TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)
Base.metadata.create_all(bind=TEST_ENGINE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)
API_HEADERS = {"X-API-Key": get_settings().api_key}

OWNER = "0x1111111111111111111111111111111111111111"
RENTER = "0x2222222222222222222222222222222222222222"
CONTRACT = "0x3333333333333333333333333333333333333333"


def test_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_unauthorized_without_api_key():
    resp = client.get("/api/v1/listings")
    assert resp.status_code == 401
    resp_bad = client.get("/api/v1/listings", headers={"X-API-Key": "wrong-key"})
    assert resp_bad.status_code == 401


def test_get_nft_details_with_base64_metadata(monkeypatch):
    meta = {"name": "Rentable Sword #1", "description": "ERC-4907 item"}
    b64 = base64.b64encode(json.dumps(meta).encode()).decode()

    monkeypatch.setattr(
        nft_service,
        "get_onchain_nft_state",
        lambda chain, contract, token_id: {
            "owner": OWNER,
            "token_uri": f"data:application/json;base64,{b64}",
            "supports_erc4907": True,
            "current_user": "0x0000000000000000000000000000000000000000",
            "user_expires": 0,
            "is_currently_rented": False,
            "rpc_used": "https://ethereum-sepolia-rpc.publicnode.com",
        },
    )

    resp = client.get(f"/api/v1/nfts/sepolia/{CONTRACT}/1", headers=API_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["owner"] == OWNER
    assert data["supports_erc4907"] is True
    assert data["metadata"]["name"] == "Rentable Sword #1"


def test_full_rental_flow(monkeypatch):
    monkeypatch.setattr(
        nft_service,
        "get_onchain_nft_state",
        lambda chain, contract, token_id: {
            "owner": OWNER,
            "token_uri": "",
            "supports_erc4907": True,
            "current_user": "0x0000000000000000000000000000000000000000",
            "user_expires": 0,
            "is_currently_rented": False,
            "rpc_used": "https://ethereum-sepolia-rpc.publicnode.com",
        },
    )
    monkeypatch.setattr(
        nft_service,
        "verify_tx_success",
        lambda chain, tx_hash: {
            "status": 1,
            "block_number": 7000001,
            "from": RENTER,
            "to": CONTRACT,
            "rpc_used": "https://ethereum-sepolia-rpc.publicnode.com",
        },
    )

    # 1. Create listing
    create_resp = client.post(
        "/api/v1/listings",
        headers=API_HEADERS,
        json={
            "chain": "sepolia",
            "contract_address": CONTRACT,
            "token_id": 42,
            "owner_address": OWNER,
            "price_per_day_wei": "1000000000000000",
            "min_days": 1,
            "max_days": 7,
        },
    )
    assert create_resp.status_code == 201
    listing_id = create_resp.json()["id"]

    # 2. List active listings (v1 & v2)
    list_resp = client.get("/api/v1/listings?chain=sepolia", headers=API_HEADERS)
    assert list_resp.status_code == 200
    assert any(item["id"] == listing_id for item in list_resp.json())

    v2_list_resp = client.get("/api/v2/listings?chain=sepolia&limit=10&offset=0", headers=API_HEADERS)
    assert v2_list_resp.status_code == 200
    assert v2_list_resp.json()["version"] == "v2"
    assert v2_list_resp.json()["total"] >= 1

    # 3. Prepare rental (builds ERC-4907 setUser calldata)
    prep_resp = client.post(
        "/api/v1/rentals/prepare",
        headers=API_HEADERS,
        json={"listing_id": listing_id, "renter_address": RENTER, "days": 3},
    )
    assert prep_resp.status_code == 200
    prep_data = prep_resp.json()
    assert prep_data["total_price_wei"] == "3000000000000000"
    assert prep_data["tx_payload"]["to"] == CONTRACT
    assert prep_data["tx_payload"]["data"].startswith("0x")

    # 4. Confirm rental
    confirm_resp = client.post(
        "/api/v1/rentals/confirm",
        headers=API_HEADERS,
        json={"rental_id": prep_data["rental_id"], "tx_hash": "0x" + "ab" * 32},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "active"

    # 5. Active rentals endpoint
    active_resp = client.get("/api/v1/rentals/active", headers=API_HEADERS)
    assert active_resp.status_code == 200
    assert len(active_resp.json()) >= 1


def test_v2_chains():
    resp = client.get("/api/v2/chains", headers=API_HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["version"] == "v2"
    assert len(data["chains"]) >= 4
