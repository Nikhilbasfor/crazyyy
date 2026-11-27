import os
import json
from datetime import datetime, timezone
from typing import Dict, Any, List
import requests


class FirstContactDispatcher:
    """
    Phase 2 — Step A: First-Contact Outreach Dispatcher.
    Since we only know the buyer's Instagram @username (and NOT their phone number yet),
    we must initiate first contact via Instagram DM.

    Supports:
      1. Zero-Ban 1-Click Instagram Direct Deep Link (https://ig.me/m/<username>)
      2. Real-time Telegram Bot Alert (100% Free API) so the team or VA gets an instant push card
      3. Outbound DM Queue Logger for satellite accounts
    """

    def __init__(self, telegram_token: str = "", telegram_chat_id: str = ""):
        self.telegram_token = telegram_token or os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.telegram_chat_id = telegram_chat_id or os.getenv("TELEGRAM_CHAT_ID", "").strip()

    def prepare_outreach_payload(self, lead: Dict[str, Any]) -> Dict[str, Any]:
        username = lead["commenter_username"].strip().lstrip("@")
        ig_deep_link = f"https://ig.me/m/{username}"
        ig_profile_link = f"https://www.instagram.com/{username}/"

        payload = {
            "lead_id": f"lead_{lead['comment_id']}",
            "username": username,
            "full_name": lead.get("commenter_full_name") or username,
            "snatched_from": f"@{lead['competitor_handle']}",
            "intent_score": lead["intent_score"],
            "urgency_level": lead.get("urgency_level", "HIGH"),
            "detected_location": lead.get("detected_location", "Unspecified"),
            "detected_requirement": lead.get("detected_requirement", "Custom Service"),
            "original_comment": lead.get("comment_text", ""),
            "opening_dm": lead.get("dm_hook", ""),
            "ig_dm_deep_link": ig_deep_link,
            "ig_profile_link": ig_profile_link,
            "outreach_status": "DM_SENT",
            "dispatched_at": datetime.now(timezone.utc).isoformat(),
        }

        if self.telegram_token and self.telegram_chat_id:
            self._send_telegram_alert(payload)

        return payload

    def _send_telegram_alert(self, payload: Dict[str, Any]) -> bool:
        """
        Sends an instant push card to Telegram with a 1-click link to open the buyer's Instagram DM.
        """
        text = (
            f"🚨 *HOT LEAD SNATCHED* ({payload['intent_score']}/10)\n\n"
            f"👤 *Buyer:* @{payload['username']} ({payload['full_name']})\n"
            f"🎯 *Snatched From:* {payload['snatched_from']}\n"
            f"📍 *Location:* {payload['detected_location']}\n"
            f"🛠 *Need:* {payload['detected_requirement']}\n"
            f"💬 *Their Comment:* _{payload['original_comment']}_\n\n"
            f"✉️ *Ready-to-Send DM:*\n`{payload['opening_dm']}`\n\n"
            f"👉 [1-Click Open Instagram DM]({payload['ig_dm_deep_link']})"
        )
        url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
        try:
            r = requests.post(
                url,
                json={
                    "chat_id": self.telegram_chat_id,
                    "text": text,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            return r.status_code == 200
        except Exception:
            return False
