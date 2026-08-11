from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, url_for, abort
from flask_login import current_user

from app.extensions import db
from app.models import Student, StudentGuardian
from app.parent.forms import StudentForm
from app.utils import role_required


parent_bp = Blueprint(
    "parent",
    __name__,
    url_prefix="/parent",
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


@parent_bp.get("/students")
@role_required("parent")
def students():
    guardian_links = (
    StudentGuardian.query
    .filter_by(guardian_user_id=current_user.id)
    .join(Student)
    .filter(Student.is_active.is_(True))
    .order_by(Student.last_name, Student.first_name)
    .all()
)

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