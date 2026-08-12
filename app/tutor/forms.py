from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, SelectField, SelectMultipleField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional
from wtforms import DateField, TimeField
from wtforms.validators import ValidationError
from datetime import datetime


GRADE_CHOICES = [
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
]


TIMEZONE_CHOICES = [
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
]


class TutorProfileForm(FlaskForm):
    bio = TextAreaField(
        "Biography",
        validators=[
            Optional(),
            Length(max=3000),
        ],
    )

    timezone = SelectField(
        "Time zone",
        choices=TIMEZONE_CHOICES,
        default="America/New_York",
        validators=[DataRequired()],
    )
    

    minimum_grade = SelectField(
        "Minimum grade level",
        choices=GRADE_CHOICES,
        validators=[DataRequired()],
    )

    maximum_grade = SelectField(
        "Maximum grade level",
        choices=GRADE_CHOICES,
        validators=[DataRequired()],
    )

    subjects = SelectMultipleField(
        "Subjects",
        coerce=int,
        validators=[DataRequired()],
    )

    is_accepting_students = BooleanField(
        "I am currently accepting new students",
        default=True,
    )

    submit = SubmitField("Save Profile")


class AvailabilityForm(FlaskForm):
    weekday = SelectField(
        "Day of week",
        choices=[
            ("0", "Monday"),
            ("1", "Tuesday"),
            ("2", "Wednesday"),
            ("3", "Thursday"),
            ("4", "Friday"),
            ("5", "Saturday"),
            ("6", "Sunday"),
        ],
        validators=[DataRequired()],
    )

    start_time = TimeField(
        "Start time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    end_time = TimeField(
        "End time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    submit = SubmitField("Add Availability")

    def validate_end_time(self, field):
        if self.start_time.data and field.data:
            if field.data <= self.start_time.data:
                raise ValidationError(
                    "End time must be after start time."
                )

class AvailabilityExceptionForm(FlaskForm):
    start_date = DateField(
        "Start date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    start_time = TimeField(
        "Start time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    end_date = DateField(
        "End date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    end_time = TimeField(
        "End time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    reason = SelectField(
        "Reason",
        choices=[
            ("Unavailable", "Unavailable"),
            ("Vacation", "Vacation"),
            ("Doctor appointment", "Doctor appointment"),
            ("School/work conflict", "School/work conflict"),
            ("Family event", "Family event"),
            ("Other", "Other"),
        ],
        validators=[DataRequired()],
    )

    notes = TextAreaField(
        "Notes",
        validators=[
            Optional(),
            Length(max=1000),
        ],
    )

    submit = SubmitField("Add Exception")

    def validate_end_time(self, field):
        if (
            self.start_date.data
            and self.start_time.data
            and self.end_date.data
            and self.end_time.data
        ):
            start_at = datetime.combine(
                self.start_date.data,
                self.start_time.data,
            )

            end_at = datetime.combine(
                self.end_date.data,
                self.end_time.data,
            )

            if end_at <= start_at:
                raise ValidationError(
                    "End date and time must be after start date and time."
                )