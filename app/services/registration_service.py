from app.extensions import db
from app.models import Event, Registration, User
from app.models.user import utc_now
from app.services.webhook_service import emit_n8n_webhook
from app.utils.validators import ServiceError


def register_for_event(user: User, event_id: int, notes: str = "") -> dict:
    """
    Register a user for an event inside a transaction, preventing duplicates
    and overbooking beyond event capacity.
    """
    event = db.session.get(Event, event_id)
    if not event:
        raise ServiceError("Event not found.", 404)

    if event.status not in {"upcoming", "ongoing"}:
        raise ServiceError(f"Cannot register for an event with status '{event.status}'.", 400)

    existing = Registration.query.filter_by(user_id=user.id, event_id=event.id).first()
    if existing and existing.status == "confirmed":
        raise ServiceError("You are already registered for this event.", 409)

    confirmed_count = Registration.query.filter_by(event_id=event.id, status="confirmed").count()
    if confirmed_count >= event.capacity:
        raise ServiceError("Event capacity is full. Registration closed.", 400)

    clean_notes = str(notes or "").strip()[:300]

    if existing and existing.status == "cancelled":
        existing.status = "confirmed"
        existing.notes = clean_notes
        existing.registered_at = utc_now()
        existing.cancelled_at = None
        reg = existing
    else:
        reg = Registration(
            user_id=user.id,
            event_id=event.id,
            status="confirmed",
            notes=clean_notes,
        )
        db.session.add(reg)

    db.session.commit()

    confirmation_code = f"JDEMS-{event.id:04d}-{reg.id:05d}"
    payload = {
        "registration_id": reg.id,
        "confirmation_code": confirmation_code,
        "user_name": user.full_name,
        "user_email": user.email,
        "event_id": event.id,
        "event_title": event.title,
        "event_date": event.event_date.isoformat(),
        "location": event.location,
    }
    emit_n8n_webhook("registration_created", payload)
    emit_n8n_webhook("admin_registration_alert", payload)

    result = reg.to_dict(include_event=True, include_user=False)
    result["confirmation_code"] = confirmation_code
    return result


def cancel_registration(registration_id: int, current_user: User) -> Registration:
    reg = db.session.get(Registration, registration_id)
    if not reg:
        raise ServiceError("Registration record not found.", 404)

    if reg.user_id != current_user.id and current_user.role != "admin":
        raise ServiceError("Forbidden: you can only cancel your own registrations.", 403)

    if reg.status == "cancelled":
        raise ServiceError("Registration is already cancelled.", 400)

    reg.status = "cancelled"
    reg.cancelled_at = utc_now()
    db.session.commit()
    return reg


def get_user_registrations(user_id: int) -> list[dict]:
    regs = (
        Registration.query.filter_by(user_id=user_id)
        .order_by(Registration.registered_at.desc())
        .all()
    )
    items = []
    for reg in regs:
        item = reg.to_dict(include_event=True, include_user=False)
        item["confirmation_code"] = f"JDEMS-{reg.event_id:04d}-{reg.id:05d}"
        items.append(item)
    return items
