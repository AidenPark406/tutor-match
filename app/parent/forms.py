from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class StudentForm(FlaskForm):
    first_name = StringField(
        "First name",
        validators=[
            DataRequired(),
            Length(max=100),
        ],
    )

    last_name = StringField(
        "Last name",
        validators=[
            DataRequired(),
            Length(max=100),
        ],
    )

    grade_level = SelectField(
        "Grade level",
        choices=[
            ("pre_k", "Pre-K"),
            ("k", "Kindergarten"),
            ("1", "Grade 1"),
            ("2", "Grade 2"),
            ("3", "Grade 3"),
            ("4", "Grade 4"),
            ("5", "Grade 5"),
            ("6", "Grade 6"),
            ("7", "Grade 7"),
            ("8", "Grade 8"),
            ("9", "Grade 9"),
            ("10", "Grade 10"),
            ("11", "Grade 11"),
            ("12", "Grade 12"),
            ("college", "College"),
            ("adult", "Adult learner"),
            ("other", "Other / not listed"),
        ],
        validators=[DataRequired()],
    )

    timezone = SelectField(
        "Time zone",
        choices=[
            ("America/New_York", "Eastern Time — New York / Toronto"),
            ("America/Chicago", "Central Time — Chicago / Dallas"),
            ("America/Denver", "Mountain Time — Denver"),
            ("America/Los_Angeles", "Pacific Time — Los Angeles / Vancouver"),
            ("America/Anchorage", "Alaska Time — Anchorage"),
            ("Pacific/Honolulu", "Hawaii Time — Honolulu"),
            ("Europe/London", "United Kingdom — London"),
            ("Europe/Paris", "Central Europe — Paris / Berlin / Rome"),
            ("Europe/Istanbul", "Turkey — Istanbul"),
            ("Asia/Dubai", "UAE — Dubai"),
            ("Asia/Kolkata", "India — Kolkata / New Delhi"),
            ("Asia/Bangkok", "Thailand / Vietnam — Bangkok"),
            ("Asia/Shanghai", "China — Shanghai / Beijing"),
            ("Asia/Seoul", "Korea — Seoul"),
            ("Asia/Tokyo", "Japan — Tokyo"),
            ("Australia/Sydney", "Australia — Sydney"),
            ("Pacific/Auckland", "New Zealand — Auckland"),
            ("UTC", "UTC"),
            ("other", "Other / not listed"),
        ],
        default="America/New_York",
        validators=[DataRequired()],
    )

    school_name = StringField(
        "School name",
        validators=[
            Optional(),
            Length(max=150),
        ],
    )

    notes = TextAreaField(
        "Notes",
        validators=[
            Optional(),
            Length(max=2000),
        ],
    )

    submit = SubmitField("Add Student")