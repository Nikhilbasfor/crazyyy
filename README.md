# Relay — Autonomous Outbound & 24/7 AI Voice Operations

Full-stack B2B agency platform & multi-tenant client portal powered by **FastAPI**, **Supabase PostgreSQL**, **Google Gemini 2.5 Flash**, **Microsoft Edge Neural TTS**, and a **React + TypeScript + Tailwind + Framer Motion** interface.

## Core Engines
1. **24/7 AI Voice Receptionist (Missed-Call Saver)**
   - Live browser microphone simulator & interactive public showcase sandbox
   - Natural neural speech synthesis via `edge-tts` ($0 cost)
   - Production Twilio TwiML voice webhook (`/api/voice/twilio/incoming/{client_slug}`)
   - Vapi.ai server webhook (`/api/voice/vapi/webhook`)
   - 1-line embeddable website voice widget (`/widget/{client_slug}.js`)
2. **Automated Outbound Lead Machine**
   - Multi-source business discovery (Apify Google Maps + automatic zero-cost Web/OSM crawler)
   - Concurrent website crawler for verified business email extraction & site context
   - Gemini 2.5 Flash 1-to-1 cold email personalizer
   - Multi-inbox SMTP dispatcher (Brevo Free 300/day, Gmail App Password, Outlook) with daily caps & pacing
3. **Branded Client Portals (`/portal/{client_slug}`)**
   - Passcode-protected per-client portal displaying captured calls, transcripts, outbound pipeline, live AI script editor, and 2-minute forwarding setup.

## Run Locally
```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

## Rebuild Frontend
```bash
cd frontend
npm install
npm run build
```

## Render Deployment
- **Runtime:** Python 3
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Root Directory:** *(leave blank — app lives at repository root)*
