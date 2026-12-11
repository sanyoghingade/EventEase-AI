from app.extensions import db
from app.models.user import utc_now


class EventCategory(db.Model):
    __tablename__ = "event_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), default="")
    color_hex = db.Column(db.String(16), nullable=False, default="#4F46E5")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    events = db.relationship("Event", back_populates="category", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description or "",
            "color_hex": self.color_hex,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Event(db.Model):
    __tablename__ = "events"
    __table_args__ = (
        db.CheckConstraint("capacity > 0", name="ck_events_capacity_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    category_id = db.Column(
        db.Integer, db.ForeignKey("event_categories.id"), nullable=False, index=True
    )
    location = db.Column(db.String(180), nullable=False)
    event_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=True)
    capacity = db.Column(db.Integer, nullable=False, default=50)
    image_url = db.Column(db.String(500), default="")
    status = db.Column(db.String(24), nullable=False, default="upcoming", index=True)
    tags = db.Column(db.String(300), default="")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    category = db.relationship("EventCategory", back_populates="events")
    creator = db.relationship("User", back_populates="events_created")
    registrations = db.relationship(
        "Registration", back_populates="event", cascade="all, delete-orphan", lazy="dynamic"
    )
    documents = db.relationship("UploadedDocument", back_populates="event", lazy="dynamic")

    @property
    def registered_count(self) -> int:
        return self.registrations.filter_by(status="confirmed").count()

    @property
    def available_seats(self) -> int:
        return max(0, self.capacity - self.registered_count)

    def to_dict(self, include_creator: bool = False) -> dict:
        reg_count = self.registered_count
        data = {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category_id": self.category_id,
            "category": self.category.to_dict() if self.category else None,
            "location": self.location,
            "event_date": self.event_date.isoformat() if self.event_date else None,
            "start_time": self.start_time.strftime("%H:%M") if self.start_time else None,
            "end_time": self.end_time.strftime("%H:%M") if self.end_time else None,
            "capacity": self.capacity,
            "registered_count": reg_count,
            "available_seats": max(0, self.capacity - reg_count),
            "is_full": reg_count >= self.capacity,
            "image_url": self.image_url or "",
            "status": self.status,
            "tags": [t.strip() for t in (self.tags or "").split(",") if t.strip()],
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_creator and self.creator:
            data["creator_name"] = self.creator.full_name
        return data
