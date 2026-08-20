from datetime import time, datetime

from pathlib import Path

from app.google_calendar import create_calendar_event_for_session

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from app.extensions import db
from app.models import (
    Student,
    StudentGuardian,
    TutorAvailability,
    TutorAvailabilityException,
    TutorProfile,
    TutorSubject,
    TutoringRequest,
    TutoringSession,
    User,
)
from app.utils import role_required

from app.google_calendar import (
    cancel_calendar_event_for_session,
    create_calendar_event_for_session,
    update_calendar_event_for_session,
)

from app.admin.forms import CreateSessionForm, RescheduleSessionForm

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
) -> list[dict]:
    """Return ranked eligible tutor matches for a request."""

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

    ranked_matches = []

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

        if get_tutor_session_conflict(
            tutor_profile.id,
            tutoring_request.preferred_start,
            tutoring_request.preferred_end,
        ):
            continue

        ranked_matches.append(
            score_tutor_for_request(
                tutor_profile,
                tutoring_request,
            )
        )

    ranked_matches.sort(
        key=lambda match: match["score"],
        reverse=True,
    )

    return ranked_matches

def get_tutor_session_conflict(
    tutor_profile_id: int,
    start_at,
    end_at,
    exclude_session_id: int | None = None,
) -> TutoringSession | None:
    query = (
        TutoringSession.query
        .filter_by(tutor_profile_id=tutor_profile_id)
        .filter(TutoringSession.status.in_(["pending", "scheduled"]))
        .filter(TutoringSession.start_at < end_at)
        .filter(TutoringSession.end_at > start_at)
    )

    if exclude_session_id is not None:
        query = query.filter(TutoringSession.id != exclude_session_id)

    return query.first()


def get_student_session_conflict(
    student_id: int,
    start_at,
    end_at,
    exclude_session_id: int | None = None,
) -> TutoringSession | None:
    query = (
        TutoringSession.query
        .filter_by(student_id=student_id)
        .filter(TutoringSession.status.in_(["pending", "scheduled"]))
        .filter(TutoringSession.start_at < end_at)
        .filter(TutoringSession.end_at > start_at)
    )

    if exclude_session_id is not None:
        query = query.filter(TutoringSession.id != exclude_session_id)

    return query.first()


def get_student_session_conflict(
    student_id: int,
    start_at,
    end_at,
) -> TutoringSession | None:
    """Return an overlapping active session for this student, if one exists."""

    return (
        TutoringSession.query
        .filter_by(student_id=student_id)
        .filter(TutoringSession.status.in_(["scheduled"]))
        .filter(TutoringSession.start_at < end_at)
        .filter(TutoringSession.end_at > start_at)
        .first()
    )

def get_active_session_count(tutor_profile: TutorProfile) -> int:
    """Return the number of currently scheduled sessions for a tutor."""

    return (
        TutoringSession.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .filter(TutoringSession.status == "scheduled")
        .count()
    )


def score_tutor_for_request(
    tutor_profile: TutorProfile,
    tutoring_request: TutoringRequest,
) -> dict:
    """Return a score and explanation for why a tutor matches a request."""

    score = 0
    reasons = []

    # Subject match
    tutor_subject_ids = {
        link.subject_id
        for link in tutor_profile.subject_links
    }

    if tutoring_request.subject_id in tutor_subject_ids:
        score += 30
        reasons.append("Teaches requested subject")

    # Grade match
    if tutor_supports_student_grade(
        tutor_profile,
        tutoring_request.student.grade_level,
    ):
        score += 20
        reasons.append("Supports student grade level")

    # Availability match
    if tutor_has_weekly_availability_for_request(
        tutor_profile,
        tutoring_request,
    ):
        score += 25
        reasons.append("Available during requested time")

    # Time zone match
    if tutor_profile.timezone == tutoring_request.student.timezone:
        score += 10
        reasons.append("Same time zone as student")
    else:
        reasons.append("Different time zone")

    # Workload score
    active_session_count = get_active_session_count(tutor_profile)

    if active_session_count == 0:
        score += 15
        reasons.append("No scheduled sessions yet")
    elif active_session_count <= 2:
        score += 10
        reasons.append("Light current workload")
    elif active_session_count <= 5:
        score += 5
        reasons.append("Moderate current workload")
    else:
        reasons.append("Heavy current workload")

    return {
        "profile": tutor_profile,
        "score": score,
        "reasons": reasons,
        "active_session_count": active_session_count,
    }

SESSION_STATUS_LABELS = {
    "pending": "Pending",
    "scheduled": "Scheduled",
    "completed": "Completed",
    "cancelled": "Cancelled",
    "no_show": "No Show",
    "calendar_error": "Calendar Error",
}


VALID_SESSION_STATUSES = set(SESSION_STATUS_LABELS.keys())


def update_request_status_from_sessions(tutoring_request: TutoringRequest) -> None:
    """Update request status based on linked sessions."""

    active_session = (
        TutoringSession.query
        .filter_by(request_id=tutoring_request.id)
        .filter(TutoringSession.status.in_(["pending", "scheduled"]))
        .first()
    )

    if active_session is not None:
        tutoring_request.status = "scheduled"
        return

    completed_session = (
        TutoringSession.query
        .filter_by(request_id=tutoring_request.id)
        .filter_by(status="completed")
        .first()
    )

    if completed_session is not None:
        tutoring_request.status = "closed"
        return

    cancelled_or_no_show_session = (
        TutoringSession.query
        .filter_by(request_id=tutoring_request.id)
        .filter(TutoringSession.status.in_(["cancelled", "no_show", "calendar_error"]))
        .first()
    )

    if cancelled_or_no_show_session is not None:
        tutoring_request.status = "matched"

def get_google_token_path() -> Path:
    return Path(current_app.config["GOOGLE_TOKEN_FILE"])


def get_google_client_secrets_path() -> Path:
    return Path(current_app.config["GOOGLE_CLIENT_SECRETS_FILE"])


def get_google_scopes() -> list[str]:
    return current_app.config["GOOGLE_CALENDAR_SCOPES"]


def load_google_credentials() -> Credentials | None:
    token_path = get_google_token_path()

    if not token_path.exists():
        return None

    creds = Credentials.from_authorized_user_file(
        str(token_path),
        get_google_scopes(),
    )

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(GoogleAuthRequest())
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return creds


def google_connection_status() -> dict:
    creds = load_google_credentials()

    if creds is None:
        return {
            "connected": False,
            "valid": False,
            "expired": None,
            "has_refresh_token": False,
        }

    return {
        "connected": True,
        "valid": creds.valid,
        "expired": creds.expired,
        "has_refresh_token": bool(creds.refresh_token),
    }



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

    session_form = CreateSessionForm()

    # Pre-fill session form with the parent's preferred window.
    session_form.start_date.data = tutoring_request.preferred_start.date()
    session_form.start_time.data = tutoring_request.preferred_start.time()
    session_form.end_date.data = tutoring_request.preferred_end.date()
    session_form.end_time.data = tutoring_request.preferred_end.time()

    existing_sessions = (
        TutoringSession.query
        .filter_by(request_id=tutoring_request.id)
        .order_by(TutoringSession.start_at)
        .all()
    )

    return render_template(
        "admin/request_detail.html",
        tutoring_request=tutoring_request,
        guardian_links=guardian_links,
        matching_tutors=matching_tutors,
        session_form=session_form,
        existing_sessions=existing_sessions,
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

    if tutoring_request.assigned_tutor_profile_id == tutor_profile.id:
        flash(
            "This tutor is already assigned to this request.",
            "info",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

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


@admin_bp.post("/requests/<int:request_id>/sessions/new")
@role_required("admin")
def create_session_from_request(request_id: int):
    tutoring_request = db.session.get(TutoringRequest, request_id)

    if tutoring_request is None:
        abort(404)

    if tutoring_request.assigned_tutor_profile is None:
        flash(
            "Assign a tutor before creating a session.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    form = CreateSessionForm()

    if not form.validate_on_submit():
        flash(
            "Please correct the session date and time fields.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    start_at = datetime.combine(
        form.start_date.data,
        form.start_time.data,
    )

    end_at = datetime.combine(
        form.end_date.data,
        form.end_time.data,
    )

    tutor_conflict = get_tutor_session_conflict(
        tutoring_request.assigned_tutor_profile_id,
        start_at,
        end_at,
    )

    if tutor_conflict is not None:
        flash(
            (
                "This tutor already has a scheduled session from "
                f"{tutor_conflict.start_at.strftime('%Y-%m-%d %I:%M %p')} "
                f"to {tutor_conflict.end_at.strftime('%Y-%m-%d %I:%M %p')}."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    student_conflict = get_student_session_conflict(
        tutoring_request.student_id,
        start_at,
        end_at,
    )

    if student_conflict is not None:
        flash(
            (
                "This student already has a scheduled session from "
                f"{student_conflict.start_at.strftime('%Y-%m-%d %I:%M %p')} "
                f"to {student_conflict.end_at.strftime('%Y-%m-%d %I:%M %p')}."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "admin.request_detail",
                request_id=tutoring_request.id,
            )
        )

    existing_active_session = (
        TutoringSession.query
        .filter_by(request_id=tutoring_request.id)
        .filter(TutoringSession.status.in_(["pending", "scheduled"]))
        .first()
    )

    if existing_active_session is not None:
        flash(
            "This request already has an active session. Open the existing session instead of creating a duplicate.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.session_detail",
                session_id=existing_active_session.id,
            )
        )

    session = TutoringSession(
        student_id=tutoring_request.student_id,
        tutor_profile_id=tutoring_request.assigned_tutor_profile_id,
        subject_id=tutoring_request.subject_id,
        request_id=tutoring_request.id,
        start_at=start_at,
        end_at=end_at,
        status="scheduled",
        meeting_url=(
            form.meeting_url.data.strip()
            if form.meeting_url.data
            else None
        ),
        calendar_sync_status="not_synced",
    )

    db.session.add(session)

    tutoring_request.status = "scheduled"

    db.session.commit()

    try:
        created_event = create_calendar_event_for_session(session)

        session.google_event_id = created_event.get("id")
        session.calendar_sync_status = "synced"
        session.calendar_sync_error = None

        hangout_link = created_event.get("hangoutLink")

        if hangout_link:
            session.meeting_url = hangout_link

        db.session.commit()

        flash(
            "Session has been created and synced to Google Calendar.",
            "success",
        )

    except Exception as error:
        session.calendar_sync_status = "failed"
        session.calendar_sync_error = str(error)
        session.status = "calendar_error"
        tutoring_request.status = "matched"

        db.session.commit()

        flash(
            "Session was created locally, but Google Calendar sync failed. "
            "You can retry from the session detail page.",
            "danger",
        )

    return redirect(
        url_for(
            "admin.request_detail",
            request_id=tutoring_request.id,
        )
    )

@admin_bp.get("/sessions")
@role_required("admin")
def sessions():
    status_filter = request.args.get("status", "scheduled")
    tutor_filter = request.args.get("tutor_id", type=int)
    student_filter = request.args.get("student_id", type=int)
    date_filter = request.args.get("date", "").strip()

    query = TutoringSession.query

    if status_filter in {"scheduled", "completed", "cancelled", "no_show"}:
        query = query.filter(TutoringSession.status == status_filter)
    elif status_filter == "upcoming":
        query = query.filter(TutoringSession.start_at >= datetime.now())
        query = query.filter(TutoringSession.status == "scheduled")
    elif status_filter == "past":
        query = query.filter(TutoringSession.start_at < datetime.now())

    if tutor_filter:
        query = query.filter(TutoringSession.tutor_profile_id == tutor_filter)

    if student_filter:
        query = query.filter(TutoringSession.student_id == student_filter)

    if date_filter:
        try:
            selected_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
            query = query.filter(db.func.date(TutoringSession.start_at) == selected_date)
        except ValueError:
            flash("Invalid date filter.", "warning")

    sessions = (
        query
        .order_by(TutoringSession.start_at.desc())
        .all()
    )

    tutors = (
        TutorProfile.query
        .join(User, TutorProfile.user_id == User.id)
        .order_by(User.last_name, User.first_name)
        .all()
    )

    students = (
        Student.query
        .order_by(Student.last_name, Student.first_name)
        .all()
    )

    return render_template(
        "admin/sessions.html",
        sessions=sessions,
        tutors=tutors,
        students=students,
        status_filter=status_filter,
        tutor_filter=tutor_filter,
        student_filter=student_filter,
        date_filter=date_filter,
    )


@admin_bp.get("/sessions/<int:session_id>")
@role_required("admin")
def session_detail(session_id: int):
    session_obj = db.session.get(TutoringSession, session_id)

    if session_obj is None:
        abort(404)

    guardian_links = (
        StudentGuardian.query
        .filter_by(student_id=session_obj.student_id)
        .all()
    )

    reschedule_form = RescheduleSessionForm()
    reschedule_form.start_date.data = session_obj.start_at.date()
    reschedule_form.start_time.data = session_obj.start_at.time()
    reschedule_form.end_date.data = session_obj.end_at.date()
    reschedule_form.end_time.data = session_obj.end_at.time()

    return render_template(
        "admin/session_detail.html",
        session=session_obj,
        guardian_links=guardian_links,
        reschedule_form=reschedule_form,
    )

@admin_bp.post("/sessions/<int:session_id>/status/<status>")
@role_required("admin")
def update_session_status(session_id: int, status: str):
    session_obj = db.session.get(TutoringSession, session_id)

    if session_obj is None:
        abort(404)

    if status not in VALID_SESSION_STATUSES:
        abort(400)

    old_status = session_obj.status

    if status == "cancelled" and session_obj.google_event_id:
        try:
            cancel_calendar_event_for_session(session_obj)

            session_obj.status = "cancelled"
            session_obj.calendar_sync_status = "synced"
            session_obj.calendar_sync_error = None

            if session_obj.tutoring_request:
                update_request_status_from_sessions(session_obj.tutoring_request)

            db.session.commit()

            flash(
                "Session was cancelled and the Google Calendar event was cancelled.",
                "success",
            )

            return redirect(
                url_for(
                    "admin.session_detail",
                    session_id=session_obj.id,
                )
            )

        except Exception as error:
            session_obj.calendar_sync_status = "failed"
            session_obj.calendar_sync_error = str(error)

            db.session.commit()

            flash(
                "Session was not cancelled because Google Calendar cancellation failed. "
                "Error details were saved.",
                "danger",
            )

            return redirect(
                url_for(
                    "admin.session_detail",
                    session_id=session_obj.id,
                )
            )

    session_obj.status = status

    if status == "calendar_error":
        session_obj.calendar_sync_status = "failed"
        session_obj.calendar_sync_error = (
            session_obj.calendar_sync_error
            or "Session was manually marked as calendar_error."
        )

    if status in {"scheduled", "completed", "no_show"}:
        if session_obj.calendar_sync_status != "failed":
            session_obj.calendar_sync_error = None

    if session_obj.tutoring_request:
        update_request_status_from_sessions(session_obj.tutoring_request)

    db.session.commit()

    flash(
        (
            "Session status changed from "
            f"{SESSION_STATUS_LABELS.get(old_status, old_status)} "
            f"to {SESSION_STATUS_LABELS[status]}."
        ),
        "success",
    )

    return redirect(
        url_for(
            "admin.session_detail",
            session_id=session_obj.id,
        )
    )

@admin_bp.get("/google/status")
@role_required("admin")
def google_status():
    status = google_connection_status()

    return render_template(
        "admin/google_status.html",
        status=status,
    )


@admin_bp.get("/google/connect")
@role_required("admin")
def google_connect():
    client_secrets_path = get_google_client_secrets_path()

    if not client_secrets_path.exists():
        flash(
            "credentials.json was not found. Download it from Google Cloud Console and place it in the project root.",
            "danger",
        )

        return redirect(url_for("admin.google_status"))

    flow = Flow.from_client_secrets_file(
        str(client_secrets_path),
        scopes=get_google_scopes(),
        redirect_uri=url_for(
            "admin.google_oauth2callback",
            _external=True,
        ),
    )

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )

    session["google_oauth_state"] = state
    session["google_code_verifier"] = flow.code_verifier

    return redirect(authorization_url)


@admin_bp.get("/google/oauth2callback")
@role_required("admin")
def google_oauth2callback():
    state = session.get("google_oauth_state")
    code_verifier = session.get("google_code_verifier")

    if not state:
        flash(
            "OAuth state was missing. Please try connecting Google again.",
            "danger",
        )

        return redirect(url_for("admin.google_status"))

    if not code_verifier:
        flash(
            "OAuth code verifier was missing. Please try connecting Google again.",
            "danger",
        )

        return redirect(url_for("admin.google_status"))

    flow = Flow.from_client_secrets_file(
        str(get_google_client_secrets_path()),
        scopes=get_google_scopes(),
        state=state,
        redirect_uri=url_for(
            "admin.google_oauth2callback",
            _external=True,
        ),
        code_verifier=code_verifier,
    )

    flow.fetch_token(
        authorization_response=request.url,
    )

    credentials = flow.credentials

    get_google_token_path().write_text(
        credentials.to_json(),
        encoding="utf-8",
    )

    session.pop("google_oauth_state", None)
    session.pop("google_code_verifier", None)

    flash(
        "Google Calendar has been connected successfully.",
        "success",
    )

    return redirect(url_for("admin.google_status"))


@admin_bp.post("/google/disconnect")
@role_required("admin")
def google_disconnect():
    token_path = get_google_token_path()

    if token_path.exists():
        token_path.unlink()

    flash(
        "Google Calendar connection has been removed from this local app.",
        "success",
    )

    return redirect(url_for("admin.google_status"))

@admin_bp.post("/sessions/<int:session_id>/reschedule")
@role_required("admin")
def reschedule_session(session_id: int):
    session_obj = db.session.get(TutoringSession, session_id)

    if session_obj is None:
        abort(404)

    form = RescheduleSessionForm()

    if not form.validate_on_submit():
        flash(
            "Please correct the reschedule date and time fields.",
            "danger",
        )

        return redirect(
            url_for(
                "admin.session_detail",
                session_id=session_obj.id,
            )
        )

    new_start_at = datetime.combine(
        form.start_date.data,
        form.start_time.data,
    )

    new_end_at = datetime.combine(
        form.end_date.data,
        form.end_time.data,
    )

    tutor_conflict = get_tutor_session_conflict(
        session_obj.tutor_profile_id,
        new_start_at,
        new_end_at,
        exclude_session_id=session_obj.id,
    )

    if tutor_conflict is not None:
        flash(
            (
                "This tutor already has a scheduled session from "
                f"{tutor_conflict.start_at.strftime('%Y-%m-%d %I:%M %p')} "
                f"to {tutor_conflict.end_at.strftime('%Y-%m-%d %I:%M %p')}."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "admin.session_detail",
                session_id=session_obj.id,
            )
        )

    student_conflict = get_student_session_conflict(
        session_obj.student_id,
        new_start_at,
        new_end_at,
        exclude_session_id=session_obj.id,
    )

    if student_conflict is not None:
        flash(
            (
                "This student already has a scheduled session from "
                f"{student_conflict.start_at.strftime('%Y-%m-%d %I:%M %p')} "
                f"to {student_conflict.end_at.strftime('%Y-%m-%d %I:%M %p')}."
            ),
            "danger",
        )

        return redirect(
            url_for(
                "admin.session_detail",
                session_id=session_obj.id,
            )
        )

    old_start_at = session_obj.start_at
    old_end_at = session_obj.end_at

    session_obj.start_at = new_start_at
    session_obj.end_at = new_end_at

    if session_obj.status in {"cancelled", "completed", "no_show"}:
        session_obj.status = "scheduled"

    db.session.commit()

    if session_obj.google_event_id:
        try:
            updated_event = update_calendar_event_for_session(session_obj)

            session_obj.calendar_sync_status = "synced"

            hangout_link = updated_event.get("hangoutLink")

            if hangout_link:
                session_obj.meeting_url = hangout_link

            db.session.commit()

            flash(
                "Session was rescheduled and Google Calendar was updated.",
                "success",
            )

        except Exception as error:
            session_obj.start_at = old_start_at
            session_obj.end_at = old_end_at
            session_obj.calendar_sync_status = "failed"
            session_obj.calendar_sync_error = str(error)

            db.session.commit()

            flash(
                "Google Calendar update failed, so the local session time was restored. "
                "You can retry after fixing the issue.",
                "danger",
            )
    else:
        session_obj.calendar_sync_status = "not_synced"

        db.session.commit()

        flash(
            "Session was rescheduled locally. No Google event ID exists yet, so Calendar was not updated.",
            "warning",
        )

    return redirect(
        url_for(
            "admin.session_detail",
            session_id=session_obj.id,
        )
    )