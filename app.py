import os
import sys
import csv
import io
import json
import webbrowser
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from dotenv import load_dotenv

from live_radar import AutonomousLiveRadar

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"
STATIC_DIR = BASE_DIR / "static"
LIVE_RESULTS_FILE = OUTPUT_DIR / "live_radar_results.json"


def load_json_file(path: Path, default):
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


class LeadSniperLiveHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format, *args):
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

        if parsed.path == "/healthz":
            return self._send_json({"ok": True})

        if parsed.path == "/api/live-radar":
            data = load_json_file(LIVE_RESULTS_FILE, None)
            has_apify = bool(os.getenv("APIFY_API_TOKEN", "").strip())
            has_gemini = bool(os.getenv("GEMINI_API_KEY", "").strip())
            return self._send_json(
                {
                    "ready": has_apify and has_gemini,
                    "has_apify": has_apify,
                    "has_gemini": has_gemini,
                    "latest_scan": data,
                }
            )

        if parsed.path == "/api/export-live-csv":
            data = load_json_file(LIVE_RESULTS_FILE, {})
            buyers = data.get("buyer_leads", [])
            buf = io.StringIO()
            fieldnames = [
                "intent_score",
                "intent_category",
                "commenter_username",
                "timestamp",
                "comment_text",
                "dm_opener_no_link",
                "ig_dm_link",
                "commenter_profile_url",
                "post_url",
                "human_label",
            ]
            writer = csv.DictWriter(buf, fieldnames=fieldnames)
            writer.writeheader()
            for b in buyers:
                writer.writerow({k: b.get(k, "") for k in fieldnames})
            raw = buf.getvalue().encode("utf-8-sig")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition", 'attachment; filename="live_buyer_ids.csv"'
            )
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        body = self._read_body()

        if parsed.path == "/api/run-live-radar":
            try:
                category = (body.get("category") or "").strip()
                city = (body.get("city") or "").strip()
                if not category or not city:
                    return self._send_json(
                        {"error": "Category and City are required."}, status=400
                    )

                brand_name = (body.get("brand_name") or "").strip()
                brand_offer = (body.get("brand_offer") or "").strip()
                extra_keywords = (body.get("extra_keywords") or "").strip()
                custom_hashtags = [
                    h.strip()
                    for h in (body.get("custom_hashtags") or "").split(",")
                    if h.strip()
                ]
                custom_post_urls = [
                    u.strip()
                    for u in (body.get("custom_post_urls") or "").splitlines()
                    if u.strip()
                ]
                max_posts = min(10, max(1, int(body.get("max_posts") or 5)))
                max_comments = min(100, max(10, int(body.get("max_comments") or 50)))

                radar = AutonomousLiveRadar()
                result = radar.run_full_live_scan(
                    category=category,
                    city=city,
                    brand_name=brand_name,
                    brand_offer=brand_offer,
                    extra_keywords=extra_keywords,
                    custom_hashtags=custom_hashtags or None,
                    custom_post_urls=custom_post_urls or None,
                    max_posts=max_posts,
                    max_comments=max_comments,
                )
                return self._send_json({"ok": True, "scan": result})
            except Exception as e:
                return self._send_json({"ok": False, "error": str(e)}, status=500)

        if parsed.path == "/api/label-comment":
            comment_id = str(body.get("comment_id") or "")
            label = (body.get("label") or "").strip()
            data = load_json_file(LIVE_RESULTS_FILE, None)
            if not data:
                return self._send_json({"ok": False, "error": "No scan found"}, status=404)
            for lst_key in ("buyer_leads", "all_comments"):
                for item in data.get(lst_key, []):
                    if str(item.get("comment_id")) == comment_id:
                        item["human_label"] = label
            with open(LIVE_RESULTS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return self._send_json({"ok": True})

        return self._send_json({"error": "Unknown endpoint"}, status=404)


def run_server(port: int = 8050, open_browser: bool = False):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv()
    STATIC_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    cloud_port = int(os.environ.get("PORT", port))
    server = HTTPServer(("0.0.0.0", cloud_port), LeadSniperLiveHandler)
    print(f"\n=======================================================")
    print(f" 🚀 LEADSNIPER AI — ZERO-DUMMY LIVE RADAR SERVER")
    print(f" 👉 Running on port: {cloud_port}")
    print(f"=======================================================\n")

    if open_browser:
        webbrowser.open(f"http://localhost:{cloud_port}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    run_server(port=8050, open_browser="--open" in sys.argv)
