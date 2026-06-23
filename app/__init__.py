from __future__ import annotations

from flask import Flask
from dotenv import load_dotenv

from config import Config
from app.extensions import db, migrate


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure the Flask application."""

    load_dotenv()

    app = Flask(__name__)
    app.config.from_object(config_class)

    initialize_extensions(app)
    register_blueprints(app)

    return app


def initialize_extensions(app: Flask) -> None:
    """Connect Flask extensions to the application."""

    db.init_app(app)
    migrate.init_app(app, db)


def register_blueprints(app: Flask) -> None:
    """Register application blueprints."""

    from app.main.routes import main_bp

    app.register_blueprint(main_bp)