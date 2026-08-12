from __future__ import annotations

import os

from dotenv import load_dotenv
from flask import Flask

from app.extensions import csrf, db, login_manager, migrate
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
    register_error_handlers(app)
    register_commands(app)


    return app

def initialize_extensions(app: Flask) -> None:
    """Connect Flask extensions to the application."""

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

def register_models() -> None:
    """Import models so SQLAlchemy and Alembic can detect them."""

    from app import models  # noqa: F401


def register_blueprints(app: Flask) -> None:
    """Register application blueprints."""

    from app.admin.routes import admin_bp
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    from app.parent.routes import parent_bp
    from app.tutor.routes import tutor_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(parent_bp)
    app.register_blueprint(tutor_bp)


def register_login_manager() -> None:
    """Configure Flask-Login user loading."""

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None
        

def register_error_handlers(app: Flask) -> None:
    """Register custom error pages."""

    from flask import render_template

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

def register_commands(app: Flask) -> None:
    """Register custom CLI commands."""

    from app.commands import register_commands as register_cli_commands

    register_cli_commands(app)