import uuid
from datetime import date, time
from pathlib import Path
from flask import current_app
from sqlalchemy import or_
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import Event, EventCategory, Registration
from app.services.webhook_service import emit_n8n_webhook
from app.utils.validators import ServiceError, normalize_interests, validate_non_empty_string

ALLOWED_EVENT_STATUSES = {"upcoming", "ongoing", "completed", "cancelled"}


def _parse_date(raw_date: str | None) -> date:
    if not raw_date:
        raise ServiceError("Event date is required (YYYY-MM-DD).", 400)
    try:
        return date.fromisoformat(str(raw_date).strip())
    except ValueError as exc:
        raise ServiceError("Invalid event date format. Use YYYY-MM-DD.", 400) from exc


def _parse_time(raw_time: str | None, field_name: str = "Start time") -> time:
    if not raw_time:
        raise ServiceError(f"{field_name} is required (HH:MM).", 400)
    cleaned = str(raw_time).strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            parts = [int(p) for p in cleaned.split(":")]
            if fmt == "%H:%M" and len(parts) == 2:
                return time(parts[0], parts[1])
            if fmt == "%H:%M:%S" and len(parts) == 3:
                return time(parts[0], parts[1], parts[2])
        except (ValueError, TypeError):
            continue
    raise ServiceError(f"Invalid {field_name.lower()} format. Use HH:MM.", 400)


def _save_event_image(image_file: FileStorage | None) -> str:
    if not image_file or not image_file.filename:
        return ""
    filename = secure_filename(image_file.filename)
    if "." not in filename:
        raise ServiceError("Image file must have a valid extension.", 400)
    ext = filename.rsplit(".", 1)[1].lower()
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp", "gif"})
    if ext not in allowed:
        raise ServiceError(f"Unsupported image format. Allowed: {', '.join(sorted(allowed))}.", 400)

    unique_name = f"event_{uuid.uuid4().hex[:12]}.{ext}"
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    image_file.save(upload_dir / unique_name)
    return f"/static/uploads/{unique_name}"


def list_categories() -> list[EventCategory]:
    return EventCategory.query.order_by(EventCategory.name.asc()).all()


def create_category(data: dict) -> EventCategory:
    name = validate_non_empty_string(data.get("name"), "Category name", max_len=80)
    slug = (data.get("slug") or name.lower().replace(" ", "-").replace("&", "and")).strip()[:80]
    if EventCategory.query.filter(or_(EventCategory.name == name, EventCategory.slug == slug)).first():
        raise ServiceError("A category with this name or slug already exists.", 409)
    category = EventCategory(
        name=name,
        slug=slug,
        description=str(data.get("description") or "").strip()[:255],
        color_hex=str(data.get("color_hex") or "#4F46E5").strip()[:16],
    )
    db.session.add(category)
    db.session.commit()
    return category


def list_events(
    search: str | None = None,
    category_id: int | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[Event]:
    query = Event.query
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Event.title.ilike(pattern),
                Event.description.ilike(pattern),
                Event.location.ilike(pattern),
                Event.tags.ilike(pattern),
            )
        )
    if category_id:
        query = query.filter(Event.category_id == category_id)
    if status and status in ALLOWED_EVENT_STATUSES:
        query = query.filter(Event.status == status)
    if date_from:
        query = query.filter(Event.event_date >= _parse_date(date_from))
    if date_to:
        query = query.filter(Event.event_date <= _parse_date(date_to))

    return query.order_by(Event.event_date.asc(), Event.start_time.asc()).all()


def get_event_or_404(event_id: int) -> Event:
    ev = db.session.get(Event, event_id)
    if not ev:
        raise ServiceError("Event not found.", 404)
    return ev


def create_event(data: dict, creator_id: int, image_file: FileStorage | None = None) -> Event:
    title = validate_non_empty_string(data.get("title"), "Event title", max_len=180)
    description = validate_non_empty_string(data.get("description"), "Event description", max_len=5000)
    location = validate_non_empty_string(data.get("location"), "Event location", max_len=180)

    try:
        category_id = int(data.get("category_id"))
    except (TypeError, ValueError) as exc:
        raise ServiceError("Valid category_id is required.", 400) from exc

    if not db.session.get(EventCategory, category_id):
        raise ServiceError("Selected event category does not exist.", 404)

    event_date = _parse_date(data.get("event_date"))
    start_time = _parse_time(data.get("start_time"), "Start time")
    end_time = _parse_time(data.get("end_time"), "End time") if data.get("end_time") else None
    if end_time and end_time <= start_time:
        raise ServiceError("End time must be later than start time.", 400)

    try:
        capacity = int(data.get("capacity", 50))
    except (TypeError, ValueError) as exc:
        raise ServiceError("Capacity must be a positive integer.", 400) from exc
    if capacity <= 0 or capacity > 10000:
        raise ServiceError("Capacity must be between 1 and 10,000.", 400)

    status = str(data.get("status") or "upcoming").strip().lower()
    if status not in ALLOWED_EVENT_STATUSES:
        raise ServiceError(f"Invalid status. Allowed: {', '.join(sorted(ALLOWED_EVENT_STATUSES))}.", 400)

    image_url = _save_event_image(image_file) or str(data.get("image_url") or "").strip()[:500]
    tags = normalize_interests(data.get("tags"))[:300]

    ev = Event(
        title=title,
        description=description,
        category_id=category_id,
        location=location,
        event_date=event_date,
        start_time=start_time,
        end_time=end_time,
        capacity=capacity,
        image_url=image_url,
        status=status,
        tags=tags,
        created_by=creator_id,
    )
    db.session.add(ev)
    db.session.commit()

    emit_n8n_webhook("event_created", ev.to_dict(include_creator=True))
    return ev


def update_event(event_id: int, data: dict, image_file: FileStorage | None = None) -> Event:
    ev = get_event_or_404(event_id)

    if "title" in data:
        ev.title = validate_non_empty_string(data.get("title"), "Event title", max_len=180)
    if "description" in data:
        ev.description = validate_non_empty_string(data.get("description"), "Event description", max_len=5000)
    if "location" in data:
        ev.location = validate_non_empty_string(data.get("location"), "Event location", max_len=180)
    if "category_id" in data:
        try:
            cat_id = int(data.get("category_id"))
        except (TypeError, ValueError) as exc:
            raise ServiceError("Valid category_id is required.", 400) from exc
        if not db.session.get(EventCategory, cat_id):
            raise ServiceError("Selected event category does not exist.", 404)
        ev.category_id = cat_id
    if "event_date" in data:
        ev.event_date = _parse_date(data.get("event_date"))
    if "start_time" in data:
        ev.start_time = _parse_time(data.get("start_time"), "Start time")
    if "end_time" in data:
        ev.end_time = _parse_time(data.get("end_time"), "End time") if data.get("end_time") else None
    if ev.end_time and ev.end_time <= ev.start_time:
        raise ServiceError("End time must be later than start time.", 400)
    if "capacity" in data:
        try:
            capacity = int(data.get("capacity"))
        except (TypeError, ValueError) as exc:
            raise ServiceError("Capacity must be a positive integer.", 400) from exc
        if capacity <= 0 or capacity > 10000:
            raise ServiceError("Capacity must be between 1 and 10,000.", 400)
        if capacity < ev.registered_count:
            raise ServiceError(
                f"Capacity cannot be less than existing confirmed registrations ({ev.registered_count}).",
                400,
            )
        ev.capacity = capacity
    if "status" in data:
        status = str(data.get("status") or "").strip().lower()
        if status not in ALLOWED_EVENT_STATUSES:
            raise ServiceError(f"Invalid status. Allowed: {', '.join(sorted(ALLOWED_EVENT_STATUSES))}.", 400)
        ev.status = status
    if "tags" in data:
        ev.tags = normalize_interests(data.get("tags"))[:300]

    uploaded_path = _save_event_image(image_file)
    if uploaded_path:
        ev.image_url = uploaded_path
    elif "image_url" in data:
        ev.image_url = str(data.get("image_url") or "").strip()[:500]

    db.session.commit()
    return ev


def delete_event(event_id: int) -> None:
    ev = get_event_or_404(event_id)
    db.session.delete(ev)
    db.session.commit()


def get_event_attendees(event_id: int) -> list[dict]:
    ev = get_event_or_404(event_id)
    regs = (
        ev.registrations.filter_by(status="confirmed")
        .order_by(Registration.registered_at.asc())
        .all()
    )
    return [reg.to_dict(include_event=False, include_user=True) for reg in regs]
