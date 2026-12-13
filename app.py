"""Flask web application for Sri Santhosh Event Management storytelling website."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.parse import quote

from flask import Flask, jsonify, request

from data.catalog import BUSINESS_INFO, STORY_CHAPTERS, get_all_services

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "public" / "static"
DATA_DIR = Path("/tmp") if os.environ.get("VERCEL") else (BASE_DIR / "data")
INQUIRIES_FILE = DATA_DIR / "inquiries.json"

app = Flask(
    __name__,
    static_folder=str(STATIC_DIR),
    static_url_path="/static",
)


def _load_inquiries() -> list[dict]:
    if not INQUIRIES_FILE.exists():
        return []
    try:
        return json.loads(INQUIRIES_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _save_inquiry(entry: dict) -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    inquiries = _load_inquiries()
    inquiries.append(entry)
    INQUIRIES_FILE.write_text(json.dumps(inquiries, indent=2, ensure_ascii=False), encoding="utf-8")
    return entry


def _build_whatsapp_url(entry: dict) -> str:
    services_text = ", ".join(entry.get("selected_services") or []) or "Custom Full Package"
    lines = [
        f"Hello {BUSINESS_INFO['name']}! I would like to book an event:",
        f"- Event Type: {entry.get('event_type', '')}",
        f"- Date: {entry.get('event_date', '')}",
        f"- Venue: {entry.get('venue', '')}",
        f"- Guest Count: {entry.get('guest_count', '')}",
        f"- Services: {services_text}",
    ]
    if entry.get("additional_requirements"):
        lines.append(f"- Notes: {entry['additional_requirements']}")
    if entry.get("client_name"):
        lines.append(f"- Name: {entry['client_name']} ({entry.get('client_phone', '')})")
    message = "\n".join(lines)
    return f"https://wa.me/{BUSINESS_INFO['whatsapp_number']}?text={quote(message)}"


def render_homepage() -> str:
    """Render index.html with server-injected catalog & business JSON."""
    template_path = TEMPLATES_DIR / "index.html"
    html = template_path.read_text(encoding="utf-8")
    payload = {
        "business": BUSINESS_INFO,
        "chapters": STORY_CHAPTERS,
        "services": get_all_services(),
    }
    html = html.replace("__APP_DATA_JSON__", json.dumps(payload, ensure_ascii=False))
    html = html.replace("__BUSINESS_PHONE__", BUSINESS_INFO["phone"])
    html = html.replace("__BUSINESS_PHONE_DISPLAY__", BUSINESS_INFO["phone_display"])
    html = html.replace("__BUSINESS_NAME__", BUSINESS_INFO["name"])
    return html


@app.get("/")
@app.get("/index.html")
@app.get("/api/index")
def home():
    return render_homepage(), 200, {"Content-Type": "text/html; charset=utf-8"}


@app.get("/api/services")
def api_services():
    return jsonify({
        "business": BUSINESS_INFO,
        "chapters": STORY_CHAPTERS,
        "services": get_all_services(),
    })


@app.get("/api/inquiries")
def list_inquiries():
    return jsonify({"inquiries": _load_inquiries()})


@app.post("/api/inquiries")
def create_inquiry():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Malformed JSON payload"}), 400

    event_type = str(payload.get("event_type", "")).strip()
    event_date = str(payload.get("event_date", "")).strip()
    venue = str(payload.get("venue", "")).strip()
    guest_count = str(payload.get("guest_count", "")).strip()

    missing = [
        label
        for label, val in [
            ("Event Type", event_type),
            ("Date", event_date),
            ("Venue", venue),
            ("Guest Count", guest_count),
        ]
        if not val
    ]
    if missing:
        return jsonify({"error": f"Please fill in required fields: {', '.join(missing)}"}), 400

    selected_services = payload.get("selected_services") or []
    if not isinstance(selected_services, list):
        selected_services = []
    selected_services = [str(s).strip() for s in selected_services if str(s).strip()]

    entry = {
        "id": f"SSE-{int(datetime.now(timezone.utc).timestamp() * 1000)}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "client_name": str(payload.get("client_name", "")).strip(),
        "client_phone": str(payload.get("client_phone", "")).strip(),
        "event_type": event_type,
        "event_date": event_date,
        "venue": venue,
        "guest_count": guest_count,
        "selected_services": selected_services,
        "additional_requirements": str(payload.get("additional_requirements", "")).strip(),
    }
    _save_inquiry(entry)
    whatsapp_url = _build_whatsapp_url(entry)

    return (
        jsonify({
            "message": "Your celebration story has been received! Our team will reach out shortly.",
            "inquiry": entry,
            "whatsapp_url": whatsapp_url,
        }),
        201,
    )


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": BUSINESS_INFO["name"]})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    app.run(host="127.0.0.1", port=port, debug=False)
