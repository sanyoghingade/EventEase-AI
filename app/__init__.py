from pathlib import Path
import os
from flask import Flask, jsonify
from sqlalchemy import event
from sqlalchemy.engine import Engine
from config import _normalize_database_url, config_by_name
from app.extensions import cors, db, jwt


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    """Ensure SQLite enforces foreign key constraints and cascade deletes."""
    module_name = type(dbapi_connection).__module__
    if "sqlite3" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)

    env_name = config_name or "development"
    app.config.from_object(config_by_name[env_name])
    if env_name != "testing" and os.getenv("DATABASE_URL"):
        app.config["SQLALCHEMY_DATABASE_URI"] = _normalize_database_url(os.getenv("DATABASE_URL"))
    if env_name != "testing" and os.getenv("MCP_ADMIN_TOKEN"):
        app.config["MCP_ADMIN_TOKEN"] = os.getenv("MCP_ADMIN_TOKEN")

    # Ensure required local directories exist
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["RAG_STORAGE_DIR"]).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Import models so SQLAlchemy metadata registers all tables
    from . import models as _models  # noqa: F401
    from app.routes.admin import admin_bp
    from app.routes.ai import ai_bp
    from app.routes.auth import auth_bp
    from app.routes.events import events_bp
    from app.routes.rag import rag_bp
    from app.routes.registrations import registrations_bp
    from app.routes.web import web_bp
    from app.utils.errors import register_error_handlers

    app.register_blueprint(web_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(rag_bp)
    app.register_blueprint(registrations_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(admin_bp)
    register_error_handlers(app)

    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        print("Initialized database tables.")

    @app.get("/health")
    def health_check():
        return jsonify({"status": "ok", "service": "smart-ai-event-management-system"}), 200

    return app
