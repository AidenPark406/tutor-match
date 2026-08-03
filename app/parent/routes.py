from __future__ import annotations

from flask import Blueprint, render_template

from app.utils import role_required


parent_bp = Blueprint(
    "parent",
    __name__,
    url_prefix="/parent",
)


@parent_bp.get("/dashboard")
@role_required("parent")
def dashboard():
    return render_template("parent/dashboard.html")