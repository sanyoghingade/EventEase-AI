# n8n Automation Setup & Verification Checklist

This directory contains 4 exportable n8n workflow JSON files wired to the Flask backend webhook dispatcher (`app/services/webhook_service.py`).

## Workflows Included
1. `01_new_event_notification.json` — Triggered by `POST /webhook/event-created` when an admin creates a new event.
2. `02_registration_confirmation.json` — Triggered by `POST /webhook/registration-created` when a student registers.
3. `03_event_reminder.json` — Scheduled every 24h; polls `GET /api/events?status=upcoming` and filters events within 48h.
4. `04_admin_registration_alert.json` — Triggered by `POST /webhook/admin-registration-alert` to alert coordinators.

## How to Run n8n Locally (Docker or npm)
```powershell
docker run -it --rm --name n8n -p 5678:5678 n8nio/n8n
```
1. Open `http://localhost:5678`.
2. Import each JSON file from `n8n_workflows/` via **Workflows → Import from File**.
3. Configure SMTP credentials on the Email nodes (or replace with Slack/Discord/Telegram).
4. Activate the workflows and update `.env`:
   ```env
   N8N_ENABLED=true
   N8N_WEBHOOK_EVENT_CREATED=http://localhost:5678/webhook/event-created
   N8N_WEBHOOK_REGISTRATION_CREATED=http://localhost:5678/webhook/registration-created
   N8N_WEBHOOK_ADMIN_ALERT=http://localhost:5678/webhook/admin-registration-alert
   ```

## Local Verification Status
- **Backend Webhook Emission & Payload Integrity**: Verified locally using `python scripts/test_webhooks.py`.
- **Live n8n Container Import**: Pending external n8n runtime (Docker/Node not installed on current host).
