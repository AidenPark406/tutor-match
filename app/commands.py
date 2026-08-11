from __future__ import annotations

import click
from flask import Flask

from app.extensions import db
from app.models import Subject


def register_commands(app: Flask) -> None:
    """Register custom Flask CLI commands."""

    @app.cli.command("seed-subjects")
    def seed_subjects() -> None:
        """Seed common tutoring subjects."""

        subject_names = [
            "Elementary Math",
            "Pre-Algebra",
            "Algebra I",
            "Algebra II",
            "Geometry",
            "Precalculus",
            "Calculus",
            "Statistics",
            "Biology",
            "Chemistry",
            "Physics",
            "English",
            "Reading",
            "Writing",
            "SAT Math",
            "SAT Reading and Writing",
            "ACT Math",
            "ACT English",
            "Other",
        ]

        created_count = 0

        for name in subject_names:
            existing_subject = db.session.scalar(
                db.select(Subject).where(Subject.name == name)
            )

            if existing_subject is not None:
                continue

            subject = Subject(name=name)
            db.session.add(subject)
            created_count += 1

        db.session.commit()

        click.echo(f"Seeded {created_count} new subjects.")