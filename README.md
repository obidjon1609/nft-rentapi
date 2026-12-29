# NFT Rent API (ERC-4907 + Free EVM RPC Providers)

FastAPI + `web3.py` asosida qurilgan **ERC-4907 NFT ijara (rent) API**. Hech qanday pullik API kalitsiz ham **PublicNode**, **1RPC**, va rasmiy public RPC tugunlari orqali ishlaydi (avtomatik failover bilan).

## Xususiyatlar
- **Bepul RPC Failover**: `sepolia`, `polygon`, `base`, `base_sepolia` tarmoqlari uchun bir nechta bepul RPC zaxiralari.
- **ERC-4907 On-Chain o'qish**: `ownerOf`, `userOf`, `userExpires`, `tokenURI` + bepul IPFS gatewaylardan metadata yuklash.
- **Ijara oqimi (Rental Flow)**: E'lon yaratish (`POST /listings`), `setUser` tranzaksiya tayyorlash (`POST /rentals/prepare`), va on-chain tasdiqlash (`POST /rentals/confirm`).
- **Ixtiyoriy Free-Tier API kalitlar**: `.env` orqali `ALCHEMY_API_KEY` qo'shilsa, avtomatik birinchi navbatda ishlatiladi.

## Ishga tushirish

```powershell
cd C:\Users\obidj\nft-rent-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Swagger UI: `http://127.0.0.1:8000/docs`

## Testlar

```powershell
pytest -v
```
