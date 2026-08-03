from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.auth.forms import LoginForm, RegistrationForm
from app.extensions import db
from app.models import User
from flask_login import current_user, login_user, logout_user, login_required

auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth",
)

def get_dashboard_url_for_user(user: User) -> str:
    """Return the correct dashboard URL for a user role."""

    if user.role == "admin":
        return url_for("admin.dashboard")

    if user.role == "tutor":
        return url_for("tutor.dashboard")

    return url_for("parent.dashboard")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(get_dashboard_url_for_user(current_user))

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

        return redirect(url_for("auth.login"))
    
    return render_template(
        "auth/register.html",
        form=form,
    )

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(get_dashboard_url_for_user(user))

    form = LoginForm()

    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        user = db.session.scalar(
            db.select(User).where(User.email == email)
        )

        if user is None or not user.check_password(form.password.data):
            flash(
                "Invalid email address or password.",
                "danger",
            )

            return render_template(
                "auth/login.html",
                form=form,
            )

        if not user.is_active:
            flash(
                "This account is currently inactive.",
                "danger",
            )

            return render_template(
                "auth/login.html",
                form=form,
            )

        login_user(
            user,
            remember=form.remember_me.data,
        )

        flash(
            f"Welcome back, {user.first_name}.",
            "success",
        )

        next_page = request.args.get("next")

        if next_page and next_page.startswith("/"):
            return redirect(next_page)

        return redirect(get_dashboard_url_for_user(user))

    return render_template(
        "auth/login.html",
        form=form,
    )


@auth_bp.get("/logout")
@login_required
def logout():
    logout_user()

    flash(
        "You have been logged out successfully.",
        "success",
    )

    return redirect(url_for("main.home"))