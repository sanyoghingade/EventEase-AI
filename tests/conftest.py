import faiss  # noqa: F401 - Load FAISS before scikit-learn OpenMP runtime on Windows
import tempfile
from datetime import date, time
import pytest
from app import create_app
from app.extensions import db
from app.models import Event, EventCategory, User


@pytest.fixture()
def app_instance():
    """Create a fresh isolated Flask app with in-memory SQLite and temp RAG/upload dirs."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        app = create_app("testing")
        app.config["RAG_STORAGE_DIR"] = f"{tmpdir}/rag_store"
        app.config["UPLOAD_FOLDER"] = f"{tmpdir}/uploads"
        app.config["MCP_ADMIN_TOKEN"] = "pytest-mcp-token"

        with app.app_context():
            db.create_all()
            admin = User(
                full_name="Test Admin",
                email="admin@jdcoem.ac.in",
                role="admin",
                department="CSE",
            )
            admin.set_password("Admin@123")

            student = User(
                full_name="Test Student",
                email="student@jdcoem.ac.in",
                role="user",
                department="AI&DS",
                interests="AI, RAG, Python",
            )
            student.set_password("Student@123")

            cat = EventCategory(
                name="AI & ML",
                slug="ai-ml",
                description="Artificial Intelligence workshops",
                color_hex="#4F46E5",
            )
            db.session.add_all([admin, student, cat])
            db.session.flush()

            ev = Event(
                title="Seeded AI Workshop",
                description="Hands-on RAG and Python workshop",
                category_id=cat.id,
                location="Auditorium A",
                event_date=date(2026, 12, 20),
                start_time=time(10, 0),
                end_time=time(13, 0),
                capacity=50,
                status="upcoming",
                tags="AI, RAG, Python",
                created_by=admin.id,
            )
            db.session.add(ev)
            db.session.commit()

            yield app
            db.session.remove()
            db.drop_all()


@pytest.fixture()
def client(app_instance):
    return app_instance.test_client()


@pytest.fixture()
def admin_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "admin@jdcoem.ac.in", "password": "Admin@123"},
    )
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def student_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "student@jdcoem.ac.in", "password": "Student@123"},
    )
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
