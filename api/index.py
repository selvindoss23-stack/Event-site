"""Vercel serverless entrypoint for Sri Santhosh Event Management."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import EventSiteHandler  # noqa: E402

# Vercel Python runtime looks for a BaseHTTPRequestHandler subclass named `handler`.
handler = EventSiteHandler
