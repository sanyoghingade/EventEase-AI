from collections import Counter
from flask import Blueprint, jsonify, request
from sqlalchemy import func
from app.extensions import db
from app.models import Event, EventCategory, Registration, UploadedDocument, User
from app.utils.decorators import get_current_user, role_required
from app.utils.validators import ServiceError

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/dashboard")
@role_required("admin")
def admin_dashboard():
    total_users = User.query.count()
    total_events = Event.query.count()
    total_registrations = Registration.query.filter_by(status="confirmed").count()
    upcoming_events = Event.query.filter_by(status="upcoming").count()
    completed_events = Event.query.filter_by(status="completed").count()
    total_documents = UploadedDocument.query.count()

    recent_regs = (
        Registration.query.order_by(Registration.registered_at.desc()).limit(10).all()
    )

    return jsonify(
        {
            "summary": {
                "total_users": total_users,
                "total_events": total_events,
                "total_registrations": total_registrations,
                "upcoming_events": upcoming_events,
                "completed_events": completed_events,
                "total_documents": total_documents,
            },
            "recent_registrations": [
                {
                    **r.to_dict(include_event=True, include_user=True),
                    "confirmation_code": f"JDEMS-{r.event_id:04d}-{r.id:05d}",
                }
                for r in recent_regs
            ],
        }
    ), 200


@admin_bp.get("/analytics")
@role_required("admin")
def admin_analytics():
    # 1. Category-wise event statistics
    cat_rows = (
        db.session.query(EventCategory.name, EventCategory.color_hex, func.count(Event.id))
        .outerjoin(Event, Event.category_id == EventCategory.id)
        .group_by(EventCategory.id)
        .order_by(EventCategory.name.asc())
        .all()
    )
    events_by_category = [
        {"category": name, "color_hex": color, "count": count}
        for name, color, count in cat_rows
    ]

    # 2. Event-wise registrations vs capacity
    events = Event.query.order_by(Event.event_date.asc()).all()
    registrations_by_event = [
        {
            "event_id": ev.id,
            "title": ev.title,
            "registered": ev.registered_count,
            "capacity": ev.capacity,
            "utilization_pct": round((ev.registered_count / ev.capacity) * 100, 1) if ev.capacity else 0.0,
        }
        for ev in events
    ]

    # 3. Registration status breakdown
    confirmed_cnt = Registration.query.filter_by(status="confirmed").count()
    cancelled_cnt = Registration.query.filter_by(status="cancelled").count()

    # 4. Daily registration trend
    all_regs = Registration.query.order_by(Registration.registered_at.asc()).all()
    day_counts = Counter(
        r.registered_at.date().isoformat() for r in all_regs if r.registered_at is not None
    )
    registrations_over_time = [
        {"date": day, "count": count} for day, count in sorted(day_counts.items())
    ]

    return jsonify(
        {
            "events_by_category": events_by_category,
            "registrations_by_event": registrations_by_event,
            "registration_status_breakdown": {
                "confirmed": confirmed_cnt,
                "cancelled": cancelled_cnt,
            },
            "registrations_over_time": registrations_over_time,
        }
    ), 200


@admin_bp.get("/users")
@role_required("admin")
def list_users():
    users = User.query.order_by(User.created_at.desc()).all()
    items = []
    for u in users:
        data = u.to_dict()
        data["registration_count"] = u.registrations.filter_by(status="confirmed").count()
        items.append(data)
    return jsonify({"users": items, "total": len(items)}), 200


@admin_bp.patch("/users/<int:user_id>")
@role_required("admin")
def update_user_admin(user_id: int):
    actor = get_current_user()
    target = db.session.get(User, user_id)
    if not target:
        raise ServiceError("User not found.", 404)

    payload = request.get_json(silent=True) or {}

    if "role" in payload:
        new_role = str(payload["role"]).strip().lower()
        if new_role not in {"user", "admin"}:
            raise ServiceError("Role must be 'user' or 'admin'.", 400)
        if target.id == actor.id and new_role != "admin":
            raise ServiceError("You cannot remove your own admin role.", 400)
        target.role = new_role

    if "is_active" in payload:
        new_active = bool(payload["is_active"])
        if target.id == actor.id and not new_active:
            raise ServiceError("You cannot deactivate your own admin account.", 400)
        target.is_active = new_active

    db.session.commit()
    return jsonify({"message": "User updated", "user": target.to_dict()}), 200


@admin_bp.get("/registrations")
@role_required("admin")
def list_all_registrations():
    regs = Registration.query.order_by(Registration.registered_at.desc()).all()
    return jsonify(
        {
            "registrations": [
                {
                    **r.to_dict(include_event=True, include_user=True),
                    "confirmation_code": f"JDEMS-{r.event_id:04d}-{r.id:05d}",
                }
                for r in regs
            ],
            "total": len(regs),
        }
    ), 200
