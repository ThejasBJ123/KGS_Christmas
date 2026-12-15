import json
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from .auth_utils import get_authenticated_employee
from .constants import EVENT_STATUS_LABELS
from .event_helpers import (
    build_employee_secret_santa_payload,
    get_current_event,
    get_spinner_availability,
)
from .models import Assignment, EventParticipant, Wishlist


@ensure_csrf_cookie
@require_GET
def employee_dashboard_view(request):
    employee = get_authenticated_employee(request)
    if not employee:
        return redirect("/login")

    event = get_current_event()
    participation = (
        EventParticipant.objects.filter(event=event, employee=employee).first()
        if event
        else None
    )
    secret_santa_payload = build_employee_secret_santa_payload(employee.id, event)
    status_label = (
        EVENT_STATUS_LABELS.get(event.status, event.status)
        if event
        else "No Active Event"
    )

    return render(
        request,
        "employee/dashboard.html",
        {
            "employee": employee,
            "event": event,
            "status_label": status_label,
            "participation_status": participation.participation_status
            if participation
            else "NOT_ENROLLED",
            "secret_santa_json": json.dumps(secret_santa_payload),
        },
    )


@require_http_methods(["GET", "POST"])
def api_employee_secret_santa(request):
    employee = get_authenticated_employee(request)
    if not employee:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    event = get_current_event()
    if request.method == "GET":
        return JsonResponse(build_employee_secret_santa_payload(employee.id, event))

    if not event:
        return JsonResponse({"error": "No active event found."}, status=404)

    availability = get_spinner_availability(event)
    if not availability["unlocked"]:
        return JsonResponse(
            {
                "error": availability["message"],
                "reason": availability["reason"],
                "unlockAt": availability["unlockAt"],
            },
            status=403,
        )

    assignment = (
        Assignment.objects.filter(
            event=event,
            assignment_version=event.active_assignment_version,
            giver=employee,
            is_finalized=True,
        )
        .select_related("recipient")
        .first()
    )

    if not assignment:
        return JsonResponse({"error": "Assignment not found."}, status=404)

    if assignment.recipient_id == employee.id:
        return JsonResponse(
            {"error": "Invalid self-assignment detected. Contact admin."}, status=500
        )

    already_spun = assignment.revealed_at is not None
    if not already_spun:
        assignment.revealed_at = timezone.now()
        assignment.save(update_fields=["revealed_at", "updated_at"])

    rec_wishlist = Wishlist.objects.filter(
        event=event, employee=assignment.recipient
    ).first()

    return JsonResponse(
        {
            "ok": True,
            "alreadySpun": already_spun,
            "revealedAt": assignment.revealed_at.isoformat(),
            "targetName": assignment.recipient.full_name,
            "recipient": {
                "fullName": assignment.recipient.full_name,
                "batch": (assignment.recipient.batch or assignment.recipient.department)
                if event.show_recipient_department
                else None,
                "gender": assignment.recipient.gender or "",
                "department": assignment.recipient.department
                if event.show_recipient_department
                else None,
                "giftPreferences": rec_wishlist.gift_preferences
                if rec_wishlist
                else "",
                "notes": rec_wishlist.notes if rec_wishlist else "",
            },
        }
    )


@require_http_methods(["GET", "PATCH"])
def api_employee_profile(request):
    employee = get_authenticated_employee(request)
    if not employee:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    if request.method == "GET":
        event = get_current_event()
        participation = (
            EventParticipant.objects.filter(event=event, employee=employee).first()
            if event
            else None
        )
        return JsonResponse(
            {
                "employee": {
                    "id": employee.id,
                    "employeeCode": employee.employee_code,
                    "fullName": employee.full_name,
                    "email": employee.email,
                    "phone": employee.phone,
                    "department": employee.department,
                    "designation": employee.designation,
                },
                "participationStatus": participation.participation_status
                if participation
                else "NOT_ENROLLED",
            }
        )

    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    full_name = str(data.get("fullName", employee.full_name)).strip()
    if len(full_name) < 2:
        return JsonResponse({"error": "Full name is required."}, status=400)

    employee.full_name = full_name
    employee.phone = str(data.get("phone", employee.phone)).strip()
    employee.department = str(data.get("department", employee.department)).strip()
    employee.designation = str(data.get("designation", employee.designation)).strip()
    employee.save()
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "PUT"])
def api_employee_wishlist(request):
    employee = get_authenticated_employee(request)
    if not employee:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    event = get_current_event()
    if not event:
        return JsonResponse({"wishlist": {"giftPreferences": "", "notes": ""}})

    if request.method == "GET":
        wish = Wishlist.objects.filter(event=event, employee=employee).first()
        return JsonResponse(
            {
                "wishlist": {
                    "giftPreferences": wish.gift_preferences if wish else "",
                    "notes": wish.notes if wish else "",
                }
            }
        )

    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    wish, _ = Wishlist.objects.update_or_create(
        event=event,
        employee=employee,
        defaults={
            "gift_preferences": str(data.get("giftPreferences", "")).strip(),
            "notes": str(data.get("notes", "")).strip(),
        },
    )
    return JsonResponse(
        {
            "ok": True,
            "wishlist": {
                "giftPreferences": wish.gift_preferences,
                "notes": wish.notes,
            },
        }
    )
