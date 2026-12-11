from app.extensions import db
from app.models.user import utc_now


class Registration(db.Model):
    __tablename__ = "registrations"
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_registration_user_event"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="confirmed", index=True)
    notes = db.Column(db.String(300), default="")
    registered_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    cancelled_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="registrations")
    event = db.relationship("Event", back_populates="registrations")

    def to_dict(self, include_event: bool = True, include_user: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "event_id": self.event_id,
            "status": self.status,
            "notes": self.notes or "",
            "registered_at": self.registered_at.isoformat() if self.registered_at else None,
            "cancelled_at": self.cancelled_at.isoformat() if self.cancelled_at else None,
        }
        if include_event and self.event:
            data["event"] = self.event.to_dict()
        if include_user and self.user:
            data["user"] = {
                "id": self.user.id,
                "full_name": self.user.full_name,
                "email": self.user.email,
                "department": self.user.department or "",
            }
        return data
