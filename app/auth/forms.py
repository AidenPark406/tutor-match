from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    Optional,
    ValidationError,
)

from app.extensions import db
from app.models import User


class RegistrationForm(FlaskForm):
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

    email = StringField(
        "Email address",
        validators=[
            DataRequired(),
            Email(),
            Length(max=255),
        ],
    )

    username = StringField(
        "Username",
        validators=[
            Optional(),
            Length(min=3, max=80),
        ],
    )

    role = SelectField(
        "Account type",
        choices=[
            ("parent", "Parent or guardian"),
            ("tutor", "Tutor"),
        ],
        validators=[DataRequired()],
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(
                min=8,
                max=128,
                message="Password must be between 8 and 128 characters.",
            ),
        ],
    )

    confirm_password = PasswordField(
        "Confirm password",
        validators=[
            DataRequired(),
            EqualTo(
                "password",
                message="Passwords must match.",
            ),
        ],
    )

    submit = SubmitField("Create Account")

    def validate_email(self, field: StringField) -> None:
        normalized_email = field.data.strip().lower()

        existing_user = db.session.scalar(
            db.select(User).where(
                User.email == normalized_email
            )
        )

        if existing_user is not None:
            raise ValidationError(
                "An account with this email already exists."
            )

    def validate_username(self, field: StringField) -> None:
        if not field.data:
            return

        normalized_username = field.data.strip()

        existing_user = db.session.scalar(
            db.select(User).where(
                User.username == normalized_username
            )
        )

        if existing_user is not None:
            raise ValidationError(
                "This username is already in use."
            )
        

class LoginForm(FlaskForm):
    email = StringField(
        "Email address",
        validators=[
            DataRequired(),
            Email(),
            Length(max=255),
        ],
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(max=128),
        ],
    )

    remember_me = BooleanField("Remember me")

    submit = SubmitField("Log In")