"""Shared helpers for current event lookup, spinner gate, and employee payload."""
from typing import Optional
from django.utils import timezone
from .models import Assignment, Event, EventParticipant, Wishlist


def get_current_event() -> Optional[Event]:
    current = Event.objects.filter(is_current=True).order_by(
        "-event_year", "-created_at"
    ).first()
    if current:
        return current
    return Event.objects.order_by("-event_year", "-created_at").first()


def get_eligible_participants(event_id: int):
    return (
        EventParticipant.objects.filter(
            event_id=event_id,
            participation_status__in=["CONFIRMED", "REGISTERED"],
            employee__is_active=True,
            employee__is_approved=True,
            employee__is_registered=True,
            employee__email_verified_at__isnull=False,
        )
        .select_related("employee")
        .order_by("employee__full_name")
    )


def get_spinner_availability(event: Event) -> dict:
    unlock_iso = (
        event.spinner_unlock_at.isoformat() if event.spinner_unlock_at else None
    )
    if event.status not in ("FINALIZED", "COMPLETED"):
        return {
            "unlocked": False,
            "reason": "NOT_FINALIZED",
            "unlockAt": unlock_iso,
            "message": "The event admin is finalizing Secret Santa partners. Your spinner will activate once ready.",
        }

    if event.spinner_mode == "LOCKED":
        return {
            "unlocked": False,
            "reason": "ADMIN_LOCKED",
            "unlockAt": unlock_iso,
            "message": "The Secret Santa spinner is currently paused by the event admin. Please check back shortly.",
        }

    if (
        event.spinner_mode == "SCHEDULED"
        and event.spinner_unlock_at
        and timezone.now() < event.spinner_unlock_at
    ):
        return {
            "unlocked": False,
            "reason": "COUNTDOWN",
            "unlockAt": unlock_iso,
            "message": "Your Secret Santa Spin will unlock automatically when the countdown reaches zero!",
        }

    return {
        "unlocked": True,
        "reason": "ACTIVE",
        "unlockAt": unlock_iso,
        "message": "The Secret Santa Spinner is active! Spin the wheel to reveal your partner.",
    }


def build_employee_secret_santa_payload(
    employee_id: int, event: Optional[Event]
) -> dict:
    if not event:
        return {
            "finalized": False,
            "assigned": False,
            "hasSpun": False,
            "revealedAt": None,
            "spinner": {
                "unlocked": False,
                "reason": "NOT_FINALIZED",
                "unlockAt": None,
                "message": "No active Secret Santa event found.",
            },
            "wheelNames": [],
            "message": "No active Secret Santa event found.",
        }

    spinner = get_spinner_availability(event)
    finalized = event.status in ("FINALIZED", "COMPLETED")
    eligible = list(get_eligible_participants(event.id))
    wheel_names = [
        p.employee.full_name for p in eligible if p.employee_id != employee_id
    ]

    if not finalized:
        return {
            "finalized": False,
            "assigned": False,
            "hasSpun": False,
            "revealedAt": None,
            "spinner": spinner,
            "wheelNames": wheel_names,
            "message": spinner["message"],
        }

    assignment = (
        Assignment.objects.filter(
            event_id=event.id,
            assignment_version=event.active_assignment_version,
            giver_id=employee_id,
            is_finalized=True,
        )
        .select_related("recipient")
        .first()
    )

    if not assignment or assignment.recipient_id == employee_id:
        return {
            "finalized": True,
            "assigned": False,
            "hasSpun": False,
            "revealedAt": None,
            "spinner": spinner,
            "wheelNames": wheel_names,
            "message": "You are not included in this event's finalized draw. Please contact the event coordinator.",
        }

    if assignment.recipient.full_name not in wheel_names:
        wheel_names.append(assignment.recipient.full_name)

    if not assignment.revealed_at:
        return {
            "finalized": True,
            "assigned": True,
            "hasSpun": False,
            "revealedAt": None,
            "spinner": spinner,
            "wheelNames": wheel_names,
            "message": spinner["message"],
        }

    rec_wishlist = Wishlist.objects.filter(
        event_id=event.id, employee_id=assignment.recipient_id
    ).first()

    return {
        "finalized": True,
        "assigned": True,
        "hasSpun": True,
        "revealedAt": assignment.revealed_at.isoformat(),
        "spinner": spinner,
        "wheelNames": wheel_names,
        "recipient": {
            "fullName": assignment.recipient.full_name,
            "batch": (assignment.recipient.batch or assignment.recipient.department)
            if event.show_recipient_department
            else None,
            "gender": assignment.recipient.gender or "",
            "department": assignment.recipient.department
            if event.show_recipient_department
            else None,
            "giftPreferences": rec_wishlist.gift_preferences if rec_wishlist else "",
            "notes": rec_wishlist.notes if rec_wishlist else "",
        },
    }
