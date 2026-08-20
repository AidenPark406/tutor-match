from __future__ import annotations

from datetime import datetime

from flask_wtf import FlaskForm
from wtforms import DateField, StringField, SubmitField, TimeField
from wtforms.validators import DataRequired, Length, Optional, URL, ValidationError


class CreateSessionForm(FlaskForm):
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

    meeting_url = StringField(
        "Meeting URL",
        validators=[
            Optional(),
            URL(message="Enter a valid URL."),
            Length(max=500),
        ],
    )

    submit = SubmitField("Create Session")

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


class RescheduleSessionForm(FlaskForm):
    start_date = DateField(
        "New start date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    start_time = TimeField(
        "New start time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    end_date = DateField(
        "New end date",
        validators=[DataRequired()],
        format="%Y-%m-%d",
    )

    end_time = TimeField(
        "New end time",
        validators=[DataRequired()],
        format="%H:%M",
    )

    submit = SubmitField("Reschedule Session")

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