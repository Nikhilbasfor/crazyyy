import csv
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any


class GoldenLeadsCRMSync:
    """
    Phase 4 CRM & Google Sheets Exporter:
    Formats the voice-qualified Golden Leads into:
      1. A clean CSV file ready for 1-click import into Google Sheets, HubSpot, or GoHighLevel.
      2. Full funnel analytics metrics for the Web Command Center Dashboard.
    """

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.output_dir = base_dir / "output"
        self.output_dir.mkdir(exist_ok=True)

    def export_golden_csv(self, golden_leads: List[Dict[str, Any]]) -> Path:
        csv_path = self.output_dir / "golden_leads_for_owner.csv"
        fieldnames = [
            "Grade",
            "Full Name",
            "Instagram Handle",
            "Verified Phone",
            "Snatched From Competitor",
            "City / Location",
            "Verified Project Scope",
            "Verified Budget",
            "Start Timeline",
            "Owner Callback Slot",
            "1-Click IG DM Link",
            "Call Duration (s)",
            "Deal Status",
        ]
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for lead in golden_leads:
                writer.writerow(
                    {
                        "Grade": lead.get("lead_grade", "A+"),
                        "Full Name": lead.get("full_name", ""),
                        "Instagram Handle": f"@{lead.get('username', '')}",
                        "Verified Phone": lead.get("phone_number", ""),
                        "Snatched From Competitor": lead.get("snatched_from", ""),
                        "City / Location": lead.get("detected_location", ""),
                        "Verified Project Scope": lead.get("verified_scope", ""),
                        "Verified Budget": lead.get("verified_budget", ""),
                        "Start Timeline": lead.get("verified_timeline", ""),
                        "Owner Callback Slot": lead.get("owner_callback_slot", ""),
                        "1-Click IG DM Link": lead.get("ig_dm_deep_link", ""),
                        "Call Duration (s)": lead.get("voice_call_duration_sec", 60),
                        "Deal Status": lead.get("deal_status", "Ready for Owner Callback"),
                    }
                )
        return csv_path
