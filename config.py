from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "development-only-secret",
    )

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'tutoring.db'}",
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    GOOGLE_CLIENT_SECRETS_FILE = os.environ.get(
        "GOOGLE_CLIENT_SECRETS_FILE",
        str(BASE_DIR / "credentials.json"),
    )

    GOOGLE_TOKEN_FILE = os.environ.get(
        "GOOGLE_TOKEN_FILE",
        str(BASE_DIR / "token.json"),
    )

    GOOGLE_CALENDAR_SCOPES = os.environ.get(
        "GOOGLE_CALENDAR_SCOPES",
        "https://www.googleapis.com/auth/calendar.events",
    ).split()