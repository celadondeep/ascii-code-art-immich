"""Tiny zero-dependency shared wishes API for the Immich Christmas splash screen.

Stores guest bubble wishes (name, wish, color) in a JSON file so everyone opening
Immich sees all family & friends' floating glass holiday bubbles.
"""

from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
import os
from pathlib import Path
import threading
import time
import uuid


DATA_FILE = Path(os.environ.get("WISHES_DATA_FILE", "/data/wishes.json"))
PORT = int(os.environ.get("WISHES_PORT", "8090"))
MAX_WISHES = 60
MAX_BODY_BYTES = 4096
EDIT_WINDOW_SECONDS = 3600  # 1 hour edit window for creator's own bubble
ALLOWED_COLORS = {
    "gold", "ruby", "ice", "emerald", "magenta", "pearl",
    "amber", "sapphire", "violet", "mint", "rose", "coral", "turquoise", "silver",
}
LOCK = threading.Lock()


def _created_epoch(item: dict) -> float:
    raw_ep = item.get("createdEpoch")
    if isinstance(raw_ep, (int, float)) and raw_ep > 0:
        return float(raw_ep)
    raw_iso = str(item.get("createdAt", "")).strip()
    if raw_iso:
        try:
            return datetime.fromisoformat(raw_iso.replace("Z", "+00:00")).timestamp()
        except Exception:
            pass
    return 0.0


def _within_edit_window(item: dict) -> bool:
    ep = _created_epoch(item)
    return ep > 0 and (time.time() - ep) <= EDIT_WINDOW_SECONDS


def _public_entry(item: dict, client_ip: str = "") -> dict:
    owner_ip = str(item.get("ownerIp", "")).strip()
    created_ep = _created_epoch(item)
    return {
        "id": str(item.get("id", "")),
        "name": str(item.get("name", "")),
        "wish": str(item.get("wish", "")),
        "color": str(item.get("color", "gold")),
        "createdEpoch": created_ep,
        "createdAt": str(item.get("createdAt", "")),
        "canEdit": bool(client_ip and owner_ip and owner_ip == client_ip and _within_edit_window(item)),
    }


def _load_wishes() -> list[dict[str, str]]:
    if not DATA_FILE.is_file():
        return []
    try:
        raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return raw[-MAX_WISHES:]
    except Exception:
        pass
    return []


def _save_wishes(items: list[dict[str, str]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(items[-MAX_WISHES:], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA_FILE)


class WishesHandler(BaseHTTPRequestHandler):
    def _client_ip(self) -> str:
        cf_ip = (self.headers.get("CF-Connecting-IP") or "").strip()
        if cf_ip:
            return cf_ip
        xff = (self.headers.get("X-Forwarded-For") or "").strip()
        if xff:
            return xff.split(",")[0].strip()
        real_ip = (self.headers.get("X-Real-IP") or "").strip()
        if real_ip:
            return real_ip
        return str(self.client_address[0]) if self.client_address else ""

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.split("?")[0] != "/xmas-api/wishes":
            self._send_json(404, {"error": "not_found"})
            return
        client_ip = self._client_ip()
        with LOCK:
            wishes = [_public_entry(w, client_ip) for w in _load_wishes()]
        self._send_json(200, {"wishes": wishes})

    def do_POST(self) -> None:
        if self.path.split("?")[0] != "/xmas-api/wishes":
            self._send_json(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"error": "invalid_length"})
                return
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "invalid_json"})
            return

        name = str(data.get("name", "")).strip()[:32]
        wish = str(data.get("wish", "")).strip()[:180]
        color = str(data.get("color", "gold")).strip().lower()
        entry_id = str(data.get("id", "")).strip()[:64] or f"w_{uuid.uuid4().hex[:12]}"
        edit_token = str(data.get("editToken", "")).strip()[:64]
        client_ip = self._client_ip()
        if color not in ALLOWED_COLORS:
            color = "gold"
        if not name or not wish:
            self._send_json(400, {"error": "name_and_wish_required"})
            return

        entry = {
            "id": entry_id,
            "name": name,
            "wish": wish,
            "color": color,
            "ownerIp": client_ip,
            "editToken": edit_token,
            "createdEpoch": time.time(),
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }
        with LOCK:
            wishes = _load_wishes()
            wishes.append(entry)
            _save_wishes(wishes)

        self._send_json(201, {"ok": True, "entry": _public_entry(entry, client_ip)})

    def do_PUT(self) -> None:
        if self.path.split("?")[0] != "/xmas-api/wishes":
            self._send_json(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send_json(400, {"error": "invalid_length"})
                return
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "invalid_json"})
            return

        entry_id = str(data.get("id", "")).strip()[:64]
        edit_token = str(data.get("editToken", "")).strip()[:64]
        name = str(data.get("name", "")).strip()[:32]
        wish = str(data.get("wish", "")).strip()[:180]
        client_ip = self._client_ip()
        if not entry_id or not name or not wish:
            self._send_json(400, {"error": "missing_fields"})
            return

        with LOCK:
            wishes = _load_wishes()
            target = next((w for w in wishes if str(w.get("id", "")) == entry_id), None)
            if not target:
                self._send_json(404, {"error": "not_found"})
                return

            owner_ip = str(target.get("ownerIp", "")).strip()
            stored_tok = str(target.get("editToken", "")).strip()
            ip_match = bool(client_ip and owner_ip and owner_ip == client_ip)
            tok_match = bool(edit_token and stored_tok and hmac.compare_digest(stored_tok, edit_token))
            if not (ip_match or tok_match):
                self._send_json(403, {"error": "forbidden"})
                return
            if not _within_edit_window(target):
                self._send_json(403, {"error": "edit_window_expired"})
                return

            target["name"] = name
            target["wish"] = wish
            _save_wishes(wishes)

        self._send_json(200, {"ok": True, "entry": _public_entry(target, client_ip)})

    def log_message(self, format: str, *args) -> None:
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), WishesHandler)
    print(f"Xmas Wishes API listening on :{PORT} (data: {DATA_FILE})", flush=True)
    server.serve_forever()
