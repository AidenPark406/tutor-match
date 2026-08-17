from datetime import time

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import (
    StudentGuardian,
    TutorAvailability,
    TutorAvailabilityException,
    TutorProfile,
    TutorSubject,
    TutoringRequest,
    User,
)
from app.utils import role_required


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin",
)

GRADE_ORDER = {
    "pre_k": 0,
    "k": 1,
    "1": 2,
    "2": 3,
    "3": 4,
    "4": 5,
    "5": 6,
    "6": 7,
    "7": 8,
    "8": 9,
    "9": 10,
    "10": 11,
    "11": 12,
    "12": 13,
    "college": 14,
    "adult": 15,
    "other": None,
}


def grade_value(grade_level: str | None) -> int | None:
    """Convert a grade level string to a comparable number."""

    if grade_level is None:
        return None

    return GRADE_ORDER.get(str(grade_level))


def tutor_supports_student_grade(
    tutor_profile: TutorProfile,
    student_grade_level: str | None,
) -> bool:
    """Return True if the student's grade is within the tutor's supported range."""

    student_grade = grade_value(student_grade_level)
    minimum_grade = grade_value(tutor_profile.minimum_grade)
    maximum_grade = grade_value(tutor_profile.maximum_grade)

    if student_grade is None:
        return True

    if minimum_grade is None or maximum_grade is None:
        return True

    return minimum_grade <= student_grade <= maximum_grade


def time_ranges_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """Return True if two same-day time ranges overlap."""

    return start_a < end_b and end_a > start_b


def tutor_has_weekly_availability_for_request(
    tutor_profile: TutorProfile,
    tutoring_request: TutoringRequest,
) -> bool:
    """Return True if tutor has weekly availability overlapping the request window."""

    request_start = tutoring_request.preferred_start
    request_end = tutoring_request.preferred_end

    # For now, support matching when the request starts and ends on the same date.
    # Multi-day request windows can be handled later with a more advanced matcher.
    if request_start.date() != request_end.date():
        return True

    request_weekday = request_start.weekday()
    request_start_time = request_start.time()
    request_end_time = request_end.time()

    for block in tutor_profile.availability_blocks:
        if block.weekday != request_weekday:
            continue

        if time_ranges_overlap(
            block.start_time,
            block.end_time,
            request_start_time,
            request_end_time,
        ):
            return True

    return False


def tutor_has_exception_conflict(
    tutor_profile: TutorProfile,
    tutoring_request: TutoringRequest,
) -> bool:
    """Return True if tutor has a one-time exception overlapping the request window."""

    conflict = (
        TutorAvailabilityException.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .filter(TutorAvailabilityException.start_at < tutoring_request.preferred_end)
        .filter(TutorAvailabilityException.end_at > tutoring_request.preferred_start)
        .first()
    )

    return conflict is not None


def get_matching_tutors_for_request(
    tutoring_request: TutoringRequest,
) -> list[TutorProfile]:
    """Return approved, active, subject-matching, grade-matching, available tutors."""

    candidate_tutors = (
        TutorProfile.query
        .join(User, TutorProfile.user_id == User.id)
        .join(TutorProfile.subject_links)
        .filter(TutorProfile.approval_status == "approved")
        .filter(TutorProfile.is_accepting_students.is_(True))
        .filter(User.is_active.is_(True))
        .filter(TutorSubject.subject_id == tutoring_request.subject_id)
        .order_by(TutorProfile.updated_at.desc())
        .all()
    )

    matching_tutors = []

    for tutor_profile in candidate_tutors:
        if not tutor_supports_student_grade(
            tutor_profile,
            tutoring_request.student.grade_level,
        ):
            continue

        if not tutor_has_weekly_availability_for_request(
            tutor_profile,
            tutoring_request,
        ):
            continue

        if tutor_has_exception_conflict(
            tutor_profile,
            tutoring_request,
        ):
            continue

        matching_tutors.append(tutor_profile)

    return matching_tutors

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


@admin_bp.get("/requests")
@role_required("admin")
def requests():
    status_filter = request.args.get("status", "open")

    query = TutoringRequest.query

    if status_filter == "open":
        query = query.filter(
            TutoringRequest.status.in_(
                [
                    "new",
                    "reviewing",
                    "matched",
                ]
            )
        )
    elif status_filter in {
        "new",
        "reviewing",
        "matched",
        "scheduled",
        "cancelled",
        "closed",
    }:
        query = query.filter(TutoringRequest.status == status_filter)

    requests = (
        query
        .order_by(TutoringRequest.created_at.desc())
        .all()
    )

    return render_template(
        "admin/requests.html",
        requests=requests,
        status_filter=status_filter,
    )


@admin_bp.get("/requests/<int:request_id>")
@role_required("admin")
def request_detail(request_id: int):
    tutoring_request = db.session.get(TutoringRequest, request_id)

    if tutoring_request is None:
        abort(404)

    guardian_links = (
        StudentGuardian.query
        .filter_by(student_id=tutoring_request.student_id)
        .all()
    )

    matching_tutors = get_matching_tutors_for_request(tutoring_request)

    return render_template(
        "admin/request_detail.html",
        tutoring_request=tutoring_request,
        guardian_links=guardian_links,
        matching_tutors=matching_tutors,
    )

@admin_bp.post("/requests/<int:request_id>/assign/<int:tutor_profile_id>")
@role_required("admin")
def assign_tutor_to_request(request_id: int, tutor_profile_id: int):
    tutoring_request = db.session.get(TutoringRequest, request_id)

    if tutoring_request is None:
        abort(404)

    tutor_profile = db.session.get(TutorProfile, tutor_profile_id)

    if tutor_profile is None:
        abort(404)

    if tutor_profile.approval_status != "approved":
        flash(
            "Only approved tutors can be assigned.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    if not tutor_profile.user.is_active:
        flash(
            "This tutor account is inactive.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    if not tutor_profile.is_accepting_students:
        flash(
            "This tutor is not currently accepting students.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    tutor_subject_ids = {
        link.subject_id
        for link in tutor_profile.subject_links
    }

    if tutoring_request.subject_id not in tutor_subject_ids:
        flash(
            "This tutor does not teach the requested subject.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    if not tutor_supports_student_grade(
        tutor_profile,
        tutoring_request.student.grade_level,
    ):
        flash(
            "This tutor does not support the student's grade level.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    if not tutor_has_weekly_availability_for_request(
        tutor_profile,
        tutoring_request,
    ):
        flash(
            "This tutor does not have weekly availability overlapping the requested time.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    if tutor_has_exception_conflict(
        tutor_profile,
        tutoring_request,
    ):
        flash(
            "This tutor has an availability exception during the requested time.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    tutoring_request.assigned_tutor_profile = tutor_profile
    tutoring_request.status = "matched"

    db.session.commit()

    flash(
        f"{tutor_profile.user.full_name} has been assigned to this request.",
        "success",
    )

    return redirect(
        url_for(
            "admin.request_detail",
            request_id=tutoring_request.id,
        )
    )