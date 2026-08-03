from __future__ import annotations

from flask import Blueprint, render_template

from app.utils import role_required


tutor_bp = Blueprint(
    "tutor",
    __name__,
    url_prefix="/tutor",
)


@tutor_bp.get("/dashboard")
@role_required("tutor")
def dashboard():
    return render_template("tutor/dashboard.html")