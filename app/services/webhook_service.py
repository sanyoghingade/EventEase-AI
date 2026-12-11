import logging
import requests
from flask import current_app

logger = logging.getLogger(__name__)


def emit_n8n_webhook(event_type: str, payload: dict) -> dict:
    """
    Dispatch a non-blocking webhook event to n8n when N8N_ENABLED=true.
    Failures are logged and returned cleanly so core DB operations never fail.
    """
    if not current_app.config.get("N8N_ENABLED", False):
        return {"sent": False, "event_type": event_type, "reason": "N8N_ENABLED is false"}

    url_map = {
        "event_created": current_app.config.get("N8N_WEBHOOK_EVENT_CREATED", ""),
        "registration_created": current_app.config.get("N8N_WEBHOOK_REGISTRATION_CREATED", ""),
        "admin_registration_alert": current_app.config.get("N8N_WEBHOOK_ADMIN_ALERT", ""),
    }
    target_url = url_map.get(event_type, "")
    if not target_url:
        return {"sent": False, "event_type": event_type, "reason": "No webhook URL configured"}

    headers = {"Content-Type": "application/json"}
    secret = current_app.config.get("N8N_WEBHOOK_SECRET", "")
    if secret:
        headers["X-Webhook-Secret"] = secret

    try:
        is_local = "127.0.0.1" in target_url or "localhost" in target_url
        resp = requests.post(
            target_url,
            json={"event_type": event_type, "data": payload},
            headers=headers,
            proxies={"http": None, "https": None} if is_local else None,
            timeout=3,
        )
        return {
            "sent": resp.ok,
            "event_type": event_type,
            "status_code": resp.status_code,
        }
    except requests.RequestException as exc:
        logger.warning("n8n webhook dispatch failed (%s): %s", event_type, exc)
        return {"sent": False, "event_type": event_type, "reason": str(exc)}
