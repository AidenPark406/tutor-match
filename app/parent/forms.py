from __future__ import annotations

from flask_wtf import FlaskForm
from datetime import datetime
from wtforms import DateField, IntegerField, SelectField, StringField, SubmitField, TextAreaField, TimeField
from wtforms.validators import DataRequired, Length, NumberRange, Optional, ValidationError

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


class TutoringRequestForm(FlaskForm):
    student_id = SelectField(
        "Student",
        coerce=int,
        validators=[DataRequired()],
    )

    subject_id = SelectField(
        "Subject",
        coerce=int,
        validators=[DataRequired()],
    )

    preferred_start_date = DateField(
        "Preferred start date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    preferred_start_time = TimeField(
        "Preferred start time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    preferred_end_date = DateField(
        "Preferred end date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    preferred_end_time = TimeField(
        "Preferred end time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    duration_minutes = SelectField(
        "Lesson duration",
        choices=[
            (30, "30 minutes"),
            (45, "45 minutes"),
            (60, "60 minutes"),
            (90, "90 minutes"),
            (120, "120 minutes"),
        ],
        coerce=int,
        default=60,
        validators=[DataRequired()],
    )

    notes = TextAreaField(
        "Notes",
        validators=[
            Optional(),
            Length(max=2000),
        ],
    )

    submit = SubmitField("Submit Request")

    def validate_preferred_end_time(self, field):
        if (
            self.preferred_start_date.data
            and self.preferred_start_time.data
            and self.preferred_end_date.data
            and self.preferred_end_time.data
        ):
            preferred_start = datetime.combine(
                self.preferred_start_date.data,
                self.preferred_start_time.data,
            )

            preferred_end = datetime.combine(
                self.preferred_end_date.data,
                self.preferred_end_time.data,
            )

            if preferred_end <= preferred_start:
                raise ValidationError(
                    "Preferred end date and time must be after the preferred start date and time."
                )