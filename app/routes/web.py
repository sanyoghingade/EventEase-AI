from flask import Blueprint, render_template

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def home():
    return render_template("index.html")


@web_bp.get("/login")
def login_page():
    return render_template("auth/login.html")


@web_bp.get("/register")
def register_page():
    return render_template("auth/register.html")


@web_bp.get("/events")
def events_page():
    return render_template("events/list.html")


@web_bp.get("/events/<int:event_id>")
def event_detail_page(event_id: int):
    return render_template("events/detail.html", event_id=event_id)


@web_bp.get("/dashboard")
def user_dashboard_page():
    return render_template("dashboard/index.html")


@web_bp.get("/ai-assistant")
def ai_assistant_page():
    return render_template("ai/assistant.html")


@web_bp.get("/admin")
def admin_dashboard_page():
    return render_template("admin/dashboard.html")
