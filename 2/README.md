# RankAI — AI Search Capture (GEO) Execution Engine (Project 2)

RankAI measures where brands are invisible inside live AI answers (Gemini / Google AI / ChatGPT / Perplexity) and deploys hosted AI-readable Authority Hubs (`llms.txt`, structured comparisons, JSON-LD schema, citation packs) with tracked WhatsApp lead attribution.

## Architecture
- **Backend:** FastAPI (`app/main.py`, `app/api/routes.py`)
- **Database:** SQLAlchemy (`app/db/models.py`) — SQLite locally, Supabase PostgreSQL in production (`DATABASE_URL`)
- **Auth:** HMAC-SHA256 signed HTTP-only session cookie (`app/core/security.py`)
- **GEO Audit Engine:** Gemini 2.5 Flash + Live Google Search Grounding (`app/services/geo_scanner.py`)
- **Frontend:** Tailwind CSS + Lucide SVG Icons + Chart.js (`app/templates/`)

## Run Locally
```powershell
cd d:\Desktop\Crazy\2
pip install -r requirements.txt
python -m app.main
```
Open `http://localhost:8080` (default local login: `admin` / `rankai2026`).
