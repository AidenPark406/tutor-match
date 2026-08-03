from __future__ import annotations

import os

from dotenv import load_dotenv
from flask import Flask

from app.extensions import db, login_manager, migrate
from config import Config


def create_app(config_class=Config) -> Flask:
    load_dotenv()

    app = Flask(__name__)

    # Ensure the local SQLite directory exists.
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_object(config_class)

    initialize_extensions(app)
    register_models()
    register_login_manager()
    register_blueprints(app)

    return app

def initialize_extensions(app: Flask) -> None:
    """Connect Flask extensions to the application."""

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

def register_models() -> None:
    """Import models so SQLAlchemy and Alembic can detect them."""

    from app import models  # noqa: F401


def register_blueprints(app: Flask) -> None:
    """Register application blueprints."""

    from app.auth.routes import auth_bp
    from app.main.routes import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)

def register_login_manager() -> None:
    """Configure Flask-Login user loading."""

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None