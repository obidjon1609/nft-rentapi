# NFT Rent API (ERC-4907)

FastAPI orqali EVM tarmoqlari va ERC-4907 NFT ijara e’lonlari bilan ishlash mumkin.

## Render’da API v2

[Deploy to Render](https://render.com/deploy?repo=https://github.com/obidjon1609/nft-rentapi)

`render.yaml` bitta bepul Python servisni ishga tushiradi. Render yangi `API_KEY` yaratadi. Kalitni xizmatning **Environment** bo‘limidan olib, serveringizda saqlang. Uni URL, frontend kodi, loglar yoki Git’ga yozmang. Avval repoda saqlangan kalitni qayta ishlatmang.

| GET manzili | Vazifasi | Kalit |
| --- | --- | --- |
| `/api/v2` | Versiya va manzillar | Kerak emas |
| `/health` | Baza mavjudligini tekshiradi | Kerak emas |
| `/docs` | Swagger UI | Kerak emas |
| `/api/v2/chains` | Sepolia, Polygon, Base va Base Sepolia | `X-API-Key` |
| `/api/v2/listings?chain=sepolia&status=active&limit=20&offset=0` | E’lonlarni filtrlash va sahifalash | `X-API-Key` |

`limit` 1 dan 100 gacha bo‘ladi. `offset` kamida 0 bo‘lishi kerak. `/listings` faqat xizmat bazasidagi e’lonlarni qaytaradi. U blokcheyndan e’lonlarni avtomatik yig‘maydi. Muddat tugagan ijaralar ro‘yxat o‘qilganda yangilanadi.

Bepul servisdagi SQLite bazasi bo‘sh boshlanadi. Qayta ishga tushish, uyqu rejimi yoki yangi deploy vaqtida lokal ma’lumotlar yo‘qolishi mumkin. Doimiy e’lonlar uchun tashqi baza, unga mos SQLAlchemy drayveri va e’lonlarni kiritadigan manba kerak. Ushbu xizmatda v1 va ijara yaratish amallari yopiq.

### V2 ni mahalliy sinash

PowerShell’da loyiha papkasidan ishga tushiring. Bu buyruqlar faqat joriy terminal sessiyasi uchun vaqtinchalik kalit yaratadi.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-v2.txt
$env:API_KEY = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m uvicorn app.v2_main:app --host 127.0.0.1 --port 8000
```

### To‘liq mahalliy ilova

`app.main:app` v1 va v2 marshrutlarini birga ochadi. `/api/v1/nfts` orqali NFT haqida ma’lumot olinadi. Ijara oqimida `POST /api/v1/listings`, `POST /api/v1/rentals/prepare` va `POST /api/v1/rentals/confirm` ishlatiladi. Mahalliy sinov uchun `.env.example` asosida `.env` yarating va yangi, tasodifiy `API_KEY` belgilang. `ALCHEMY_API_KEY` ixtiyoriy. Ochiq RPC tugunlari zaxira sifatida ishlaydi.

```powershell
python -m pip install -r requirements.txt
python -m pytest tests -q
python -m uvicorn app.main:app --reload
```
