"""Python web server for Sri Santhosh Event Management storytelling website."""

from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from data.catalog import BUSINESS_INFO, STORY_CHAPTERS, get_all_services

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = Path("/tmp") if os.environ.get("VERCEL") else (BASE_DIR / "data")
INQUIRIES_FILE = DATA_DIR / "inquiries.json"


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


def render_homepage() -> bytes:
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
    return html.encode("utf-8")


class EventSiteHandler(BaseHTTPRequestHandler):
    """HTTP request handler for pages, static assets, and booking APIs."""

    server_version = "SriSanthoshEventServer/1.0"

    def log_message(self, format: str, *args) -> None:
        # Keep console output concise and readable.
        print(f"[{self.log_date_time_string()}] {format % args}")

    def _send_json(self, status: int, data: dict | list) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, status: int, body: bytes, content_type: str, cache_seconds: int = 0) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if cache_seconds > 0:
            self.send_header("Cache-Control", f"public, max-age={cache_seconds}")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in ("/", "/index.html"):
            self._send_bytes(HTTPStatus.OK, render_homepage(), "text/html; charset=utf-8")
            return

        if path == "/api/services":
            self._send_json(
                HTTPStatus.OK,
                {"business": BUSINESS_INFO, "chapters": STORY_CHAPTERS, "services": get_all_services()},
            )
            return

        if path == "/api/inquiries":
            self._send_json(HTTPStatus.OK, {"inquiries": _load_inquiries()})
            return

        if path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": BUSINESS_INFO["name"]})
            return

        if path.startswith("/static/"):
            rel_path = path[len("/static/"):]
            target = (STATIC_DIR / rel_path).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Asset not found"})
                return
            mime_type, _ = mimetypes.guess_type(str(target))
            if target.suffix == ".css":
                mime_type = "text/css; charset=utf-8"
            elif target.suffix == ".js":
                mime_type = "application/javascript; charset=utf-8"
            elif not mime_type:
                mime_type = "application/octet-stream"
            self._send_bytes(HTTPStatus.OK, target.read_bytes(), mime_type, cache_seconds=3600)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Route not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/inquiries":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return

        if content_length <= 0 or content_length > 100_000:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid request payload size"})
            return

        try:
            raw = self.rfile.read(content_length).decode("utf-8")
            payload = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Malformed JSON payload"})
            return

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
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": f"Please fill in required fields: {', '.join(missing)}"},
            )
            return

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

        self._send_json(
            HTTPStatus.CREATED,
            {
                "message": "Your celebration story has been received! Our team will reach out shortly.",
                "inquiry": entry,
                "whatsapp_url": whatsapp_url,
            },
        )


def run_server(host: str = "127.0.0.1", port: int | None = None) -> None:
    resolved_port = port or int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, resolved_port), EventSiteHandler)
    print(f"Sri Santhosh Event Management running at http://{host}:{resolved_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    run_server()
