# ⚡ LeadSniper AI — Autonomous Competitor Lead Interception & AI Mediator Engine

> An autonomous pipeline that intercepts high-intent commercial buyers asking for pricing on competitor social media posts, qualifies them through an In-DM AI Mediator and a 60-Second AI Voice Pre-Call, and delivers a pre-screened "Golden List" to business owners with 0% sales rejection.

---

## 🎯 The Core Problem & The Golden Solution
- **The Problem:** 95% of social media comments are junk, but the 5% asking *"How much?"* or *"Do you service my city?"* on famous competitor pages get ignored because the competitor is too busy.
- **The LeadSniper Solution:** 
  1. **Phase 1 (Competitor Radar):** Scrapes competitor Instagram comments in real time and uses **Google Gemini** to discard noise and isolate commercial buyers.
  2. **Phase 2 (In-DM AI Mediator):** Sends a respectful, value-first direct message with 1-click zero-ban links (`https://ig.me/m/<username>`), chats naturally, filters window-shoppers, and extracts verified phone numbers.
  3. **Phase 3 (60s AI Voice Pre-Call):** Automatically calls the buyer, introduces itself transparently as the intake coordinator, verifies exact budget, timeline, and scope, and weeds out low-ticket repairs.
  4. **Phase 4 (Owner Web Command Center & CRM):** Displays the final "Golden List" of qualified buyers with verified budgets and callback slots, plays two-way voice audio, and exports directly to Google Sheets / HubSpot.

---

## 🚀 Quick Start (Running Locally)

### 1. Clone the repository
```bash
git clone https://github.com/Nikhilbasfor/crazyyy.git
cd crazyyy
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure API Keys
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Add your free Google Gemini API key:
- Get a free key at [Google AI Studio](https://aistudio.google.com/app/apikey)
```env
GEMINI_API_KEY=your_gemini_api_key
```

### 4. Launch the Web Command Center UI
Double-click `start_dashboard.bat` or run:
```bash
python app.py --open
```
Open in your browser: **`http://localhost:8050`**

---

## 📂 Project Structure
```
crazyyy/
├── app.py                  # Phase 4 Web Server & REST API
├── classifier.py           # Phase 1 AI Intent Brain (Google Gemini Flash)
├── scraper.py              # Phase 1 Multi-mode Comment Scraper
├── notifier.py             # Phase 2 1-Click Instagram DM Dispatcher & Telegram Alerts
├── dm_mediator.py          # Phase 2 In-DM Conversational AI Mediator
├── voice_agent.py          # Phase 3 60-Second AI Voice Pre-Call Agent (Vapi + Windows TTS)
├── crm_sync.py             # Phase 4 Golden Leads CSV & Google Sheets Exporter
├── phase1_radar.py         # CLI Runner: Phase 1
├── phase2_mediator.py      # CLI Runner: Phase 2 (includes --interactive mode)
├── phase3_voice.py         # CLI Runner: Phase 3 (includes --interactive --speak audio mode)
├── targets.json            # Client Offer & Competitor Watchlist Configuration
├── start_dashboard.bat     # 1-Click Windows Dashboard Launcher
├── static/
│   └── index.html          # Sleek Dark-Mode Web Command Center UI
└── output/                 # Generated Hot Leads, Voice Queue, and Golden Dossier
```

---

## 🛡️ Zero-Ban Safety Architecture
- No spam blasting from single accounts.
- Uses 1-click deep links (`ig.me/m/...`) from real verified brand accounts.
- 100% human-in-the-loop approval or gentle pacing to respect platform limits.

---

## 👥 Co-Founders
Built with high-velocity agentic architecture. Ready to scale and monetize.
