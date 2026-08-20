from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utc_now() -> datetime:
    """Return the current UTC datetime."""

    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Account used to authenticate parents, tutors, and administrators."""

    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    email = db.Column(
        db.String(255),
        unique=True,
        nullable=False,
        index=True,
    )

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=True,
        index=True,
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False,
    )

    first_name = db.Column(
        db.String(100),
        nullable=False,
    )

    last_name = db.Column(
        db.String(100),
        nullable=False,
    )

    phone_number = db.Column(
        db.String(30),
        nullable=True,
    )

    timezone = db.Column(
        db.String(100),
        nullable=False,
        default="America/New_York",
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="parent",
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    email_verified = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    last_login_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    guardian_links = db.relationship(
        "StudentGuardian",
        back_populates="guardian",
        cascade="all, delete-orphan",
    )

    tutor_profile = db.relationship(
        "TutorProfile",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )

    def set_password(self, password: str) -> None:
        """Hash and store a plaintext password."""

        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Check a plaintext password against the stored hash."""

        return check_password_hash(self.password_hash, password)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __repr__(self) -> str:
        return (
            f"<User id={self.id} "
            f"email={self.email!r} "
            f"role={self.role!r}>"
        )


class Student(db.Model):
    """Student profile managed by one or more guardians."""

    __tablename__ = "students"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    first_name = db.Column(
        db.String(100),
        nullable=False,
    )

    last_name = db.Column(
        db.String(100),
        nullable=False,
    )

    grade_level = db.Column(
        db.String(30),
        nullable=False,
    )

    timezone = db.Column(
        db.String(100),
        nullable=False,
        default="America/New_York",
    )

    school_name = db.Column(
        db.String(150),
        nullable=True,
    )

    notes = db.Column(
        db.Text,
        nullable=True,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    guardian_links = db.relationship(
        "StudentGuardian",
        back_populates="student",
        cascade="all, delete-orphan",
    )

    tutoring_requests = db.relationship(
        "TutoringRequest",
        back_populates="student",
        cascade="all, delete-orphan",
    )

    sessions = db.relationship(
        "TutoringSession",
        back_populates="student",
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __repr__(self) -> str:
        return (
            f"<Student id={self.id} "
            f"name={self.full_name!r}>"
        )


class StudentGuardian(db.Model):
    """Association between a student and a guardian user account."""

    __tablename__ = "student_guardians"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False,
    )

    guardian_user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
    )

    relationship = db.Column(
        db.String(50),
        nullable=True,
    )

    is_primary = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    can_schedule = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    can_view_reports = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    can_manage_payments = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    student = db.relationship(
        "Student",
        back_populates="guardian_links",
    )

    guardian = db.relationship(
        "User",
        back_populates="guardian_links",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "guardian_user_id",
            name="uq_student_guardian",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<StudentGuardian "
            f"student_id={self.student_id} "
            f"guardian_user_id={self.guardian_user_id}>"
        )


class Subject(db.Model):
    """Academic subject offered for tutoring."""

    __tablename__ = "subjects"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    name = db.Column(
        db.String(100),
        unique=True,
        nullable=False,
        index=True,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    tutoring_requests = db.relationship(
        "TutoringRequest",
        back_populates="subject",
    )

    sessions = db.relationship(
        "TutoringSession",
        back_populates="subject",
    )

    def __repr__(self) -> str:
        return f"<Subject id={self.id} name={self.name!r}>"

class TutorProfile(db.Model):
    """Tutor-specific profile information for a user account."""

    __tablename__ = "tutor_profiles"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )

    bio = db.Column(
        db.Text,
        nullable=True,
    )

    timezone = db.Column(
        db.String(100),
        nullable=False,
        default="America/New_York",
    )

    approval_status = db.Column(
        db.String(30),
        nullable=False,
        default="pending",
    )

    minimum_grade = db.Column(
        db.String(30),
        nullable=True,
    )

    maximum_grade = db.Column(
        db.String(30),
        nullable=True,
    )

    is_accepting_students = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    user = db.relationship(
        "User",
        back_populates="tutor_profile",
    )

    subject_links = db.relationship(
        "TutorSubject",
        back_populates="tutor_profile",
        cascade="all, delete-orphan",
    )

    availability_blocks = db.relationship(
        "TutorAvailability",
        back_populates="tutor_profile",
        cascade="all, delete-orphan",
    )

    availability_exceptions = db.relationship(
        "TutorAvailabilityException",
        back_populates="tutor_profile",
        cascade="all, delete-orphan",
    )

    sessions = db.relationship(
        "TutoringSession",
        back_populates="tutor_profile",
    )

    def __repr__(self) -> str:
        return (
            f"<TutorProfile id={self.id} "
            f"user_id={self.user_id} "
            f"approval_status={self.approval_status!r}>"
        )


class TutorSubject(db.Model):
    """Association between a tutor profile and a subject."""

    __tablename__ = "tutor_subjects"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    tutor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("tutor_profiles.id"),
        nullable=False,
    )

    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id"),
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    tutor_profile = db.relationship(
        "TutorProfile",
        back_populates="subject_links",
    )

    subject = db.relationship(
        "Subject",
    )

    __table_args__ = (
        db.UniqueConstraint(
            "tutor_profile_id",
            "subject_id",
            name="uq_tutor_profile_subject",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<TutorSubject "
            f"tutor_profile_id={self.tutor_profile_id} "
            f"subject_id={self.subject_id}>"
        )



class TutorAvailability(db.Model):
    """Recurring weekly availability block for a tutor."""

    __tablename__ = "tutor_availability"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    tutor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("tutor_profiles.id"),
        nullable=False,
    )

    weekday = db.Column(
        db.Integer,
        nullable=False,
    )

    start_time = db.Column(
        db.Time,
        nullable=False,
    )

    end_time = db.Column(
        db.Time,
        nullable=False,
    )

    timezone = db.Column(
        db.String(100),
        nullable=False,
        default="America/New_York",
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    tutor_profile = db.relationship(
        "TutorProfile",
        back_populates="availability_blocks",
    )

    def __repr__(self) -> str:
        return (
            f"<TutorAvailability "
            f"tutor_profile_id={self.tutor_profile_id} "
            f"weekday={self.weekday} "
            f"{self.start_time}-{self.end_time}>"
        )


class TutorAvailabilityException(db.Model):
    """One-time unavailable block for a tutor."""

    __tablename__ = "tutor_availability_exceptions"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    tutor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("tutor_profiles.id"),
        nullable=False,
    )

    start_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    end_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    reason = db.Column(
        db.String(100),
        nullable=False,
        default="Unavailable",
    )

    notes = db.Column(
        db.Text,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    tutor_profile = db.relationship(
        "TutorProfile",
        back_populates="availability_exceptions",
    )

    def __repr__(self) -> str:
        return (
            f"<TutorAvailabilityException "
            f"tutor_profile_id={self.tutor_profile_id} "
            f"{self.start_at}-{self.end_at}>"
        )


class TutoringRequest(db.Model):
    """A parent-submitted request for tutoring."""

    __tablename__ = "tutoring_requests"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False,
    )

    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id"),
        nullable=False,
    )

    preferred_start = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    preferred_end = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    duration_minutes = db.Column(
        db.Integer,
        nullable=False,
        default=60,
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="new",
    )

    notes = db.Column(
        db.Text,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    student = db.relationship(
        "Student",
        back_populates="tutoring_requests",
    )

    subject = db.relationship(
        "Subject",
        back_populates="tutoring_requests",
    )

    assigned_tutor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("tutor_profiles.id"),
        nullable=True,
    )

    assigned_tutor_profile = db.relationship(
        "TutorProfile",
    )

    sessions = db.relationship(
        "TutoringSession",
        back_populates="tutoring_request",
    )

    def __repr__(self) -> str:
        return (
            f"<TutoringRequest id={self.id} "
            f"student_id={self.student_id} "
            f"subject_id={self.subject_id} "
            f"status={self.status!r}>"
        )


class TutoringSession(db.Model):
    """A confirmed tutoring session scheduled from a tutoring request."""

    __tablename__ = "tutoring_sessions"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    student_id = db.Column(
        db.Integer,
        db.ForeignKey("students.id"),
        nullable=False,
    )

    tutor_profile_id = db.Column(
        db.Integer,
        db.ForeignKey("tutor_profiles.id"),
        nullable=False,
    )

    subject_id = db.Column(
        db.Integer,
        db.ForeignKey("subjects.id"),
        nullable=False,
    )

    request_id = db.Column(
        db.Integer,
        db.ForeignKey("tutoring_requests.id"),
        nullable=True,
    )

    start_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    end_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="scheduled",
    )

    meeting_url = db.Column(
        db.String(500),
        nullable=True,
    )

    google_event_id = db.Column(
        db.String(255),
        nullable=True,
    )

    calendar_sync_status = db.Column(
        db.String(30),
        nullable=False,
        default="not_synced",
    )

    calendar_sync_error = db.Column(
        db.Text,
        nullable=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    student = db.relationship(
        "Student",
        back_populates="sessions",
    )

    tutor_profile = db.relationship(
        "TutorProfile",
        back_populates="sessions",
    )

    subject = db.relationship(
        "Subject",
        back_populates="sessions",
    )

    tutoring_request = db.relationship(
        "TutoringRequest",
        back_populates="sessions",
    )

    def __repr__(self) -> str:
        return (
            f"<TutoringSession id={self.id} "
            f"student_id={self.student_id} "
            f"tutor_profile_id={self.tutor_profile_id} "
            f"start_at={self.start_at}>"
        )

    