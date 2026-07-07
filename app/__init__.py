from __future__ import annotations

from dotenv import load_dotenv
from flask import Flask

from app.extensions import db, migrate
from config import Config


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""

    load_dotenv()

    app = Flask(__name__)
    app.config.from_object(config_class)

    initialize_extensions(app)
    register_models()
    register_blueprints(app)

    return app


def initialize_extensions(app: Flask) -> None:
    """Connect Flask extensions to the application."""

    db.init_app(app)
    migrate.init_app(app, db)


def register_models() -> None:
    """Import models so SQLAlchemy and Alembic can detect them."""

    from app import models  # noqa: F401


def register_blueprints(app: Flask) -> None:
    """Register application blueprints."""

    from app.auth.routes import auth_bp
    from app.main.routes import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)