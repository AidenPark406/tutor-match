from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db
from app.models import Subject, TutorProfile, TutorSubject
from app.tutor.forms import TutorProfileForm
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