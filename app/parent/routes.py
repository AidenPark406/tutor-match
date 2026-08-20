from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user

from app.extensions import db
from app.models import (
    Student,
    StudentGuardian,
    Subject,
    TutoringRequest,
    TutoringSession,
)
from app.parent.forms import StudentForm, TutoringRequestForm
from app.utils import role_required


parent_bp = Blueprint(
    "parent",
    __name__,
    url_prefix="/parent",
)

def get_current_parent_student_links():
    """Return active students linked to the current parent."""

    return (
        StudentGuardian.query
        .filter_by(guardian_user_id=current_user.id)
        .join(Student)
        .filter(Student.is_active.is_(True))
        .order_by(Student.last_name, Student.first_name)
        .all()
    )

def get_guardian_link_or_403(student_id: int) -> StudentGuardian:
    """Return the current parent's guardian link for a student or abort."""

    guardian_link = (
        StudentGuardian.query
        .filter_by(
            student_id=student_id,
            guardian_user_id=current_user.id,
        )
        .first()
    )

    if guardian_link is None:
        abort(403)

    return guardian_link


@parent_bp.get("/dashboard")
@role_required("parent")
def dashboard():
    return render_template("parent/dashboard.html")


@parent_bp.route("/students/new", methods=["GET", "POST"])
@role_required("parent")
def add_student():
    form = StudentForm()

    if form.validate_on_submit():
        student = Student(
            first_name=form.first_name.data.strip(),
            last_name=form.last_name.data.strip(),
            grade_level=form.grade_level.data,
            timezone=form.timezone.data,
            school_name=(
                form.school_name.data.strip()
                if form.school_name.data
                else None
            ),
            notes=(
                form.notes.data.strip()
                if form.notes.data
                else None
            ),
        )

        guardian_link = StudentGuardian(
            student=student,
            guardian=current_user,
            relationship="parent/guardian",
            is_primary=True,
            can_schedule=True,
            can_view_reports=True,
            can_manage_payments=True,
        )

        db.session.add(student)
        db.session.add(guardian_link)
        db.session.commit()

        flash(
            f"{student.first_name} has been added successfully.",
            "success",
        )

        return redirect(url_for("parent.students"))

    return render_template(
        "parent/add_student.html",
        form=form,
    )

def get_tutoring_request_or_403(request_id: int) -> TutoringRequest:
    """Return a tutoring request if it belongs to the current parent."""

    tutoring_request = db.session.get(TutoringRequest, request_id)

    if tutoring_request is None:
        abort(404)

    guardian_link = (
        StudentGuardian.query
        .filter_by(
            student_id=tutoring_request.student_id,
            guardian_user_id=current_user.id,
        )
        .first()
    )

    if guardian_link is None:
        abort(403)

    return tutoring_request

@parent_bp.get("/students")
@role_required("parent")
def students():
    guardian_links = get_current_parent_student_links()

    return render_template(
        "parent/students.html",
        guardian_links=guardian_links,
    )


@parent_bp.get("/students/<int:student_id>")
@role_required("parent")
def student_detail(student_id: int):
    guardian_link = get_guardian_link_or_403(student_id)

    return render_template(
        "parent/student_detail.html",
        guardian_link=guardian_link,
    )

@parent_bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@role_required("parent")
def edit_student(student_id: int):
    guardian_link = get_guardian_link_or_403(student_id)
    student = guardian_link.student

    form = StudentForm(obj=student)

    if form.validate_on_submit():
        student.first_name = form.first_name.data.strip()
        student.last_name = form.last_name.data.strip()
        student.grade_level = form.grade_level.data
        student.timezone = form.timezone.data
        student.school_name = (
            form.school_name.data.strip()
            if form.school_name.data
            else None
        )
        student.notes = (
            form.notes.data.strip()
            if form.notes.data
            else None
        )

        db.session.commit()

        flash(
            f"{student.first_name}'s profile has been updated.",
            "success",
        )

        return redirect(
            url_for(
                "parent.student_detail",
                student_id=student.id,
            )
        )

    return render_template(
        "parent/edit_student.html",
        form=form,
        student=student,
    )

@parent_bp.post("/students/<int:student_id>/archive")
@role_required("parent")
def archive_student(student_id: int):
    guardian_link = get_guardian_link_or_403(student_id)
    student = guardian_link.student

    student.is_active = False

    db.session.commit()

    flash(
        f"{student.first_name} has been archived.",
        "success",
    )

    return redirect(url_for("parent.students"))


@parent_bp.route("/requests/new", methods=["GET", "POST"])
@role_required("parent")
def new_tutoring_request():
    student_links = get_current_parent_student_links()

    if not student_links:
        flash(
            "Please add a student before creating a tutoring request.",
            "warning",
        )

        return redirect(url_for("parent.add_student"))

    active_subjects = (
        Subject.query
        .filter_by(is_active=True)
        .order_by(Subject.name)
        .all()
    )

    if not active_subjects:
        flash(
            "No subjects are currently available. Please contact an administrator.",
            "danger",
        )

        return redirect(url_for("parent.dashboard"))

    form = TutoringRequestForm()

    form.student_id.choices = [
        (link.student.id, link.student.full_name)
        for link in student_links
    ]

    form.subject_id.choices = [
        (subject.id, subject.name)
        for subject in active_subjects
    ]

    if form.validate_on_submit():
        selected_student_ids = {
            link.student.id
            for link in student_links
        }

        if form.student_id.data not in selected_student_ids:
            abort(403)

        preferred_start = datetime.combine(
            form.preferred_start_date.data,
            form.preferred_start_time.data,
        )

        preferred_end = datetime.combine(
            form.preferred_end_date.data,
            form.preferred_end_time.data,
        )

        tutoring_request = TutoringRequest(
            student_id=form.student_id.data,
            subject_id=form.subject_id.data,
            preferred_start=preferred_start,
            preferred_end=preferred_end,
            duration_minutes=form.duration_minutes.data,
            status="new",
            notes=(
                form.notes.data.strip()
                if form.notes.data
                else None
            ),
        )

        db.session.add(tutoring_request)
        db.session.commit()

        flash(
            "Your tutoring request has been submitted.",
            "success",
        )

        return redirect(url_for("parent.tutoring_requests"))

    return render_template(
        "parent/new_tutoring_request.html",
        form=form,
    )


@parent_bp.get("/requests")
@role_required("parent")
def tutoring_requests():
    student_links = (
        StudentGuardian.query
        .filter_by(guardian_user_id=current_user.id)
        .all()
    )

    student_ids = [
        link.student_id
        for link in student_links
    ]

    requests = (
        TutoringRequest.query
        .filter(TutoringRequest.student_id.in_(student_ids))
        .order_by(TutoringRequest.created_at.desc())
        .all()
        if student_ids
        else []
    )

    return render_template(
        "parent/tutoring_requests.html",
        requests=requests,
    )

@parent_bp.get("/requests/<int:request_id>")
@role_required("parent")
def tutoring_request_detail(request_id: int):
    tutoring_request = get_tutoring_request_or_403(request_id)

    return render_template(
        "parent/tutoring_request_detail.html",
        tutoring_request=tutoring_request,
    )

@parent_bp.get("/sessions")
@role_required("parent")
def sessions():
    student_links = (
        StudentGuardian.query
        .filter_by(guardian_user_id=current_user.id)
        .all()
    )

    student_ids = [
        link.student_id
        for link in student_links
    ]

    upcoming_sessions = (
        TutoringSession.query
        .filter(TutoringSession.student_id.in_(student_ids))
        .filter(TutoringSession.status == "scheduled")
        .filter(TutoringSession.start_at >= datetime.now())
        .order_by(TutoringSession.start_at)
        .all()
        if student_ids
        else []
    )

    return render_template(
        "parent/sessions.html",
        sessions=upcoming_sessions,
    )