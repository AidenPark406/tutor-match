from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, url_for
from sqlalchemy.exc import IntegrityError

from app.auth.forms import RegistrationForm
from app.extensions import db
from app.models import User


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth",
)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    form = RegistrationForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        username = None
        if form.username.data:
            username = form.username.data.strip()

        user = User(
            first_name=form.first_name.data.strip(),
            last_name=form.last_name.data.strip(),
            email=email,
            username=username,
            role=form.role.data,
        )

        user.set_password(form.password.data)

        try:
            db.session.add(user)
            db.session.commit()

        except IntegrityError:
            db.session.rollback()

            flash(
                "That email address or username is already registered.",
                "danger",
            )

            return render_template(
                "auth/register.html",
                form=form,
            )

        flash(
            "Your account was created successfully. You can now log in.",
            "success",
        )

        return redirect(url_for("main.home"))

    return render_template(
        "auth/register.html",
        form=form,
    )