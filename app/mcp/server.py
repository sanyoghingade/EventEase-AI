"""
Python Model Context Protocol (MCP) Server for EventPulse AI.
Exposes validated event-management tools over stdio transport and enforces
token-based permission checks on privileged write operations.
"""

import hmac
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from mcp.server.mcpserver import MCPServer
from app import create_app
from app.models import User
from app.services.event_service import (
    create_event as svc_create_event,
    get_event_or_404,
    list_events as svc_list_events,
)
from app.utils.validators import ServiceError

mcp = MCPServer("smart-event-management-mcp")

_flask_app = None


def get_flask_app():
    global _flask_app
    if _flask_app is None:
        env_name = os.getenv("FLASK_ENV", "development")
        if env_name not in {"development", "testing", "production"}:
            env_name = "development"
        _flask_app = create_app(env_name)
    return _flask_app


@mcp.tool()
def list_events(status: str = "", category_id: int = 0) -> dict:
    """List events optionally filtered by status ('upcoming', 'ongoing', 'completed') or category_id."""
    app = get_flask_app()
    with app.app_context():
        events = svc_list_events(
            status=status.strip() or None,
            category_id=category_id if category_id > 0 else None,
        )
        return {
            "total": len(events),
            "events": [
                {
                    "id": e.id,
                    "title": e.title,
                    "status": e.status,
                    "event_date": e.event_date.isoformat(),
                    "start_time": e.start_time.strftime("%H:%M"),
                    "location": e.location,
                    "capacity": e.capacity,
                    "registered_count": e.registered_count,
                    "available_seats": e.available_seats,
                    "category": e.category.name if e.category else None,
                }
                for e in events
            ],
        }


@mcp.tool()
def get_event_details(event_id: int) -> dict:
    """Retrieve complete metadata and seat availability for a specific event ID."""
    if event_id <= 0:
        return {"error": "event_id must be a positive integer."}
    app = get_flask_app()
    with app.app_context():
        try:
            ev = get_event_or_404(event_id)
            return {"event": ev.to_dict(include_creator=True)}
        except ServiceError as exc:
            return {"error": exc.message, "status_code": exc.status_code}


@mcp.tool()
def search_events(query: str) -> dict:
    """Search events by keyword across title, description, location, and tags."""
    cleaned = (query or "").strip()
    if not cleaned:
        return {"error": "Search query must not be empty."}
    app = get_flask_app()
    with app.app_context():
        events = svc_list_events(search=cleaned)
        return {
            "query": cleaned,
            "total": len(events),
            "events": [e.to_dict() for e in events],
        }


@mcp.tool()
def get_registration_count(event_id: int) -> dict:
    """Return confirmed registration count, total capacity, and remaining seats for an event."""
    if event_id <= 0:
        return {"error": "event_id must be a positive integer."}
    app = get_flask_app()
    with app.app_context():
        try:
            ev = get_event_or_404(event_id)
            return {
                "event_id": ev.id,
                "title": ev.title,
                "capacity": ev.capacity,
                "registered_count": ev.registered_count,
                "available_seats": ev.available_seats,
                "is_full": ev.registered_count >= ev.capacity,
            }
        except ServiceError as exc:
            return {"error": exc.message, "status_code": exc.status_code}


@mcp.tool()
def create_event(
    title: str,
    description: str,
    location: str,
    event_date: str,
    start_time: str,
    category_id: int = 1,
    capacity: int = 50,
    tags: str = "",
    admin_token: str = "",
) -> dict:
    """
    Create a new event (privileged tool). Requires valid MCP_ADMIN_TOKEN and an active admin user.
    """
    app = get_flask_app()
    with app.app_context():
        expected_token = app.config.get("MCP_ADMIN_TOKEN") or os.getenv("MCP_ADMIN_TOKEN", "")
        if not expected_token or not admin_token or not hmac.compare_digest(admin_token, expected_token):
            return {
                "authorized": False,
                "error": "Forbidden: valid MCP_ADMIN_TOKEN is required to create events via MCP.",
            }

        admin_user = User.query.filter_by(role="admin", is_active=True).first()
        if not admin_user:
            return {"authorized": False, "error": "No active admin user found in database."}

        try:
            ev = svc_create_event(
                {
                    "title": title,
                    "description": description,
                    "location": location,
                    "event_date": event_date,
                    "start_time": start_time,
                    "category_id": category_id,
                    "capacity": capacity,
                    "tags": tags,
                },
                creator_id=admin_user.id,
            )
            return {"authorized": True, "created": True, "event": ev.to_dict()}
        except ServiceError as exc:
            return {"authorized": True, "created": False, "error": exc.message}


if __name__ == "__main__":
    # Pre-initialize Flask app on the main thread before starting MCP stdio loop
    get_flask_app()
    mcp.run(transport="stdio")
