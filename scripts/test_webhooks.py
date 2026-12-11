"""
Local verification script for n8n webhook emission.
Starts an in-process HTTP webhook listener, triggers Flask event creation and
registration, and verifies all 3 emitted webhook payloads + X-Webhook-Secret.
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db
from app.models import EventCategory, User

RECEIVED_WEBHOOKS: list[dict] = []


class _WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        RECEIVED_WEBHOOKS.append(
            {
                "path": self.path,
                "secret": self.headers.get("X-Webhook-Secret", ""),
                "body": json.loads(raw),
            }
        )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"received": true}')

    def log_message(self, format, *args):
        return  # Keep test output clean


def run_webhook_verification() -> None:
    server = HTTPServer(("127.0.0.1", 0), _WebhookHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        app = create_app("testing")
        app.config["N8N_ENABLED"] = True
        app.config["N8N_WEBHOOK_SECRET"] = "test-n8n-secret"
        app.config["N8N_WEBHOOK_EVENT_CREATED"] = f"http://127.0.0.1:{port}/webhook/event-created"
        app.config["N8N_WEBHOOK_REGISTRATION_CREATED"] = f"http://127.0.0.1:{port}/webhook/registration-created"
        app.config["N8N_WEBHOOK_ADMIN_ALERT"] = f"http://127.0.0.1:{port}/webhook/admin-registration-alert"

        with app.app_context():
            db.create_all()
            admin = User(full_name="Admin", email="admin@test.edu", role="admin")
            admin.set_password("Admin@123")
            cat = EventCategory(name="Automation", slug="automation")
            db.session.add_all([admin, cat])
            db.session.commit()
            cat_id = cat.id

        client = app.test_client()
        adm_tok = client.post("/api/auth/login", json={"email": "admin@test.edu", "password": "Admin@123"}).get_json()["access_token"]
        stu_tok = client.post("/api/auth/register", json={"full_name": "Riya", "email": "riya@test.edu", "password": "secret123"}).get_json()["access_token"]

        ev_resp = client.post(
            "/api/events",
            headers={"Authorization": f"Bearer {adm_tok}"},
            json={
                "title": "n8n Automation Lab",
                "description": "Learn webhook triggers",
                "location": "Lab 302",
                "category_id": cat_id,
                "event_date": "2026-12-28",
                "start_time": "11:00",
                "capacity": 40,
            },
        )
        assert ev_resp.status_code == 201
        ev_id = ev_resp.get_json()["event"]["id"]

        reg_resp = client.post(
            f"/api/events/{ev_id}/register",
            headers={"Authorization": f"Bearer {stu_tok}"},
        )
        assert reg_resp.status_code == 201

        assert len(RECEIVED_WEBHOOKS) == 3, f"Expected 3 webhooks, got {len(RECEIVED_WEBHOOKS)}"
        for item in RECEIVED_WEBHOOKS:
            assert item["secret"] == "test-n8n-secret"
            print(f"Webhook verified: {item['path']} -> event_type={item['body']['event_type']}")
        print("ALL N8N WEBHOOK EMISSIONS VERIFIED SUCCESSFULLY.")
    finally:
        server.shutdown()


if __name__ == "__main__":
    run_webhook_verification()
