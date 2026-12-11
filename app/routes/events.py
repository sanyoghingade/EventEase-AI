from flask import Blueprint, jsonify, request
from flask_jwt_extended import verify_jwt_in_request
from app.models import Registration
from app.services.event_service import (
    create_category,
    create_event,
    delete_event,
    get_event_attendees,
    get_event_or_404,
    list_categories,
    list_events,
    update_event,
)
from app.utils.decorators import get_current_user, role_required

events_bp = Blueprint("events", __name__, url_prefix="/api")


def _extract_event_payload():
    """Support both JSON requests and multipart/form-data (for image uploads)."""
    if request.content_type and "multipart/form-data" in request.content_type:
        data = request.form.to_dict()
        image_file = request.files.get("image")
        return data, image_file
    return (request.get_json(silent=True) or {}), None


@events_bp.get("/categories")
def get_categories():
    cats = list_categories()
    return jsonify({"categories": [c.to_dict() for c in cats]}), 200


@events_bp.post("/categories")
@role_required("admin")
def add_category():
    payload = request.get_json(silent=True) or {}
    category = create_category(payload)
    return jsonify({"message": "Category created", "category": category.to_dict()}), 201


@events_bp.get("/events")
def get_events():
    search = request.args.get("search")
    status = request.args.get("status")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    raw_cat = request.args.get("category_id")
    category_id = int(raw_cat) if raw_cat and raw_cat.isdigit() else None

    events = list_events(
        search=search,
        category_id=category_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )
    return jsonify({"events": [ev.to_dict() for ev in events], "total": len(events)}), 200


@events_bp.get("/events/<int:event_id>")
def get_event_detail(event_id: int):
    ev = get_event_or_404(event_id)
    data = ev.to_dict(include_creator=True)

    # Optional user registration status if JWT is present
    try:
        verify_jwt_in_request(optional=True)
        user = get_current_user()
        if user:
            reg = Registration.query.filter_by(
                user_id=user.id, event_id=ev.id, status="confirmed"
            ).first()
            data["is_registered"] = reg is not None
            data["my_registration_id"] = reg.id if reg else None
    except Exception:
        data["is_registered"] = False
        data["my_registration_id"] = None

    return jsonify({"event": data}), 200


@events_bp.post("/events")
@role_required("admin")
def create_new_event():
    user = get_current_user()
    data, image_file = _extract_event_payload()
    ev = create_event(data, creator_id=user.id, image_file=image_file)
    return jsonify({"message": "Event created successfully", "event": ev.to_dict()}), 201


@events_bp.put("/events/<int:event_id>")
@role_required("admin")
def update_existing_event(event_id: int):
    data, image_file = _extract_event_payload()
    ev = update_event(event_id, data, image_file=image_file)
    return jsonify({"message": "Event updated successfully", "event": ev.to_dict()}), 200


@events_bp.delete("/events/<int:event_id>")
@role_required("admin")
def remove_event(event_id: int):
    delete_event(event_id)
    return jsonify({"message": "Event deleted successfully"}), 200


@events_bp.get("/events/<int:event_id>/attendees")
@role_required("admin")
def event_attendees(event_id: int):
    attendees = get_event_attendees(event_id)
    return jsonify({"attendees": attendees, "total": len(attendees)}), 200
