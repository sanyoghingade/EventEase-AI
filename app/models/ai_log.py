import json
from app.extensions import db
from app.models.user import utc_now


class AIConversation(db.Model):
    __tablename__ = "ai_conversations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    session_type = db.Column(db.String(40), nullable=False, default="assistant")
    prompt = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text, nullable=False)
    sources_json = db.Column(db.Text, default="[]")
    provider_used = db.Column(db.String(40), nullable=False, default="demo")
    is_demo_mode = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="ai_conversations")

    def to_dict(self) -> dict:
        try:
            sources = json.loads(self.sources_json or "[]")
        except json.JSONDecodeError:
            sources = []
        return {
            "id": self.id,
            "user_id": self.user_id,
            "session_type": self.session_type,
            "prompt": self.prompt,
            "response": self.response,
            "sources": sources,
            "provider_used": self.provider_used,
            "is_demo_mode": self.is_demo_mode,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
