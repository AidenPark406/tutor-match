from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from flask import current_app
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.models import TutoringSession


def get_google_token_path() -> Path:
    return Path(current_app.config["GOOGLE_TOKEN_FILE"])


def get_google_scopes() -> list[str]:
    return current_app.config["GOOGLE_CALENDAR_SCOPES"]


def load_google_credentials() -> Credentials | None:
    token_path = get_google_token_path()

    if not token_path.exists():
        return None

    credentials = Credentials.from_authorized_user_file(
        str(token_path),
        get_google_scopes(),
    )

    if credentials.expired and credentials.refresh_token:
        credentials.refresh(GoogleAuthRequest())
        token_path.write_text(
            credentials.to_json(),
            encoding="utf-8",
        )

    if not credentials.valid:
        return None

    return credentials


def get_calendar_service():
    credentials = load_google_credentials()

    if credentials is None:
        return None

    return build(
        "calendar",
        "v3",
        credentials=credentials,
    )


def build_session_event_body(session: TutoringSession) -> dict:
    student = session.student
    tutor = session.tutor_profile.user
    subject = session.subject

    summary = f"Tutoring: {subject.name} with {student.full_name}"

    description_parts = [
        f"Student: {student.full_name}",
        f"Tutor: {tutor.full_name}",
        f"Subject: {subject.name}",
    ]

    if session.tutoring_request and session.tutoring_request.notes:
        description_parts.append("")
        description_parts.append("Request notes:")
        description_parts.append(session.tutoring_request.notes)

    attendees = []

    if tutor.email:
        attendees.append(
            {
                "email": tutor.email,
                "displayName": tutor.full_name,
            }
        )

    for guardian_link in student.guardian_links:
        guardian = guardian_link.guardian

        if guardian.email:
            attendees.append(
                {
                    "email": guardian.email,
                    "displayName": guardian.full_name,
                }
            )

    # Remove duplicate attendee emails while preserving order.
    seen_emails = set()
    unique_attendees = []

    for attendee in attendees:
        email = attendee["email"].lower()

        if email in seen_emails:
            continue

        seen_emails.add(email)
        unique_attendees.append(attendee)

    event_body = {
        "summary": summary,
        "description": "\n".join(description_parts),
        "start": {
            "dateTime": session.start_at.isoformat(),
            "timeZone": student.timezone or "America/New_York",
        },
        "end": {
            "dateTime": session.end_at.isoformat(),
            "timeZone": student.timezone or "America/New_York",
        },
        "attendees": unique_attendees,
        "conferenceData": {
            "createRequest": {
                "requestId": f"tutorconnect-{session.id}-{uuid4()}",
                "conferenceSolutionKey": {
                    "type": "hangoutsMeet",
                },
            },
        },
    }

    return event_body


def create_calendar_event_for_session(session: TutoringSession) -> dict:
    if session.google_event_id:
        raise RuntimeError(
            "This session already has a Google Calendar event ID. "
            "Use an update/sync route instead of creating a duplicate event."
        )

    service = get_calendar_service()

    if service is None:
        raise RuntimeError(
            "Google Calendar is not connected. Connect Google from the admin dashboard first."
        )

    event_body = build_session_event_body(session)

    created_event = (
        service.events()
        .insert(
            calendarId="primary",
            body=event_body,
            conferenceDataVersion=1,
            sendUpdates="all",
        )
        .execute()
    )

    return created_event

def update_calendar_event_for_session(session: TutoringSession) -> dict:
    if not session.google_event_id:
        raise RuntimeError(
            "This session does not have a Google Calendar event ID yet."
        )

    service = get_calendar_service()

    if service is None:
        raise RuntimeError(
            "Google Calendar is not connected. Connect Google from the admin dashboard first."
        )

    event_body = build_session_event_body(session)

    updated_event = (
        service.events()
        .update(
            calendarId="primary",
            eventId=session.google_event_id,
            body=event_body,
            conferenceDataVersion=1,
            sendUpdates="all",
        )
        .execute()
    )

    return updated_event

def cancel_calendar_event_for_session(session: TutoringSession) -> None:
    if not session.google_event_id:
        raise RuntimeError(
            "This session does not have a Google Calendar event ID."
        )

    service = get_calendar_service()

    if service is None:
        raise RuntimeError(
            "Google Calendar is not connected. Connect Google from the admin dashboard first."
        )

    (
        service.events()
        .delete(
            calendarId="primary",
            eventId=session.google_event_id,
            sendUpdates="all",
        )
        .execute()
    )