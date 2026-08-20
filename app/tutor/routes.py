from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import (
    Subject,
    TutorAvailability,
    TutorAvailabilityException,
    TutorProfile,
    TutorSubject,
    TutoringSession,
)
from app.tutor.forms import (
    AvailabilityExceptionForm,
    AvailabilityForm,
    TutorProfileForm,
)
from app.utils import role_required


tutor_bp = Blueprint(
    "tutor",
    __name__,
    url_prefix="/tutor",
)

WEEKDAY_LABELS = {
    0: "Monday",
    1: "Tuesday",
    2: "Wednesday",
    3: "Thursday",
    4: "Friday",
    5: "Saturday",
    6: "Sunday",
}

def format_time_range(block: TutorAvailability) -> str:
    """Return a readable time range for an availability block."""

    return (
        f"{block.start_time.strftime('%I:%M %p')} – "
        f"{block.end_time.strftime('%I:%M %p')}"
    )

def get_or_create_tutor_profile() -> TutorProfile:
    """Return the current user's tutor profile, creating one if needed."""

    tutor_profile = TutorProfile.query.filter_by(
        user_id=current_user.id
    ).first()

    if tutor_profile is None:
        tutor_profile = TutorProfile(
            user=current_user,
            timezone=current_user.timezone,
            approval_status="pending",
        )

        db.session.add(tutor_profile)
        db.session.commit()

    return tutor_profile


def has_overlapping_availability(
    tutor_profile: TutorProfile,
    weekday: int,
    start_time,
    end_time,
) -> bool:
    """Return True if a new block overlaps an existing block."""

    overlapping_block = (
        TutorAvailability.query
        .filter_by(
            tutor_profile_id=tutor_profile.id,
            weekday=weekday,
        )
        .filter(TutorAvailability.start_time < end_time)
        .filter(TutorAvailability.end_time > start_time)
        .first()
    )

    return overlapping_block is not None

def has_overlapping_exception(
    tutor_profile: TutorProfile,
    start_at: datetime,
    end_at: datetime,
) -> bool:
    """Return True if a new exception overlaps an existing exception."""

    overlapping_exception = (
        TutorAvailabilityException.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .filter(TutorAvailabilityException.start_at < end_at)
        .filter(TutorAvailabilityException.end_at > start_at)
        .first()
    )

    return overlapping_exception is not None


@tutor_bp.get("/dashboard")
@role_required("tutor")
def dashboard():
    return render_template("tutor/dashboard.html")


@tutor_bp.route("/profile", methods=["GET", "POST"])
@role_required("tutor")
def profile():
    tutor_profile = TutorProfile.query.filter_by(
        user_id=current_user.id
    ).first()

    if tutor_profile is None:
        tutor_profile = TutorProfile(
            user=current_user,
            timezone=current_user.timezone,
            approval_status="pending",
        )

    form = TutorProfileForm(obj=tutor_profile)

    active_subjects = (
        Subject.query
        .filter_by(is_active=True)
        .order_by(Subject.name)
        .all()
    )

    form.subjects.choices = [
        (subject.id, subject.name)
        for subject in active_subjects
    ]

    # Only pre-fill selected subjects on GET.
    # Do NOT do this on POST, or it overwrites the submitted form data.
    if tutor_profile.id and request.method == "GET":
        form.subjects.data = [
            link.subject_id
            for link in tutor_profile.subject_links
        ]

    if form.validate_on_submit():
        tutor_profile.bio = (
            form.bio.data.strip()
            if form.bio.data
            else None
        )

        tutor_profile.timezone = form.timezone.data
        tutor_profile.minimum_grade = form.minimum_grade.data
        tutor_profile.maximum_grade = form.maximum_grade.data
        tutor_profile.is_accepting_students = form.is_accepting_students.data

        db.session.add(tutor_profile)
        db.session.flush()

        TutorSubject.query.filter_by(
            tutor_profile_id=tutor_profile.id
        ).delete()

        for subject_id in form.subjects.data:
            tutor_subject = TutorSubject(
                tutor_profile_id=tutor_profile.id,
                subject_id=subject_id,
            )
            db.session.add(tutor_subject)

        db.session.commit()

        flash(
            "Your tutor profile has been saved.",
            "success",
        )

        return redirect(url_for("tutor.profile"))

    return render_template(
        "tutor/profile.html",
        form=form,
        tutor_profile=tutor_profile,
    )


@tutor_bp.route("/availability", methods=["GET", "POST"])
@role_required("tutor")
def availability():
    tutor_profile = get_or_create_tutor_profile()
    form = AvailabilityForm()

    if form.validate_on_submit():
        weekday = int(form.weekday.data)
        start_time = form.start_time.data
        end_time = form.end_time.data

        if has_overlapping_availability(
            tutor_profile,
            weekday,
            start_time,
            end_time,
        ):
            flash(
                "That availability block overlaps with an existing block.",
                "danger",
            )

            return redirect(url_for("tutor.availability"))

        availability_block = TutorAvailability(
            tutor_profile=tutor_profile,
            weekday=weekday,
            start_time=start_time,
            end_time=end_time,
            timezone=tutor_profile.timezone,
        )

        db.session.add(availability_block)
        db.session.commit()

        flash(
            "Availability block added successfully.",
            "success",
        )

        return redirect(url_for("tutor.availability"))

    availability_blocks = (
        TutorAvailability.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .order_by(
            TutorAvailability.weekday,
            TutorAvailability.start_time,
        )
        .all()
    )

    return render_template(
        "tutor/availability.html",
        form=form,
        availability_blocks=availability_blocks,
        weekday_labels=WEEKDAY_LABELS,
        format_time_range=format_time_range,
    )


@tutor_bp.post("/availability/<int:availability_id>/delete")
@role_required("tutor")
def delete_availability(availability_id: int):
    tutor_profile = get_or_create_tutor_profile()

    availability_block = db.session.get(
        TutorAvailability,
        availability_id,
    )

    if availability_block is None:
        abort(404)

    if availability_block.tutor_profile_id != tutor_profile.id:
        abort(403)

    db.session.delete(availability_block)
    db.session.commit()

    flash(
        "Availability block removed.",
        "success",
    )

    return redirect(url_for("tutor.availability"))

@tutor_bp.route("/availability/exceptions", methods=["GET", "POST"])
@role_required("tutor")
def availability_exceptions():
    tutor_profile = get_or_create_tutor_profile()
    form = AvailabilityExceptionForm()

    if form.validate_on_submit():
        start_at = datetime.combine(
            form.start_date.data,
            form.start_time.data,
        )

        end_at = datetime.combine(
            form.end_date.data,
            form.end_time.data,
        )

        if has_overlapping_exception(
            tutor_profile,
            start_at,
            end_at,
        ):
            flash(
                "That exception overlaps with an existing exception.",
                "danger",
            )

            return redirect(url_for("tutor.availability_exceptions"))

        exception = TutorAvailabilityException(
            tutor_profile=tutor_profile,
            start_at=start_at,
            end_at=end_at,
            reason=form.reason.data,
            notes=(
                form.notes.data.strip()
                if form.notes.data
                else None
            ),
        )

        db.session.add(exception)
        db.session.commit()

        flash(
            "Availability exception added successfully.",
            "success",
        )

        return redirect(url_for("tutor.availability_exceptions"))

    exceptions = (
        TutorAvailabilityException.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .order_by(TutorAvailabilityException.start_at)
        .all()
    )

    return render_template(
        "tutor/availability_exceptions.html",
        form=form,
        exceptions=exceptions,
        tutor_profile=tutor_profile,
    )


@tutor_bp.post("/availability/exceptions/<int:exception_id>/delete")
@role_required("tutor")
def delete_availability_exception(exception_id: int):
    tutor_profile = get_or_create_tutor_profile()

    exception = db.session.get(
        TutorAvailabilityException,
        exception_id,
    )

    if exception is None:
        abort(404)

    if exception.tutor_profile_id != tutor_profile.id:
        abort(403)

    db.session.delete(exception)
    db.session.commit()

    flash(
        "Availability exception removed.",
        "success",
    )

    return redirect(url_for("tutor.availability_exceptions"))

@tutor_bp.get("/sessions")
@role_required("tutor")
def sessions():
    tutor_profile = get_or_create_tutor_profile()

    upcoming_sessions = (
        TutoringSession.query
        .filter_by(tutor_profile_id=tutor_profile.id)
        .filter(TutoringSession.status == "scheduled")
        .filter(TutoringSession.start_at >= datetime.now())
        .order_by(TutoringSession.start_at)
        .all()
    )

    return render_template(
        "tutor/sessions.html",
        sessions=upcoming_sessions,
    )