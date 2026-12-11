"""Idempotent database seed script for development and demonstration."""

import os
import sys
from datetime import date, time, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.extensions import db
from app.models import Event, EventCategory, Registration, User


def seed_database() -> None:
    env_name = os.getenv("FLASK_ENV", "development")
    if env_name not in {"development", "testing", "production"}:
        env_name = "development"
    app = create_app(env_name)
    with app.app_context():
        db.create_all()

        # 1. Seed Users
        admin = User.query.filter_by(email="admin@jdcoem.ac.in").first()
        if not admin:
            admin = User(
                full_name="CAP Coordinator (Admin)",
                email="admin@jdcoem.ac.in",
                role="admin",
                department="Computer Science & Engineering",
                interests="AI, Cloud, Automation, Full-Stack",
            )
            admin.set_password("Admin@123")
            db.session.add(admin)

        student = User.query.filter_by(email="student@jdcoem.ac.in").first()
        if not student:
            student = User(
                full_name="Aarav Deshmukh",
                email="student@jdcoem.ac.in",
                role="user",
                department="Artificial Intelligence & Data Science",
                interests="AI, Machine Learning, Hackathons, Python",
            )
            student.set_password("Student@123")
            db.session.add(student)

        db.session.flush()

        # 2. Seed Categories
        category_specs = [
            ("AI & Machine Learning", "ai-ml", "Workshops and seminars on LLMs, RAG, and ML", "#4F46E5"),
            ("Hackathon", "hackathon", "Competitive coding and rapid prototyping events", "#0EA5E9"),
            ("Web & Cloud", "web-cloud", "Full-stack engineering, Docker, and cloud deployments", "#10B981"),
            ("Automation & IoT", "automation-iot", "Workflow automation with n8n, MCP, and smart systems", "#F59E0B"),
            ("Career & Placement", "career-placement", "Industry talks, mock interviews, and resume clinics", "#EC4899"),
        ]
        categories_by_slug = {}
        for name, slug, desc, color in category_specs:
            cat = EventCategory.query.filter_by(slug=slug).first()
            if not cat:
                cat = EventCategory(name=name, slug=slug, description=desc, color_hex=color)
                db.session.add(cat)
                db.session.flush()
            categories_by_slug[slug] = cat

        # 3. Seed Sample Events
        today = date.today()
        event_specs = [
            {
                "title": "JD CAP Winter School 2026: GenAI & RAG Bootcamp",
                "description": (
                    "Hands-on bootcamp covering Retrieval-Augmented Generation, FAISS vector indexing, "
                    "and prompt engineering with real Python Flask APIs."
                ),
                "category_slug": "ai-ml",
                "location": "Auditorium Block A, JDCOEM Nagpur",
                "event_date": today + timedelta(days=7),
                "start_time": time(10, 0),
                "end_time": time(16, 0),
                "capacity": 120,
                "status": "upcoming",
                "tags": "AI, RAG, FAISS, Python, Flask",
            },
            {
                "title": "Smart Campus 24-Hour Innovation Hackathon",
                "description": (
                    "Build end-to-end AI and automation prototypes solving real campus workflows. "
                    "Teams of 1-4 students compete for mentorship and winter school awards."
                ),
                "category_slug": "hackathon",
                "location": "Innovation & Incubation Center, JDCOEM",
                "event_date": today + timedelta(days=14),
                "start_time": time(9, 30),
                "end_time": time(18, 0),
                "capacity": 80,
                "status": "upcoming",
                "tags": "Hackathon, Innovation, Full-Stack, AI",
            },
            {
                "title": "Workflow Automation with n8n, MCP & OpenClaw",
                "description": (
                    "Practical engineering session on connecting REST APIs to n8n webhooks, "
                    "building Python MCP servers, and orchestrating OpenClaw tool-calling agents."
                ),
                "category_slug": "automation-iot",
                "location": "CSE Lab 302, JDCOEM Nagpur",
                "event_date": today + timedelta(days=21),
                "start_time": time(11, 0),
                "end_time": time(15, 0),
                "capacity": 60,
                "status": "upcoming",
                "tags": "n8n, MCP, OpenClaw, Automation",
            },
            {
                "title": "Docker, GitHub Actions & Cloud Deployment Lab",
                "description": (
                    "Learn containerization with Docker, automated Pytest CI pipelines in GitHub Actions, "
                    "and production deployment on Render with PostgreSQL."
                ),
                "category_slug": "web-cloud",
                "location": "Cloud Computing Lab, Block B",
                "event_date": today + timedelta(days=28),
                "start_time": time(14, 0),
                "end_time": time(17, 30),
                "capacity": 50,
                "status": "upcoming",
                "tags": "Docker, CI/CD, GitHub Actions, Render",
            },
            {
                "title": "Tech Placement Readiness & System Design Seminar",
                "description": (
                    "Alumni and industry engineers review backend architecture, REST API best practices, "
                    "and technical viva/interview communication skills."
                ),
                "category_slug": "career-placement",
                "location": "Seminar Hall 1, JDCOEM",
                "event_date": today - timedelta(days=10),
                "start_time": time(10, 30),
                "end_time": time(13, 30),
                "capacity": 150,
                "status": "completed",
                "tags": "Placements, System Design, Viva",
            },
        ]

        created_events = []
        for spec in event_specs:
            ev = Event.query.filter_by(title=spec["title"]).first()
            if not ev:
                ev = Event(
                    title=spec["title"],
                    description=spec["description"],
                    category_id=categories_by_slug[spec["category_slug"]].id,
                    location=spec["location"],
                    event_date=spec["event_date"],
                    start_time=spec["start_time"],
                    end_time=spec["end_time"],
                    capacity=spec["capacity"],
                    status=spec["status"],
                    tags=spec["tags"],
                    created_by=admin.id,
                )
                db.session.add(ev)
                db.session.flush()
            created_events.append(ev)

        # 4. Seed one initial student registration
        if created_events:
            existing_reg = Registration.query.filter_by(
                user_id=student.id, event_id=created_events[0].id
            ).first()
            if not existing_reg:
                db.session.add(
                    Registration(
                        user_id=student.id,
                        event_id=created_events[0].id,
                        status="confirmed",
                        notes="Excited to learn RAG with FAISS!",
                    )
                )

        db.session.commit()
        print(
            f"Seed complete: {User.query.count()} users, "
            f"{EventCategory.query.count()} categories, "
            f"{Event.query.count()} events, "
            f"{Registration.query.count()} registrations."
        )


if __name__ == "__main__":
    seed_database()
