import json
import math
from datetime import datetime
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, Max, Min, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .assignment_engine import (
    AssignmentPair,
    compute_partner_edit,
    generate_derangement,
    validate_assignments,
)
from .auth_utils import get_authenticated_admin
from .constants import EVENT_STATUSES, PARTICIPATION_STATUSES, SPINNER_MODES
from .csv_utils import parse_employee_csv, to_csv
from .event_helpers import get_current_event, get_eligible_participants
from .mailer import build_reveal_email, send_app_email
from .models import (
    Assignment,
    AssignmentHistory,
    EmailLog,
    Employee,
    Event,
    EventParticipant,
    Wishlist,
)


def _parse_json(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None


def _parse_iso_dt(value: str) -> datetime:
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _serialize_event(ev: Event) -> dict:
    return {
        "id": ev.id,
        "eventName": ev.event_name,
        "eventYear": ev.event_year,
        "registrationOpenAt": ev.registration_open_at.isoformat(),
        "registrationCloseAt": ev.registration_close_at.isoformat(),
        "celebrationAt": ev.celebration_at.isoformat(),
        "venue": ev.venue,
        "instructions": ev.instructions,
        "budgetGuidance": ev.budget_guidance,
        "coordinatorContact": ev.coordinator_contact,
        "showRecipientDepartment": ev.show_recipient_department,
        "status": ev.status,
        "spinnerMode": ev.spinner_mode,
        "spinnerUnlockAt": ev.spinner_unlock_at.isoformat()
        if ev.spinner_unlock_at
        else None,
        "activeAssignmentVersion": ev.active_assignment_version,
        "isCurrent": ev.is_current,
        "finalizedAt": ev.finalized_at.isoformat() if ev.finalized_at else None,
    }


@ensure_csrf_cookie
@require_GET
def admin_portal_view(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return redirect("/admin/login")
    return render(
        request,
        "admin_portal/portal.html",
        {"admin_name": admin.name, "admin_email": admin.email},
    )


@require_GET
def api_admin_dashboard(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    event_id = request.GET.get("eventId")
    event = (
        Event.objects.filter(id=event_id).first() if event_id else get_current_event()
    )

    total_eligible = Employee.objects.filter(is_active=True, is_approved=True).count()
    registered_count = Employee.objects.filter(
        is_active=True, is_approved=True, is_registered=True
    ).count()
    pending_count = (
        Employee.objects.filter(is_active=True, is_approved=True)
        .filter(Q(is_registered=False) | Q(email_verified_at__isnull=True))
        .count()
    )

    if not event:
        return JsonResponse(
            {
                "event": None,
                "stats": {
                    "totalEligibleEmployees": total_eligible,
                    "registeredParticipants": registered_count,
                    "pendingRegistrations": pending_count,
                    "confirmedParticipants": 0,
                    "assignmentCount": 0,
                    "emailsSent": 0,
                    "emailsPending": 0,
                    "emailsFailed": 0,
                },
            }
        )

    confirmed = get_eligible_participants(event.id).count()
    assignment_count = Assignment.objects.filter(
        event=event, assignment_version=event.active_assignment_version
    ).count()
    emails_sent = EmailLog.objects.filter(
        event=event, email_type="REVEAL", delivery_status="SENT"
    ).count()
    emails_pending = EmailLog.objects.filter(
        event=event, email_type="REVEAL", delivery_status="PENDING"
    ).count()
    emails_failed = EmailLog.objects.filter(
        event=event, email_type="REVEAL", delivery_status="FAILED"
    ).count()

    return JsonResponse(
        {
            "event": _serialize_event(event),
            "stats": {
                "totalEligibleEmployees": total_eligible,
                "registeredParticipants": registered_count,
                "pendingRegistrations": pending_count,
                "confirmedParticipants": confirmed,
                "assignmentCount": assignment_count,
                "emailsSent": emails_sent,
                "emailsPending": emails_pending,
                "emailsFailed": emails_failed,
            },
        }
    )


@require_http_methods(["GET", "POST"])
def api_admin_employees(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    if request.method == "GET":
        q = (request.GET.get("q") or "").strip()
        department = (request.GET.get("department") or "").strip()
        status_filter = (request.GET.get("status") or "").strip()
        page = max(1, int(request.GET.get("page") or 1))
        page_size = min(100, max(5, int(request.GET.get("pageSize") or 20)))

        qs = Employee.objects.all().order_by("employee_code")
        if q:
            qs = qs.filter(
                Q(full_name__icontains=q)
                | Q(employee_code__icontains=q)
                | Q(email__icontains=q)
                | Q(phone__icontains=q)
                | Q(batch__icontains=q)
            )
        if department and department != "ALL":
            qs = qs.filter(Q(department=department) | Q(batch=department))
        if status_filter == "registered":
            qs = qs.filter(is_registered=True, email_verified_at__isnull=False)
        elif status_filter == "pending":
            qs = qs.filter(Q(is_registered=False) | Q(email_verified_at__isnull=True))
        elif status_filter == "inactive":
            qs = qs.filter(is_active=False)

        total = qs.count()
        total_pages = max(1, math.ceil(total / page_size))
        rows = list(qs[(page - 1) * page_size : page * page_size])

        current_event = get_current_event()
        part_map = {}
        pair_map = {}
        prev_pair_map = {}
        prev_version = None
        if current_event:
            emp_ids = [e.id for e in rows]
            for p in EventParticipant.objects.filter(
                event=current_event, employee_id__in=emp_ids
            ):
                part_map[p.employee_id] = p
            for a in Assignment.objects.filter(
                event=current_event,
                assignment_version=current_event.active_assignment_version,
                giver_id__in=emp_ids,
            ).select_related("recipient"):
                pair_map[a.giver_id] = a

            prev_version = (
                Assignment.objects.filter(
                    event=current_event,
                    assignment_version__lt=current_event.active_assignment_version,
                )
                .order_by("-assignment_version")
                .values_list("assignment_version", flat=True)
                .first()
            )
            if prev_version:
                for a in Assignment.objects.filter(
                    event=current_event,
                    assignment_version=prev_version,
                    giver_id__in=emp_ids,
                ).select_related("recipient"):
                    prev_pair_map[a.giver_id] = a

        result = []
        for emp in rows:
            part = part_map.get(emp.id)
            pair = pair_map.get(emp.id)
            prev_pair = prev_pair_map.get(emp.id)
            result.append(
                {
                    "id": emp.id,
                    "employeeCode": emp.employee_code,
                    "fullName": emp.full_name,
                    "email": emp.email or "",
                    "phone": emp.phone,
                    "batch": emp.batch or emp.department,
                    "gender": emp.gender,
                    "department": emp.department,
                    "designation": emp.designation,
                    "isApproved": emp.is_approved,
                    "isRegistered": emp.is_registered,
                    "isActive": emp.is_active,
                    "emailVerifiedAt": emp.email_verified_at.isoformat()
                    if emp.email_verified_at
                    else None,
                    "participationStatus": part.participation_status
                    if part
                    else "NOT_ENROLLED",
                    "drawNumber": part.draw_number if part else None,
                    "secretPartner": {
                        "id": pair.recipient.id,
                        "employeeCode": pair.recipient.employee_code,
                        "fullName": pair.recipient.full_name,
                        "batch": pair.recipient.batch or pair.recipient.department,
                        "gender": pair.recipient.gender,
                        "department": pair.recipient.department,
                        "isFinalized": pair.is_finalized,
                        "revealedAt": pair.revealed_at.isoformat()
                        if pair.revealed_at
                        else None,
                    }
                    if pair
                    else None,
                    "beforeSecretPartner": {
                        "id": prev_pair.recipient.id,
                        "employeeCode": prev_pair.recipient.employee_code,
                        "fullName": prev_pair.recipient.full_name,
                        "batch": prev_pair.recipient.batch or prev_pair.recipient.department,
                        "version": prev_version,
                    }
                    if prev_pair
                    else None,
                }
            )

        return JsonResponse(
            {
                "total": total,
                "page": page,
                "pageSize": page_size,
                "totalPages": total_pages,
                "employees": result,
            }
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    emp_code = str(data.get("employeeCode", "")).strip().upper()
    full_name = str(data.get("fullName", "")).strip()
    raw_email = str(data.get("email") or "").strip().lower()
    email = raw_email if raw_email else None
    phone = str(data.get("phone", "")).strip()
    batch = str(data.get("batch", "")).strip()
    gender = str(data.get("gender", "")).strip()
    department = str(data.get("department", "")).strip() or batch or "General"
    designation = str(data.get("designation", "Employee")).strip() or "Employee"

    if len(emp_code) < 2 or len(full_name) < 2:
        return JsonResponse(
            {"error": "Valid Employee ID and Full Name are required."}, status=400
        )
    if email:
        try:
            validate_email(email)
        except ValidationError:
            return JsonResponse({"error": "Valid email is required."}, status=400)
    elif not phone:
        return JsonResponse(
            {"error": "Phone number or email is required."}, status=400
        )

    dup_q = Q(employee_code=emp_code)
    if email:
        dup_q |= Q(email=email)
    if Employee.objects.filter(dup_q).exists():
        return JsonResponse(
            {"error": "An employee with this Employee ID or Email already exists."},
            status=409,
        )

    emp = Employee.objects.create(
        employee_code=emp_code,
        full_name=full_name,
        email=email,
        phone=phone,
        batch=batch,
        gender=gender,
        department=department,
        designation=designation,
        is_approved=bool(data.get("isApproved", True)),
        is_active=bool(data.get("isActive", True)),
        is_registered=False,
    )
    if data.get("enrollInCurrentEvent"):
        current_event = get_current_event()
        if current_event:
            EventParticipant.objects.create(
                event=current_event, employee=emp, participation_status="REGISTERED"
            )

    return JsonResponse({"ok": True, "employee": {"id": emp.id}}, status=201)


@require_http_methods(["PATCH", "DELETE"])
def api_admin_employee_detail(request, emp_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    emp = Employee.objects.filter(id=emp_id).first()
    if not emp:
        return JsonResponse({"error": "Employee not found."}, status=404)

    current_event = get_current_event()

    if request.method == "DELETE":
        if current_event and current_event.status in ("FINALIZED", "COMPLETED"):
            has_pair = Assignment.objects.filter(
                event=current_event,
                assignment_version=current_event.active_assignment_version,
            ).filter(Q(giver=emp) | Q(recipient=emp)).exists()
            if has_pair:
                return JsonResponse(
                    {
                        "error": "Cannot delete an employee who is part of a finalized draw. Reassign or run Spin Again after removing them from the event."
                    },
                    status=400,
                )
        emp.delete()
        return JsonResponse({"ok": True, "message": "Employee deleted."})

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    part_status = data.get("participationStatus")
    if (
        (part_status == "WITHDRAWN" or data.get("isActive") is False)
        and current_event
        and current_event.status in ("FINALIZED", "COMPLETED")
    ):
        has_pair = Assignment.objects.filter(
            event=current_event,
            assignment_version=current_event.active_assignment_version,
        ).filter(Q(giver=emp) | Q(recipient=emp)).exists()
        if has_pair:
            return JsonResponse(
                {
                    "error": "This participant is part of a finalized draw. Reassign partners before deactivating or withdrawing them."
                },
                status=400,
            )

    if "fullName" in data:
        emp.full_name = str(data["fullName"]).strip()
    if "email" in data:
        raw_em = str(data["email"] or "").strip().lower()
        if raw_em:
            try:
                validate_email(raw_em)
            except ValidationError:
                return JsonResponse({"error": "Please enter a valid email address."}, status=400)
            if Employee.objects.filter(email__iexact=raw_em).exclude(id=emp.id).exists():
                return JsonResponse(
                    {"error": "Another employee already uses this email address."},
                    status=409,
                )
        emp.email = raw_em if raw_em else None
    if "phone" in data:
        emp.phone = str(data["phone"]).strip()
    if "batch" in data:
        emp.batch = str(data["batch"]).strip()
    if "gender" in data:
        emp.gender = str(data["gender"]).strip()
    if "department" in data:
        emp.department = str(data["department"]).strip()
    if "designation" in data:
        emp.designation = str(data["designation"]).strip()
    if "isApproved" in data:
        emp.is_approved = bool(data["isApproved"])
    if "isActive" in data:
        emp.is_active = bool(data["isActive"])
    emp.save()

    if part_status in PARTICIPATION_STATUSES and current_event:
        EventParticipant.objects.update_or_create(
            event=current_event,
            employee=emp,
            defaults={"participation_status": part_status},
        )

    return JsonResponse({"ok": True})


@require_POST
def api_admin_employees_clear_all(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    with transaction.atomic():
        Assignment.objects.all().delete()
        AssignmentHistory.objects.all().delete()
        EmailLog.objects.all().delete()
        Wishlist.objects.all().delete()
        EventParticipant.objects.all().delete()
        deleted_count, _ = Employee.objects.all().delete()
        Event.objects.all().update(
            status="REGISTRATION_OPEN",
            active_assignment_version=0,
            finalized_at=None,
            finalized_by=None,
            spinner_mode="SCHEDULED",
        )

    return JsonResponse(
        {
            "ok": True,
            "deletedCount": deleted_count,
            "message": f"Cleared {deleted_count} employee(s) and reset the event to Registration Open.",
        }
    )


@require_POST
def api_admin_employees_import(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    data = _parse_json(request)
    if data is None or not isinstance(data.get("csvText"), str):
        return JsonResponse({"error": "csvText is required."}, status=400)

    rows, errors = parse_employee_csv(data["csvText"])
    if not rows:
        return JsonResponse(
            {"error": errors[0] if errors else "No valid rows found in CSV.", "errors": errors},
            status=400,
        )

    imported = 0
    skipped = 0
    for row in rows:
        if Employee.objects.filter(
            Q(employee_code=row["employee_code"]) | Q(email=row["email"])
        ).exists():
            skipped += 1
            continue
        Employee.objects.create(
            employee_code=row["employee_code"],
            full_name=row["full_name"],
            email=row["email"],
            phone=row["phone"],
            batch=row.get("batch", row["department"]),
            gender=row.get("gender", ""),
            department=row["department"],
            designation=row["designation"],
            is_approved=True,
            is_active=True,
            is_registered=False,
        )
        imported += 1

    return JsonResponse(
        {"ok": True, "imported": imported, "skipped": skipped, "errors": errors}
    )


@require_GET
def api_admin_employees_export(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    event = get_current_event()
    employees = Employee.objects.all().order_by("employee_code")
    part_map = (
        {p.employee_id: p for p in EventParticipant.objects.filter(event=event)}
        if event
        else {}
    )
    wish_map = (
        {w.employee_id: w for w in Wishlist.objects.filter(event=event)} if event else {}
    )

    headers = [
        "Employee ID",
        "Full Name",
        "Company Email",
        "Phone",
        "Batch",
        "Gender",
        "Department",
        "Designation",
        "Approved",
        "Registered",
        "Email Verified",
        "Active",
        "Participation Status",
        "Gift Preferences",
    ]
    rows = []
    for emp in employees:
        part = part_map.get(emp.id)
        wish = wish_map.get(emp.id)
        rows.append(
            [
                emp.employee_code,
                emp.full_name,
                emp.email or "",
                emp.phone,
                emp.batch or emp.department,
                emp.gender or "",
                emp.department,
                emp.designation,
                "Yes" if emp.is_approved else "No",
                "Yes" if emp.is_registered else "No",
                "Yes" if emp.email_verified_at else "No",
                "Active" if emp.is_active else "Inactive",
                part.participation_status if part else "NOT_ENROLLED",
                wish.gift_preferences if wish else "",
            ]
        )

    csv_content = to_csv(headers, rows)
    resp = HttpResponse(csv_content, content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = (
        'attachment; filename="kgs-secret-santa-participants.csv"'
    )
    return resp


@require_GET
def api_admin_reports_export(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    event = get_current_event()
    employees = Employee.objects.all().order_by("employee_code")

    part_map = {}
    wish_map = {}
    mail_map = {}
    pair_map = {}
    if event:
        part_map = {
            p.employee_id: p for p in EventParticipant.objects.filter(event=event)
        }
        wish_map = {w.employee_id: w for w in Wishlist.objects.filter(event=event)}
        for m in EmailLog.objects.filter(event=event, email_type="REVEAL").order_by(
            "updated_at"
        ):
            mail_map[m.employee_id] = m
        for a in Assignment.objects.filter(
            event=event, assignment_version=event.active_assignment_version
        ).select_related("recipient"):
            pair_map[a.giver_id] = a

    headers = [
        "Employee ID",
        "Employee Name",
        "Phone",
        "Email",
        "Batch / Department",
        "Gender",
        "Account Status",
        "Participation Status",
        "Draw #",
        "Secret Partner ID",
        "Secret Partner Name",
        "Secret Partner Batch",
        "Assignment State",
        "Spin / Revealed At",
        "Reveal Email Status",
        "Wishlist Preferences",
    ]

    rows = []
    for emp in employees:
        part = part_map.get(emp.id)
        wish = wish_map.get(emp.id)
        mail = mail_map.get(emp.id)
        pair = pair_map.get(emp.id)
        acct_status = (
            ("Verified" if emp.email_verified_at else "Pending Verification")
            if emp.is_active
            else "Inactive"
        )
        rows.append(
            [
                emp.employee_code,
                emp.full_name,
                emp.phone,
                emp.email or "",
                emp.batch or emp.department,
                emp.gender or "",
                acct_status,
                part.participation_status if part else "NOT_ENROLLED",
                part.draw_number if part and part.draw_number else "",
                pair.recipient.employee_code if pair else "",
                pair.recipient.full_name if pair else "Not Assigned",
                (pair.recipient.batch or pair.recipient.department) if pair else "",
                ("Finalized" if pair.is_finalized else "Draft") if pair else "Unassigned",
                pair.revealed_at.isoformat() if pair and pair.revealed_at else "Not Spun",
                mail.delivery_status if mail else "NOT_SENT",
                wish.gift_preferences if wish else "",
            ]
        )

    csv_content = to_csv(headers, rows)
    resp = HttpResponse(csv_content, content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = (
        'attachment; filename="kgs-secret-santa-full-report.csv"'
    )
    return resp


@require_http_methods(["GET", "POST"])
def api_admin_events(request):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    if request.method == "GET":
        events = [_serialize_event(ev) for ev in Event.objects.all()]
        return JsonResponse({"events": events})

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    is_current = bool(data.get("isCurrent", True))
    with transaction.atomic():
        if is_current:
            Event.objects.filter(is_current=True).update(is_current=False)
        ev = Event.objects.create(
            event_name=str(data["eventName"]).strip(),
            event_year=int(data["eventYear"]),
            registration_open_at=_parse_iso_dt(data["registrationOpenAt"]),
            registration_close_at=_parse_iso_dt(data["registrationCloseAt"]),
            celebration_at=_parse_iso_dt(data["celebrationAt"]),
            venue=str(data["venue"]).strip(),
            instructions=str(data.get("instructions", "")).strip(),
            budget_guidance=str(data.get("budgetGuidance", "")).strip(),
            coordinator_contact=str(data.get("coordinatorContact", "")).strip(),
            show_recipient_department=bool(data.get("showRecipientDepartment", True)),
            spinner_mode=data.get("spinnerMode", "SCHEDULED"),
            spinner_unlock_at=_parse_iso_dt(data["spinnerUnlockAt"])
            if data.get("spinnerUnlockAt")
            else None,
            is_current=is_current,
            status="DRAFT",
            created_by=admin,
        )
    return JsonResponse({"ok": True, "event": _serialize_event(ev)}, status=201)


@require_http_methods(["PATCH"])
def api_admin_event_detail(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    next_status = data.get("status")
    if (
        ev.status in ("FINALIZED", "COMPLETED")
        and next_status
        and next_status not in ("FINALIZED", "COMPLETED")
    ):
        return JsonResponse(
            {"error": "Finalized events cannot revert to draft or registration open states."},
            status=400,
        )

    spinner_mode = data.get("spinnerMode")
    if spinner_mode is not None and spinner_mode not in SPINNER_MODES:
        return JsonResponse({"error": "Invalid spinner mode."}, status=400)

    should_auto_finalize = False
    if (
        spinner_mode in ("ACTIVE_NOW", "SCHEDULED")
        and ev.status not in ("FINALIZED", "COMPLETED")
    ):
        if ev.status != "DRAW_GENERATED" or ev.active_assignment_version == 0:
            if spinner_mode == "ACTIVE_NOW":
                return JsonResponse(
                    {
                        "error": "Please go to '2. Employee Details' and click 'Auto-Assign Secret Partners' first before activating the spinner."
                    },
                    status=400,
                )
        else:
            participants = list(get_eligible_participants(ev.id))
            assignments = list(
                Assignment.objects.filter(
                    event=ev, assignment_version=ev.active_assignment_version
                )
            )
            validation = validate_assignments(
                [p.employee_id for p in participants],
                [AssignmentPair(a.giver_id, a.recipient_id) for a in assignments],
            )
            if not validation["valid"]:
                return JsonResponse(
                    {
                        "error": f"Cannot activate spinner because draft draw has validation issues: {'; '.join(validation['errors'])}"
                    },
                    status=400,
                )
            should_auto_finalize = True

    with transaction.atomic():
        if data.get("isCurrent"):
            Event.objects.filter(is_current=True).exclude(id=ev.id).update(
                is_current=False
            )

        if should_auto_finalize:
            Assignment.objects.filter(
                event=ev, assignment_version=ev.active_assignment_version
            ).update(is_finalized=True)
            AssignmentHistory.objects.create(
                event=ev,
                admin=admin,
                action_type="FINALIZE",
                assignment_version=ev.active_assignment_version,
                change_reason=f"Auto-finalized draw v{ev.active_assignment_version} when configuring spinner ({spinner_mode})",
            )
            ev.status = "FINALIZED"
            ev.finalized_at = timezone.now()
            ev.finalized_by = admin
        elif next_status in EVENT_STATUSES:
            ev.status = next_status

        if "eventName" in data:
            ev.event_name = str(data["eventName"]).strip()
        if "eventYear" in data:
            ev.event_year = int(data["eventYear"])
        if "registrationOpenAt" in data and data["registrationOpenAt"]:
            ev.registration_open_at = _parse_iso_dt(data["registrationOpenAt"])
        if "registrationCloseAt" in data and data["registrationCloseAt"]:
            ev.registration_close_at = _parse_iso_dt(data["registrationCloseAt"])
        if "celebrationAt" in data and data["celebrationAt"]:
            ev.celebration_at = _parse_iso_dt(data["celebrationAt"])
        if "venue" in data:
            ev.venue = str(data["venue"]).strip()
        if "instructions" in data:
            ev.instructions = str(data["instructions"]).strip()
        if "budgetGuidance" in data:
            ev.budget_guidance = str(data["budgetGuidance"]).strip()
        if "coordinatorContact" in data:
            ev.coordinator_contact = str(data["coordinatorContact"]).strip()
        if "showRecipientDepartment" in data:
            ev.show_recipient_department = bool(data["showRecipientDepartment"])
        if spinner_mode is not None:
            ev.spinner_mode = spinner_mode
        if "spinnerUnlockAt" in data:
            ev.spinner_unlock_at = (
                _parse_iso_dt(data["spinnerUnlockAt"])
                if data["spinnerUnlockAt"]
                else None
            )
        if "isCurrent" in data:
            ev.is_current = bool(data["isCurrent"])
        ev.save()

    return JsonResponse({"ok": True, "event": _serialize_event(ev)})


@require_POST
def api_admin_event_generate(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    data = _parse_json(request) or {}
    auto_close = bool(data.get("autoClose", False))

    if ev.status in ("FINALIZED", "COMPLETED"):
        return JsonResponse(
            {"error": "Assignments are finalized and locked. Normal regeneration is disabled."},
            status=400,
        )

    if not auto_close and ev.status not in ("REGISTRATION_CLOSED", "DRAW_GENERATED"):
        return JsonResponse(
            {"error": "Please close registration before generating Secret Santa partners."},
            status=400,
        )

    participants = list(get_eligible_participants(ev.id))
    if len(participants) < 2:
        return JsonResponse(
            {
                "error": "At least 2 confirmed, verified employees are required to run the Secret Santa draw."
            },
            status=400,
        )

    previous_pairs = [
        AssignmentPair(a.giver_id, a.recipient_id)
        for a in Assignment.objects.filter(is_finalized=True).exclude(event=ev)
    ]
    participant_ids = [p.employee_id for p in participants]
    draw_pairs, draw_numbers = generate_derangement(participant_ids, previous_pairs)
    max_existing = (
        Assignment.objects.filter(event=ev).aggregate(m=Max("assignment_version"))["m"]
        or 0
    )
    next_version = max(ev.active_assignment_version, max_existing) + 1
    is_regen = ev.active_assignment_version > 0

    with transaction.atomic():
        for pair in draw_pairs:
            Assignment.objects.create(
                event=ev,
                giver_id=pair.giver_id,
                recipient_id=pair.recipient_id,
                assignment_version=next_version,
                is_finalized=False,
            )
        for p in participants:
            p.draw_number = draw_numbers.get(p.employee_id)
            p.save(update_fields=["draw_number"])

        ev.active_assignment_version = next_version
        ev.status = "DRAW_GENERATED"
        ev.save(update_fields=["active_assignment_version", "status", "updated_at"])

        AssignmentHistory.objects.create(
            event=ev,
            admin=admin,
            action_type="REGENERATE" if is_regen else "GENERATE",
            assignment_version=next_version,
            change_reason=(
                f"Regenerated draft draw v{next_version} for {len(participants)} participants"
                if is_regen
                else f"Generated initial draft draw v{next_version} for {len(participants)} participants"
            ),
        )

    return JsonResponse(
        {
            "ok": True,
            "version": next_version,
            "participantCount": len(participants),
            "message": f"Draft assignments {'regenerated' if is_regen else 'generated'} (Version {next_version}).",
        }
    )


@require_POST
def api_admin_event_reset_spins(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    participants = list(get_eligible_participants(ev.id))
    if len(participants) < 2:
        return JsonResponse(
            {
                "error": "At least 2 confirmed, verified employees are required to assign Secret Partners."
            },
            status=400,
        )

    previous_pairs = (
        [
            AssignmentPair(a.giver_id, a.recipient_id)
            for a in Assignment.objects.filter(
                event=ev, assignment_version=ev.active_assignment_version
            )
        ]
        if ev.active_assignment_version > 0
        else []
    )
    participant_ids = [p.employee_id for p in participants]
    draw_pairs, draw_numbers = generate_derangement(participant_ids, previous_pairs)
    max_existing = (
        Assignment.objects.filter(event=ev).aggregate(m=Max("assignment_version"))["m"]
        or 0
    )
    next_version = max(ev.active_assignment_version, max_existing) + 1
    keep_finalized = ev.status in ("FINALIZED", "COMPLETED")

    with transaction.atomic():
        for pair in draw_pairs:
            Assignment.objects.create(
                event=ev,
                giver_id=pair.giver_id,
                recipient_id=pair.recipient_id,
                assignment_version=next_version,
                is_finalized=keep_finalized,
                revealed_at=None,
            )
        for p in participants:
            p.draw_number = draw_numbers.get(p.employee_id)
            p.save(update_fields=["draw_number"])

        ev.active_assignment_version = next_version
        if not keep_finalized:
            ev.status = "DRAW_GENERATED"
        ev.save()

        AssignmentHistory.objects.create(
            event=ev,
            admin=admin,
            action_type="REGENERATE",
            assignment_version=next_version,
            change_reason=f"Spin Again: assigned fresh non-repeating Secret Partners (v{next_version}) for {len(participants)} participants and reset spins",
        )

    return JsonResponse(
        {
            "ok": True,
            "version": next_version,
            "participantCount": len(participants),
            "message": f"Spin Again complete! New Secret Partner names assigned (v{next_version}, no repeats) and employee spins reset.",
        }
    )


@require_POST
def api_admin_event_assign_new(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev or ev.active_assignment_version == 0:
        return JsonResponse(
            {
                "error": "No active draw exists yet. Click 'Auto-Assign Secret Partners' first."
            },
            status=400,
        )

    existing_rows = list(
        Assignment.objects.filter(
            event=ev, assignment_version=ev.active_assignment_version
        )
    )
    if not existing_rows:
        return JsonResponse(
            {
                "error": "No active draw exists yet. Click 'Auto-Assign Secret Partners' first."
            },
            status=400,
        )

    participants = list(get_eligible_participants(ev.id))
    assigned_ids = {a.giver_id for a in existing_rows} | {
        a.recipient_id for a in existing_rows
    }
    unassigned = [p for p in participants if p.employee_id not in assigned_ids]

    if len(unassigned) < 2:
        return JsonResponse(
            {
                "error": (
                    "At least 2 newly registered (unassigned) employees are required to assign "
                    "Secret Partners among new joiners without changing existing locked partners."
                )
            },
            status=400,
        )

    new_ids = [p.employee_id for p in unassigned]
    draw_pairs, _ = generate_derangement(new_ids, [])
    keep_finalized = ev.status in ("FINALIZED", "COMPLETED")
    max_draw = max((p.draw_number or 0 for p in participants), default=0)

    with transaction.atomic():
        for pair in draw_pairs:
            Assignment.objects.create(
                event=ev,
                giver_id=pair.giver_id,
                recipient_id=pair.recipient_id,
                assignment_version=ev.active_assignment_version,
                is_finalized=keep_finalized,
                revealed_at=None,
            )
        for idx, part in enumerate(unassigned, start=1):
            part.draw_number = max_draw + idx
            part.save(update_fields=["draw_number"])

        AssignmentHistory.objects.create(
            event=ev,
            admin=admin,
            action_type="ASSIGN_NEW_ONLY",
            assignment_version=ev.active_assignment_version,
            change_reason=(
                f"Assigned Secret Partners among {len(unassigned)} newly registered employee(s) "
                f"while keeping {len(existing_rows)} existing Secret Partner(s) locked"
            ),
        )

    return JsonResponse(
        {
            "ok": True,
            "addedCount": len(unassigned),
            "lockedCount": len(existing_rows),
            "version": ev.active_assignment_version,
            "message": (
                f"Assigned Secret Partners among {len(unassigned)} newly registered employee(s)! "
                f"All {len(existing_rows)} existing Secret Partners remain locked and unchanged."
            ),
        }
    )


@require_POST
def api_admin_event_restore_draw(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    data = _parse_json(request) or {}
    reset_spins = bool(data.get("resetSpins", False))
    requested_version = data.get("version")

    all_versions = list(
        Assignment.objects.filter(event=ev)
        .values_list("assignment_version", flat=True)
        .distinct()
        .order_by("-assignment_version")
    )
    if requested_version is not None:
        try:
            target_version = int(requested_version)
        except (TypeError, ValueError):
            return JsonResponse({"error": "Invalid draw version."}, status=400)
    else:
        lower = [v for v in all_versions if v < ev.active_assignment_version]
        other = [v for v in all_versions if v != ev.active_assignment_version]
        target_version = lower[0] if lower else (other[0] if other else None)

    if not target_version or target_version not in all_versions:
        return JsonResponse(
            {"error": "No previous Secret Partner draw found to restore."}, status=404
        )

    if target_version == ev.active_assignment_version:
        return JsonResponse(
            {"error": f"Draw v{target_version} is already active."}, status=400
        )

    target_rows = list(
        Assignment.objects.filter(event=ev, assignment_version=target_version)
    )
    participants = list(get_eligible_participants(ev.id))
    validation = validate_assignments(
        [p.employee_id for p in participants],
        [AssignmentPair(a.giver_id, a.recipient_id) for a in target_rows],
    )
    if not validation["valid"]:
        return JsonResponse(
            {
                "error": f"Cannot restore draw v{target_version} because current participants changed: {'; '.join(validation['errors'])}"
            },
            status=400,
        )

    prev_active = ev.active_assignment_version
    keep_finalized = ev.status in ("FINALIZED", "COMPLETED")
    with transaction.atomic():
        qs = Assignment.objects.filter(event=ev, assignment_version=target_version)
        if reset_spins:
            qs.update(is_finalized=keep_finalized, revealed_at=None)
        else:
            qs.update(is_finalized=keep_finalized)
        ev.active_assignment_version = target_version
        ev.save(update_fields=["active_assignment_version", "updated_at"])
        AssignmentHistory.objects.create(
            event=ev,
            admin=admin,
            action_type="RESTORE",
            assignment_version=target_version,
            change_reason=(
                f"Restored previous Secret Partners draw v{target_version} (reverted from v{prev_active})"
                + (" and reset spins" if reset_spins else " keeping prior spin states")
            ),
        )

    return JsonResponse(
        {
            "ok": True,
            "version": target_version,
            "previousActive": prev_active,
            "message": f"Restored before Secret Partners from draw v{target_version}!",
        }
    )


@require_GET
def api_admin_event_assignments(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    participants = list(get_eligible_participants(ev.id))
    assignments = (
        list(
            Assignment.objects.filter(
                event=ev, assignment_version=ev.active_assignment_version
            )
            .select_related("giver", "recipient")
            .order_by("giver__full_name")
        )
        if ev.active_assignment_version > 0
        else []
    )
    version_rows = list(
        Assignment.objects.filter(event=ev)
        .values("assignment_version")
        .annotate(
            count=Count("id"),
            spun_count=Count("revealed_at"),
            created_at=Min("created_at"),
        )
        .order_by("-assignment_version")
    )
    all_v_nums = [r["assignment_version"] for r in version_rows]
    lower_vs = [v for v in all_v_nums if v < ev.active_assignment_version]
    other_vs = [v for v in all_v_nums if v != ev.active_assignment_version]
    previous_version = lower_vs[0] if lower_vs else (other_vs[0] if other_vs else None)

    req_ver_raw = request.GET.get("version")
    preview_version = None
    preview_assignments = []
    if req_ver_raw:
        try:
            preview_version = int(req_ver_raw)
        except ValueError:
            preview_version = None
    elif previous_version is not None:
        preview_version = previous_version

    if preview_version is not None:
        preview_rows = list(
            Assignment.objects.filter(event=ev, assignment_version=preview_version)
            .select_related("giver", "recipient")
            .order_by("giver__full_name")
        )
        preview_assignments = [
            {
                "giverId": a.giver_id,
                "recipientId": a.recipient_id,
                "revealedAt": a.revealed_at.isoformat() if a.revealed_at else None,
                "giver": {
                    "employeeCode": a.giver.employee_code,
                    "fullName": a.giver.full_name,
                    "batch": a.giver.batch or a.giver.department,
                },
                "recipient": {
                    "employeeCode": a.recipient.employee_code,
                    "fullName": a.recipient.full_name,
                    "batch": a.recipient.batch or a.recipient.department,
                    "gender": a.recipient.gender,
                },
            }
            for a in preview_rows
        ]
    history = list(
        AssignmentHistory.objects.filter(event=ev)
        .select_related("admin", "giver", "old_recipient", "new_recipient")
        .order_by("-created_at")[:40]
    )

    draw_num_map = {p.employee_id: p.draw_number for p in participants}
    assigned_giver_ids = {a.giver_id for a in assignments}
    unassigned_participants = [
        p for p in participants if p.employee_id not in assigned_giver_ids
    ]
    validation = (
        validate_assignments(
            [p.employee_id for p in participants],
            [AssignmentPair(a.giver_id, a.recipient_id) for a in assignments],
        )
        if assignments
        else None
    )
    if validation:
        validation["allEmailsValid"] = True
        validation["invalidEmails"] = []

    return JsonResponse(
        {
            "event": _serialize_event(ev),
            "eligibleParticipants": [
                {
                    "id": p.employee.id,
                    "employeeCode": p.employee.employee_code,
                    "fullName": p.employee.full_name,
                    "email": p.employee.email or "",
                    "batch": p.employee.batch or p.employee.department,
                    "gender": p.employee.gender,
                    "department": p.employee.department,
                    "drawNumber": p.draw_number,
                }
                for p in participants
            ],
            "unassignedParticipants": [
                {
                    "id": p.employee.id,
                    "employeeCode": p.employee.employee_code,
                    "fullName": p.employee.full_name,
                    "batch": p.employee.batch or p.employee.department,
                }
                for p in unassigned_participants
            ],
            "assignments": [
                {
                    "id": a.id,
                    "giverId": a.giver_id,
                    "recipientId": a.recipient_id,
                    "drawNumber": draw_num_map.get(a.giver_id),
                    "isFinalized": a.is_finalized,
                    "revealedAt": a.revealed_at.isoformat() if a.revealed_at else None,
                    "giver": {
                        "id": a.giver.id,
                        "employeeCode": a.giver.employee_code,
                        "fullName": a.giver.full_name,
                        "email": a.giver.email or "",
                        "batch": a.giver.batch or a.giver.department,
                        "gender": a.giver.gender,
                        "department": a.giver.department,
                    },
                    "recipient": {
                        "id": a.recipient.id,
                        "employeeCode": a.recipient.employee_code,
                        "fullName": a.recipient.full_name,
                        "email": a.recipient.email or "",
                        "batch": a.recipient.batch or a.recipient.department,
                        "gender": a.recipient.gender,
                        "department": a.recipient.department,
                    },
                }
                for a in assignments
            ],
            "validation": validation,
            "previousVersion": previous_version,
            "availableVersions": [
                {
                    "version": r["assignment_version"],
                    "count": r["count"],
                    "spunCount": r["spun_count"],
                    "isCurrent": r["assignment_version"] == ev.active_assignment_version,
                    "createdAt": r["created_at"].isoformat() if r["created_at"] else None,
                }
                for r in version_rows
            ],
            "previewVersion": preview_version,
            "previewAssignments": preview_assignments,
            "history": [
                {
                    "id": h.id,
                    "actionType": h.action_type,
                    "assignmentVersion": h.assignment_version,
                    "changeReason": h.change_reason,
                    "createdAt": h.created_at.isoformat(),
                    "admin": {"name": h.admin.name, "email": h.admin.email},
                    "giver": {
                        "fullName": h.giver.full_name,
                        "employeeCode": h.giver.employee_code,
                    }
                    if h.giver
                    else None,
                    "oldRecipient": {
                        "fullName": h.old_recipient.full_name,
                        "employeeCode": h.old_recipient.employee_code,
                    }
                    if h.old_recipient
                    else None,
                    "newRecipient": {
                        "fullName": h.new_recipient.full_name,
                        "employeeCode": h.new_recipient.employee_code,
                    }
                    if h.new_recipient
                    else None,
                }
                for h in history
            ],
        }
    )


@require_POST
def api_admin_event_preview_edit(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev or ev.active_assignment_version == 0:
        return JsonResponse(
            {"error": "No active assignments found for this event."}, status=404
        )

    data = _parse_json(request)
    if not data or not data.get("giverId") or not data.get("newRecipientId"):
        return JsonResponse(
            {"error": "Valid giverId and newRecipientId are required."}, status=400
        )

    giver_id = int(data["giverId"])
    new_recipient_id = int(data["newRecipientId"])

    assignments = list(
        Assignment.objects.filter(
            event=ev, assignment_version=ev.active_assignment_version
        ).select_related("giver")
    )
    name_map = {
        a.giver_id: f"{a.giver.full_name} ({a.giver.employee_code})"
        for a in assignments
    }

    preview = compute_partner_edit(
        [AssignmentPair(a.giver_id, a.recipient_id) for a in assignments],
        giver_id,
        new_recipient_id,
    )
    if not preview["ok"]:
        return JsonResponse(
            {"ok": False, "error": preview.get("error", "Invalid reassignment.")},
            status=400,
        )

    return JsonResponse(
        {
            "ok": True,
            "strategy": preview["strategy"],
            "affectedChanges": [
                {
                    "giverId": ch["giverId"],
                    "giverName": name_map.get(ch["giverId"], str(ch["giverId"])),
                    "oldRecipientId": ch["oldRecipientId"],
                    "oldRecipientName": name_map.get(
                        ch["oldRecipientId"], str(ch["oldRecipientId"])
                    ),
                    "newRecipientId": ch["newRecipientId"],
                    "newRecipientName": name_map.get(
                        ch["newRecipientId"], str(ch["newRecipientId"])
                    ),
                }
                for ch in preview["affectedChanges"]
            ],
        }
    )


@require_http_methods(["PATCH"])
def api_admin_event_edit_partner(request, event_id: int, giver_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev or ev.active_assignment_version == 0:
        return JsonResponse(
            {"error": "No active assignments found for this event."}, status=404
        )

    data = _parse_json(request)
    if not data or not data.get("newRecipientId"):
        return JsonResponse({"error": "Please select a recipient."}, status=400)

    giver_id = int(giver_id)
    new_recipient_id = int(data["newRecipientId"])
    reason = str(data.get("reason", "")).strip()
    is_post_final = ev.status in ("FINALIZED", "COMPLETED")
    if is_post_final and not reason:
        return JsonResponse(
            {
                "error": "A documented reason is required for any controlled post-finalization reassignment."
            },
            status=400,
        )

    with transaction.atomic():
        current_rows = list(
            Assignment.objects.filter(
                event=ev, assignment_version=ev.active_assignment_version
            )
        )
        edit_res = compute_partner_edit(
            [AssignmentPair(a.giver_id, a.recipient_id) for a in current_rows],
            giver_id,
            new_recipient_id,
        )
        if not edit_res["ok"]:
            return JsonResponse({"error": edit_res["error"]}, status=400)

        affected_givers = [c["giverId"] for c in edit_res["affectedChanges"]]
        Assignment.objects.filter(
            event=ev,
            assignment_version=ev.active_assignment_version,
            giver_id__in=affected_givers,
        ).delete()

        for ch in edit_res["affectedChanges"]:
            Assignment.objects.create(
                event=ev,
                giver_id=ch["giverId"],
                recipient_id=ch["newRecipientId"],
                assignment_version=ev.active_assignment_version,
                is_finalized=is_post_final,
            )
            AssignmentHistory.objects.create(
                event=ev,
                admin=admin,
                action_type="POST_FINALIZE_REASSIGN" if is_post_final else "EDIT",
                assignment_version=ev.active_assignment_version,
                giver_id=ch["giverId"],
                old_recipient_id=ch["oldRecipientId"],
                new_recipient_id=ch["newRecipientId"],
                change_reason=reason or f"Admin partner update ({edit_res['strategy']})",
            )

    count = len(edit_res["affectedChanges"])
    return JsonResponse(
        {
            "ok": True,
            "strategy": edit_res["strategy"],
            "affectedCount": count,
            "message": f"Updated {count} assignment(s) cleanly and recorded in audit history.",
        }
    )


@require_POST
def api_admin_event_finalize(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    if ev.status in ("FINALIZED", "COMPLETED"):
        return JsonResponse(
            {"error": "This event draw is already finalized."}, status=400
        )

    if ev.status != "DRAW_GENERATED" or ev.active_assignment_version == 0:
        return JsonResponse(
            {"error": "Generate a draft draw before finalizing."}, status=400
        )

    participants = list(get_eligible_participants(ev.id))
    assignments = list(
        Assignment.objects.filter(
            event=ev, assignment_version=ev.active_assignment_version
        )
    )
    validation = validate_assignments(
        [p.employee_id for p in participants],
        [AssignmentPair(a.giver_id, a.recipient_id) for a in assignments],
    )
    if not validation["valid"]:
        return JsonResponse(
            {
                "error": f"Cannot finalize draw: {'; '.join(validation['errors'])}",
                "validation": validation,
            },
            status=400,
        )

    with transaction.atomic():
        Assignment.objects.filter(
            event=ev, assignment_version=ev.active_assignment_version
        ).update(is_finalized=True)
        ev.status = "FINALIZED"
        ev.finalized_at = timezone.now()
        ev.finalized_by = admin
        ev.save()
        AssignmentHistory.objects.create(
            event=ev,
            admin=admin,
            action_type="FINALIZE",
            assignment_version=ev.active_assignment_version,
            change_reason=f"Finalized draw v{ev.active_assignment_version} with {len(assignments)} assignments",
        )

    return JsonResponse(
        {
            "ok": True,
            "message": "Draw finalized and locked! Employees can now spin the wheel on their dashboard, and you can dispatch individual email notifications.",
        }
    )


@require_POST
def api_admin_event_send_emails(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    ev = Event.objects.filter(id=event_id).first()
    if not ev:
        return JsonResponse({"error": "Event not found."}, status=404)

    if ev.status not in ("FINALIZED", "COMPLETED"):
        return JsonResponse(
            {"error": "Notification emails can only be sent after finalization."},
            status=400,
        )

    data = _parse_json(request) or {}
    mode = "retry_failed" if data.get("mode") == "retry_failed" else "all"

    assignments = list(
        Assignment.objects.filter(
            event=ev,
            assignment_version=ev.active_assignment_version,
            is_finalized=True,
        ).select_related("giver", "recipient")
    )
    wish_map = {w.employee_id: w for w in Wishlist.objects.filter(event=ev)}
    existing_logs = {
        l.employee_id: l
        for l in EmailLog.objects.filter(event=ev, email_type="REVEAL")
    }

    sent = 0
    failed = 0
    skipped = 0

    for pair in assignments:
        if not pair.giver.email:
            skipped += 1
            continue
        log = existing_logs.get(pair.giver_id)
        if log and log.delivery_status == "SENT":
            skipped += 1
            continue
        if mode == "retry_failed" and (not log or log.delivery_status != "FAILED"):
            skipped += 1
            continue

        rec_wish = wish_map.get(pair.recipient_id)
        mail_content = build_reveal_email(
            employee_name=pair.giver.full_name,
            recipient_name=pair.recipient.full_name,
            recipient_department=pair.recipient.department,
            show_department=ev.show_recipient_department,
            wishlist=rec_wish.gift_preferences if rec_wish else None,
            event_name=ev.event_name,
            venue=ev.venue,
            budget_guidance=ev.budget_guidance,
        )
        mail_res = send_app_email(
            pair.giver.email,
            mail_content["subject"],
            mail_content["text"],
            mail_content["html"],
        )

        if log:
            log.recipient_email = pair.giver.email
            log.subject = mail_content["subject"]
            log.body_preview = mail_content["text"]
            log.delivery_status = "SENT" if mail_res["ok"] else "FAILED"
            log.provider_message_id = mail_res["message_id"]
            log.retry_count += 1
            log.sent_at = timezone.now() if mail_res["ok"] else None
            log.error_message = mail_res["error"]
            log.save()
        else:
            EmailLog.objects.create(
                event=ev,
                employee=pair.giver,
                recipient_email=pair.giver.email,
                email_type="REVEAL",
                subject=mail_content["subject"],
                body_preview=mail_content["text"],
                delivery_status="SENT" if mail_res["ok"] else "FAILED",
                provider_message_id=mail_res["message_id"],
                sent_at=timezone.now() if mail_res["ok"] else None,
                error_message=mail_res["error"],
            )

        if mail_res["ok"]:
            sent += 1
        else:
            failed += 1

    return JsonResponse(
        {
            "ok": True,
            "sent": sent,
            "failed": failed,
            "skipped": skipped,
            "message": f"Email dispatch finished: {sent} sent, {skipped} already delivered/skipped, {failed} failed.",
        }
    )


@require_GET
def api_admin_event_email_logs(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    logs = EmailLog.objects.filter(event_id=event_id).select_related("employee").order_by(
        "-updated_at"
    )
    return JsonResponse(
        {
            "logs": [
                {
                    "id": l.id,
                    "recipientEmail": l.recipient_email,
                    "emailType": l.email_type,
                    "subject": l.subject,
                    "bodyPreview": l.body_preview,
                    "deliveryStatus": l.delivery_status,
                    "providerMessageId": l.provider_message_id,
                    "retryCount": l.retry_count,
                    "sentAt": l.sent_at.isoformat() if l.sent_at else None,
                    "errorMessage": l.error_message,
                    "employee": {
                        "employeeCode": l.employee.employee_code,
                        "fullName": l.employee.full_name,
                        "department": l.employee.department,
                    },
                }
                for l in logs
            ]
        }
    )


@require_GET
def api_admin_event_history(request, event_id: int):
    admin = get_authenticated_admin(request)
    if not admin:
        return JsonResponse({"error": "Unauthorized"}, status=401)

    history = (
        AssignmentHistory.objects.filter(event_id=event_id)
        .select_related("admin", "giver", "old_recipient", "new_recipient")
        .order_by("-created_at")
    )
    return JsonResponse(
        {
            "history": [
                {
                    "id": h.id,
                    "actionType": h.action_type,
                    "assignmentVersion": h.assignment_version,
                    "changeReason": h.change_reason,
                    "createdAt": h.created_at.isoformat(),
                    "admin": {"name": h.admin.name, "email": h.admin.email},
                    "giver": {
                        "fullName": h.giver.full_name,
                        "employeeCode": h.giver.employee_code,
                    }
                    if h.giver
                    else None,
                    "oldRecipient": {
                        "fullName": h.old_recipient.full_name,
                        "employeeCode": h.old_recipient.employee_code,
                    }
                    if h.old_recipient
                    else None,
                    "newRecipient": {
                        "fullName": h.new_recipient.full_name,
                        "employeeCode": h.new_recipient.employee_code,
                    }
                    if h.new_recipient
                    else None,
                }
                for h in history
            ]
        }
    )
