import os
import sys
import json
import webbrowser
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from dotenv import load_dotenv

from scraper import CompetitorCommentScraper
from classifier import LeadIntentClassifier
from notifier import FirstContactDispatcher
from dm_mediator import InDMMediator
from voice_agent import VoicePreCallAgent
from crm_sync import GoldenLeadsCRMSync
from pitch_generator import TrojanHorsePitchGenerator
from phase1_radar import run_phase1_pipeline
from phase2_mediator import run_phase2_pipeline
from phase3_voice import run_phase3_pipeline

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
STATIC_DIR = BASE_DIR / "static"


def ensure_pipeline_data():
    """
    Ensures Phases 1, 2, and 3 have generated initial output data so the dashboard
    loads rich data immediately on first boot.
    """
    OUTPUT_DIR.mkdir(exist_ok=True)
    if not (OUTPUT_DIR / "phase3_golden_leads.json").exists():
        run_phase1_pipeline()
        run_phase2_pipeline()
        run_phase3_pipeline()


def load_json_file(path: Path, default):
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


class LeadSniperDashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format, *args):
        # Clean minimal console logs
        pass

    def _send_json(self, data: dict, status: int = 200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/audit/"):
            audit_html = (STATIC_DIR / "audit.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(audit_html)))
            self.end_headers()
            self.wfile.write(audit_html)
            return

        if parsed.path.startswith("/api/pitch/"):
            slug = parsed.path.split("/")[-1]
            generator = TrojanHorsePitchGenerator(BASE_DIR)
            pitch = generator.get_pitch_by_slug(slug)
            if pitch:
                return self._send_json(pitch)
            return self._send_json({"error": "Pitch not found"}, status=404)

        if parsed.path == "/api/pitches":
            generator = TrojanHorsePitchGenerator(BASE_DIR)
            return self._send_json({"pitches": generator.get_all_pitches()})

        if parsed.path == "/api/state":
            config = load_json_file(BASE_DIR / "targets.json", {})
            all_analyzed = load_json_file(OUTPUT_DIR / "phase1_all_comments.json", [])
            hot_leads = load_json_file(OUTPUT_DIR / "phase1_hot_leads.json", [])
            voice_queue = load_json_file(OUTPUT_DIR / "phase2_voice_queue.json", [])
            all_voice = load_json_file(OUTPUT_DIR / "phase3_all_voice_results.json", [])
            golden_leads = load_json_file(OUTPUT_DIR / "phase3_golden_leads.json", [])

            if not all_analyzed:
                all_analyzed = hot_leads

            crm = GoldenLeadsCRMSync(BASE_DIR)
            crm.export_golden_csv(golden_leads)

            return self._send_json(
                {
                    "config": config,
                    "phase1_all_comments": all_analyzed,
                    "phase1_hot_leads": hot_leads,
                    "phase2_voice_queue": voice_queue,
                    "phase3_all_voice": all_voice,
                    "phase3_golden_leads": golden_leads,
                    "metrics": {
                        "total_comments_scanned": len(all_analyzed),
                        "junk_filtered_phase1": len(all_analyzed) - len(hot_leads),
                        "hot_buyers_snatched": len(hot_leads),
                        "phones_captured_phase2": len(voice_queue),
                        "dm_filtered_phase2": len(hot_leads) - len(voice_queue),
                        "voice_calls_completed": len(all_voice),
                        "voice_filtered_phase3": len(all_voice) - len(golden_leads),
                        "golden_leads_delivered": len(golden_leads),
                    },
                }
            )

        if parsed.path == "/api/export-csv":
            golden_leads = load_json_file(OUTPUT_DIR / "phase3_golden_leads.json", [])
            crm = GoldenLeadsCRMSync(BASE_DIR)
            csv_path = crm.export_golden_csv(golden_leads)
            data = csv_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition", 'attachment; filename="golden_leads_for_owner.csv"'
            )
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        body = self._read_body()

        # 1. Live Phase 1 Comment Intent & DM Hook Tester
        if parsed.path == "/api/analyze-comment":
            config = load_json_file(BASE_DIR / "targets.json", {})
            classifier = LeadIntentClassifier(client_profile=config.get("client_profile", {}))
            comment_item = {
                "comment_id": "live_test",
                "competitor_handle": body.get("competitor_handle", "livspace").lstrip("@"),
                "post_url": "https://www.instagram.com/",
                "post_caption": body.get("post_caption", "Competitor Showcase Post"),
                "commenter_username": body.get("username", "prospect_user").lstrip("@"),
                "commenter_full_name": body.get("full_name", "Prospect"),
                "comment_text": body.get("comment_text", ""),
            }
            result = classifier.analyze_comment(comment_item)
            return self._send_json({"result": result})

        # 2. Live Phase 2 In-DM AI Chat Mediator Endpoint
        if parsed.path == "/api/dm-mediate":
            config = load_json_file(BASE_DIR / "targets.json", {})
            mediator = InDMMediator(client_profile=config.get("client_profile", {}))
            lead_state = body.get("lead_state", {})
            buyer_message = body.get("buyer_message", "")
            updated = mediator.process_buyer_reply(lead_state, buyer_message)
            return self._send_json({"lead_state": updated})

        # 3. Live Phase 3 Voice Pre-Call Evaluator Endpoint
        if parsed.path == "/api/voice-evaluate":
            config = load_json_file(BASE_DIR / "targets.json", {})
            agent = VoicePreCallAgent(client_profile=config.get("client_profile", {}))
            lead = body.get("lead", {})
            transcript = body.get("transcript", [])
            result = agent.evaluate_call_transcript(lead, transcript, call_duration_sec=58)
            return self._send_json({"result": result})

        # 4. Update Client Profile & Competitor Config (targets.json) and Re-run Pipeline
        if parsed.path == "/api/save-config":
            new_config = body.get("config", {})
            if new_config:
                with open(BASE_DIR / "targets.json", "w", encoding="utf-8") as f:
                    json.dump(new_config, f, indent=2, ensure_ascii=False)
                run_phase1_pipeline()
                run_phase2_pipeline()
                run_phase3_pipeline()
            return self._send_json({"ok": True})

        # 5. Update Deal Status on a Golden Lead
        if parsed.path == "/api/update-lead-status":
            username = body.get("username")
            new_status = body.get("deal_status")
            golden_path = OUTPUT_DIR / "phase3_golden_leads.json"
            golden_leads = load_json_file(golden_path, [])
            for lead in golden_leads:
                if lead.get("username") == username:
                    lead["deal_status"] = new_status
            with open(golden_path, "w", encoding="utf-8") as f:
                json.dump(golden_leads, f, indent=2, ensure_ascii=False)
            return self._send_json({"ok": True, "golden_leads": golden_leads})

        # 6. Generate Trojan Horse Client Pitch Audit
        if parsed.path == "/api/generate-pitch":
            generator = TrojanHorsePitchGenerator(BASE_DIR)
            prospect_company = body.get("prospect_company", "Apex Luxury Studio")
            owner_name = body.get("prospect_owner_name", "Founder")
            niche = body.get("niche", "Turnkey Interiors")
            city = body.get("city", "Mumbai")
            competitors = body.get("competitors", ["livspace", "homelane_india"])
            avg_ticket = body.get("avg_ticket_value", "₹20 Lakhs / $25,000")

            audit = generator.generate_audit(
                prospect_company=prospect_company,
                prospect_owner_name=owner_name,
                niche=niche,
                city=city,
                competitors=competitors,
                avg_ticket_value=avg_ticket,
            )
            return self._send_json({"audit": audit})

        return self._send_json({"error": "Unknown endpoint"}, status=404)


def run_server(port: int = 8050, open_browser: bool = False):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    STATIC_DIR.mkdir(exist_ok=True)
    ensure_pipeline_data()

    # Cloud hosts (Render, Railway, Heroku) inject the PORT environment variable
    # and require binding to 0.0.0.0 so external web traffic can connect.
    cloud_port = int(os.environ.get("PORT", port))
    server = HTTPServer(("0.0.0.0", cloud_port), LeadSniperDashboardHandler)
    url = f"http://0.0.0.0:{cloud_port}"
    print(f"\n=======================================================")
    print(f" 🚀 LEADSNIPER AI — PHASE 4 WEB COMMAND CENTER LIVE!")
    print(f" 👉 Running on port: {cloud_port}")
    print(f"=======================================================\n")

    if open_browser:
        webbrowser.open(f"http://localhost:{cloud_port}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down LeadSniper Web Command Center...")
        server.server_close()


if __name__ == "__main__":
    open_flag = "--open" in sys.argv
    run_server(port=8050, open_browser=open_flag)
