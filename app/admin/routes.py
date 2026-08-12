from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import StudentGuardian, TutorProfile, User
from app.utils import role_required


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin",
)


@admin_bp.get("/dashboard")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html")


@admin_bp.get("/tutors")
@role_required("admin")
def tutors():
    pending_tutors = (
        TutorProfile.query
        .filter_by(approval_status="pending")
        .order_by(TutorProfile.created_at.desc())
        .all()
    )

    approved_tutors = (
        TutorProfile.query
        .filter_by(approval_status="approved")
        .order_by(TutorProfile.updated_at.desc())
        .all()
    )

    rejected_tutors = (
        TutorProfile.query
        .filter_by(approval_status="rejected")
        .order_by(TutorProfile.updated_at.desc())
        .all()
    )

    return render_template(
        "admin/tutors.html",
        pending_tutors=pending_tutors,
        approved_tutors=approved_tutors,
        rejected_tutors=rejected_tutors,
    )


@admin_bp.post("/tutors/<int:tutor_profile_id>/approve")
@role_required("admin")
def approve_tutor(tutor_profile_id: int):
    tutor_profile = db.session.get(TutorProfile, tutor_profile_id)

    if tutor_profile is None:
        abort(404)

    tutor_profile.approval_status = "approved"

    db.session.commit()

    flash(
        f"{tutor_profile.user.full_name} has been approved.",
        "success",
    )

    return redirect(url_for("admin.tutors"))


@admin_bp.post("/tutors/<int:tutor_profile_id>/reject")
@role_required("admin")
def reject_tutor(tutor_profile_id: int):
    tutor_profile = db.session.get(TutorProfile, tutor_profile_id)

    if tutor_profile is None:
        abort(404)

    tutor_profile.approval_status = "rejected"

    db.session.commit()

    flash(
        f"{tutor_profile.user.full_name} has been rejected.",
        "warning",
    )

    return redirect(url_for("admin.tutors"))


@admin_bp.get("/users")
@role_required("admin")
def users():
    page = request.args.get("page", 1, type=int)
    role_filter = request.args.get("role", "all")
    search = request.args.get("search", "").strip()

    query = User.query

    if role_filter in {"admin", "parent", "tutor"}:
        query = query.filter(User.role == role_filter)

    if search:
        search_pattern = f"%{search}%"

        query = query.filter(
            db.or_(
                User.email.ilike(search_pattern),
                User.first_name.ilike(search_pattern),
                User.last_name.ilike(search_pattern),
                User.username.ilike(search_pattern),
            )
        )

    pagination = (
        query
        .order_by(User.created_at.desc())
        .paginate(
            page=page,
            per_page=20,
            error_out=False,
        )
    )

    return render_template(
        "admin/users.html",
        pagination=pagination,
        users=pagination.items,
        role_filter=role_filter,
        search=search,
    )


@admin_bp.get("/users/<int:user_id>")
@role_required("admin")
def user_detail(user_id: int):
    user = db.session.get(User, user_id)

    if user is None:
        abort(404)

    guardian_links = []

    if user.role == "parent":
        guardian_links = (
            StudentGuardian.query
            .filter_by(guardian_user_id=user.id)
            .all()
        )

    tutor_profile = None

    if user.role == "tutor":
        tutor_profile = TutorProfile.query.filter_by(
            user_id=user.id
        ).first()

    return render_template(
        "admin/user_detail.html",
        user=user,
        guardian_links=guardian_links,
        tutor_profile=tutor_profile,
    )