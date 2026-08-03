from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required


main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def home():
    return render_template("main/home.html")

@main_bp.get("/account-test")
@login_required
def account_test():
    return f"You are logged in as {current_user.email}."
