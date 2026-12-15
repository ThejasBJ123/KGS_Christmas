import json
import re
import secrets
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .auth_utils import (
    clear_session_user,
    generate_numeric_otp,
    get_session_payload,
    hash_secret,
    set_session_user,
    verify_secret,
)
from .constants import BATCHES, EVENT_STATUS_LABELS, GENDERS
from .event_helpers import get_current_event
from .mailer import (
    build_password_reset_email,
    build_verification_email,
    send_app_email,
)
from .models import AdminAccount, EmailLog, Employee, EventParticipant
from .rate_limit import check_rate_limit, get_client_ip


def _parse_json(request):
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None


def _generate_unique_employee_code() -> str:
    total = Employee.objects.count()
    for offset in range(1, 25):
        candidate = f"KGS{total + offset:03d}"
        if not Employee.objects.filter(employee_code=candidate).exists():
            return candidate
    return f"KGS{10000 + secrets.randbelow(90000)}"


def _normalize_phone_digits(raw: str) -> str:
    return re.sub(r"\D", "", raw or "")


def _find_employee_by_phone(raw_phone: str, registered_only: bool = False):
    cleaned = (raw_phone or "").strip()
    if not cleaned:
        return None
    qs = Employee.objects.filter(is_registered=True) if registered_only else Employee.objects.all()
    qs = qs.order_by("-is_registered", "-id")
    exact = qs.filter(phone=cleaned).first()
    if exact:
        return exact
    digits = _normalize_phone_digits(cleaned)
    if len(digits) < 7:
        return None
    tail = digits[-10:] if len(digits) >= 10 else digits
    for emp in qs.exclude(phone=""):
        emp_digits = _normalize_phone_digits(emp.phone)
        if emp_digits == digits or (
            len(emp_digits) >= 10 and len(digits) >= 10 and emp_digits[-10:] == tail
        ):
            return emp
    return None


@ensure_csrf_cookie
@require_GET
def home_view(request):
    session = get_session_payload(request)
    event = get_current_event()
    participant_count = (
        EventParticipant.objects.filter(
            event=event, participation_status__in=["CONFIRMED", "REGISTERED"]
        ).count()
        if event
        else 0
    )
    status_label = (
        EVENT_STATUS_LABELS.get(event.status, event.status) if event else "Coming Soon"
    )
    celebration_target = (
        event.celebration_at.isoformat() if event else "2026-12-24T16:30:00+05:30"
    )
    return render(
        request,
        "public/home.html",
        {
            "session_role": session["role"] if session else None,
            "user_name": session["name"] if session else None,
            "event": event,
            "participant_count": participant_count,
            "status_label": status_label,
            "celebration_target": celebration_target,
        },
    )


@ensure_csrf_cookie
@require_GET
def register_page_view(request):
    return render(request, "public/register.html")


@ensure_csrf_cookie
@require_GET
def login_page_view(request):
    return render(request, "public/login.html")


@ensure_csrf_cookie
@require_GET
def forgot_password_page_view(request):
    return render(request, "public/forgot_password.html")


@ensure_csrf_cookie
@require_GET
def admin_login_page_view(request):
    return render(request, "public/admin_login.html")


@require_POST
def api_register(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"register:{ip}", 25, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {
                "error": f"Too many registration attempts. Try again in {rl['retry_after_seconds']}s."
            },
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    full_name = str(data.get("fullName", "")).strip()
    phone = str(data.get("phone", "")).strip()
    batch = str(data.get("batch", "")).strip()
    gender = str(data.get("gender", "")).strip().title()
    raw_email = str(data.get("email", "") or "").strip().lower()
    password = str(data.get("password", "")).strip()
    confirm_password = data.get("confirmPassword")

    if len(full_name) < 2 or len(full_name) > 120:
        return JsonResponse({"error": "Full name is required."}, status=400)

    phone_digits = _normalize_phone_digits(phone)
    if len(phone_digits) < 7 or len(phone_digits) > 15:
        return JsonResponse(
            {"error": "Please enter a valid phone number."}, status=400
        )

    if batch not in BATCHES:
        return JsonResponse(
            {"error": "Please select a valid Batch."}, status=400
        )

    if gender not in GENDERS:
        return JsonResponse(
            {"error": "Please select Gender (Male or Female)."}, status=400
        )

    if not re.fullmatch(r"\d{4}", password):
        return JsonResponse(
            {"error": "Password must be a 4-digit number (e.g. 1234)."},
            status=400,
        )

    if confirm_password is not None and password != str(confirm_password).strip():
        return JsonResponse({"error": "Passwords do not match."}, status=400)

    if not raw_email:
        return JsonResponse(
            {"error": "Please enter a valid email address."}, status=400
        )
    try:
        validate_email(raw_email)
        email_val = raw_email
    except ValidationError:
        return JsonResponse(
            {"error": "Please enter a valid email address."}, status=400
        )

    current_event = get_current_event()
    if not current_event or current_event.status == "COMPLETED":
        return JsonResponse(
            {
                "error": "Secret Santa registration is closed because this event has already completed."
            },
            status=400,
        )

    existing_by_phone = _find_employee_by_phone(phone)
    existing_by_email = Employee.objects.filter(email__iexact=email_val).first()

    if existing_by_phone and existing_by_phone.is_registered:
        return JsonResponse(
            {
                "error": "This phone number is already registered. Please log in instead."
            },
            status=409,
        )

    if existing_by_email and existing_by_email.is_registered:
        return JsonResponse(
            {"error": "This email address is already registered. Please log in instead."},
            status=409,
        )

    existing = existing_by_phone or existing_by_email
    if existing and (not existing.is_approved or not existing.is_active):
        return JsonResponse(
            {"error": "Your employee record is not approved or is currently inactive."},
            status=403,
        )

    now = timezone.now()
    pwd_hash = hash_secret(password)

    with transaction.atomic():
        if existing:
            existing.full_name = full_name
            existing.phone = phone
            existing.batch = batch
            existing.gender = gender
            existing.department = batch
            existing.designation = batch
            if email_val:
                existing.email = email_val
            existing.password_hash = pwd_hash
            existing.is_approved = True
            existing.is_active = True
            existing.is_registered = True
            existing.email_verified_at = existing.email_verified_at or now
            existing.verification_code_hash = None
            existing.verification_expires_at = None
            existing.save()
            emp = existing
        else:
            emp = Employee.objects.create(
                employee_code=_generate_unique_employee_code(),
                email=email_val,
                full_name=full_name,
                phone=phone,
                batch=batch,
                gender=gender,
                department=batch,
                designation=batch,
                password_hash=pwd_hash,
                is_approved=True,
                is_active=True,
                is_registered=True,
                email_verified_at=now,
            )

        EventParticipant.objects.update_or_create(
            event=current_event,
            employee=emp,
            defaults={"participation_status": "CONFIRMED"},
        )

    set_session_user(
        request, emp.id, "EMPLOYEE", emp.email or emp.phone, emp.full_name
    )
    return JsonResponse(
        {
            "ok": True,
            "requiresVerification": False,
            "phone": emp.phone,
            "email": emp.email or "",
            "user": {
                "id": emp.id,
                "fullName": emp.full_name,
                "email": emp.email or "",
                "phone": emp.phone,
                "batch": emp.batch,
                "gender": emp.gender,
            },
            "message": "Registration complete! Welcome to KGS Secret Santa 2026.",
        },
        status=201,
    )


@require_POST
def api_verify_email(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"verify-email:{ip}", 15, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {
                "error": f"Too many verification attempts. Try again in {rl['retry_after_seconds']}s."
            },
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    if not email or not code:
        return JsonResponse({"error": "Email and verification code are required."}, status=400)

    emp = Employee.objects.filter(email=email).first()
    if not emp or not emp.is_registered:
        return JsonResponse(
            {"error": "No registered account found for this email."}, status=404
        )

    if emp.email_verified_at:
        return JsonResponse(
            {
                "ok": True,
                "alreadyVerified": True,
                "message": "Your email is already verified. Please log in.",
            }
        )

    if (
        not emp.verification_code_hash
        or not emp.verification_expires_at
        or emp.verification_expires_at < timezone.now()
    ):
        return JsonResponse(
            {"error": "Verification code expired. Please request a new code."},
            status=400,
        )

    if not verify_secret(code, emp.verification_code_hash):
        return JsonResponse({"error": "Invalid verification code."}, status=400)

    current_event = get_current_event()
    with transaction.atomic():
        emp.email_verified_at = timezone.now()
        emp.verification_code_hash = None
        emp.verification_expires_at = None
        emp.save()
        if current_event:
            EventParticipant.objects.update_or_create(
                event=current_event,
                employee=emp,
                defaults={"participation_status": "CONFIRMED"},
            )

    set_session_user(request, emp.id, "EMPLOYEE", emp.email, emp.full_name)
    return JsonResponse(
        {"ok": True, "message": "Email verified! Welcome to KGS Secret Santa 2026."}
    )


@require_POST
def api_resend_verification(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"resend-verify:{ip}", 5, 10 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {"error": f"Please wait {rl['retry_after_seconds']}s before requesting another code."},
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    emp = Employee.objects.filter(email=email).first()
    if not emp or not emp.is_registered or emp.email_verified_at:
        return JsonResponse(
            {
                "ok": True,
                "message": "If your account requires verification, a new code has been sent.",
            }
        )

    code = generate_numeric_otp(6)
    emp.verification_code_hash = hash_secret(code)
    emp.verification_expires_at = timezone.now() + timedelta(minutes=30)
    emp.save()

    current_event = get_current_event()
    mail_content = build_verification_email(emp.full_name, code)
    mail_result = send_app_email(
        emp.email, mail_content["subject"], mail_content["text"], mail_content["html"]
    )
    EmailLog.objects.create(
        event=current_event,
        employee=emp,
        recipient_email=emp.email,
        email_type="VERIFICATION",
        subject=mail_content["subject"],
        body_preview=mail_content["text"],
        delivery_status="SENT" if mail_result["ok"] else "FAILED",
        provider_message_id=mail_result["message_id"],
        sent_at=timezone.now() if mail_result["ok"] else None,
        error_message=mail_result["error"],
    )

    resp = {"ok": True, "message": "A fresh verification code has been sent to your email."}
    if mail_result["mode"] == "preview":
        resp["previewCode"] = code
    return JsonResponse(resp)


@require_POST
def api_login(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"login:{ip}", 15, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {"error": f"Too many login attempts. Try again in {rl['retry_after_seconds']}s."},
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    identifier = str(
        data.get("identifier") or data.get("phone") or data.get("email") or ""
    ).strip()
    password = str(data.get("password", ""))
    if not identifier or not password:
        return JsonResponse(
            {"error": "Phone number (or email) and 4-digit password are required."},
            status=400,
        )

    if "@" in identifier:
        emp = (
            Employee.objects.filter(email__iexact=identifier, is_registered=True).first()
            or Employee.objects.filter(email__iexact=identifier).first()
        )
    else:
        emp = _find_employee_by_phone(identifier, registered_only=True) or _find_employee_by_phone(
            identifier
        )

    if not emp or not emp.is_registered or not emp.password_hash:
        return JsonResponse(
            {"error": "Invalid phone number/email or password."}, status=401
        )

    if not emp.is_active:
        return JsonResponse(
            {"error": "Your account is currently deactivated. Contact the event admin."},
            status=403,
        )

    password_valid = verify_secret(password, emp.password_hash) or (
        password != password.strip()
        and verify_secret(password.strip(), emp.password_hash)
    )
    if not password_valid:
        return JsonResponse(
            {"error": "Invalid phone number/email or password."}, status=401
        )

    if not emp.email_verified_at:
        emp.email_verified_at = timezone.now()
        emp.verification_code_hash = None
        emp.verification_expires_at = None
        emp.save(
            update_fields=[
                "email_verified_at",
                "verification_code_hash",
                "verification_expires_at",
                "updated_at",
            ]
        )
        current_event = get_current_event()
        if current_event:
            EventParticipant.objects.update_or_create(
                event=current_event,
                employee=emp,
                defaults={"participation_status": "CONFIRMED"},
            )

    set_session_user(request, emp.id, "EMPLOYEE", emp.email or emp.phone, emp.full_name)
    return JsonResponse(
        {
            "ok": True,
            "user": {
                "id": emp.id,
                "fullName": emp.full_name,
                "phone": emp.phone,
                "email": emp.email or "",
                "batch": emp.batch or emp.department,
                "gender": emp.gender,
                "department": emp.department,
            },
        }
    )


@require_POST
def api_logout(request):
    clear_session_user(request)
    return JsonResponse({"ok": True})


@require_POST
def api_forgot_password(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"forgot-password:{ip}", 8, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {"error": f"Too many requests. Try again in {rl['retry_after_seconds']}s."},
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    emp = Employee.objects.filter(email=email).first()
    if not emp or not emp.is_registered or not emp.is_active:
        return JsonResponse(
            {
                "ok": True,
                "message": "If an account exists for that email, a password reset code has been sent.",
            }
        )

    code = generate_numeric_otp(6)
    emp.reset_token_hash = hash_secret(code)
    emp.reset_expires_at = timezone.now() + timedelta(minutes=30)
    emp.save()

    current_event = get_current_event()
    mail_content = build_password_reset_email(emp.full_name, code)
    mail_result = send_app_email(
        emp.email, mail_content["subject"], mail_content["text"], mail_content["html"]
    )
    EmailLog.objects.create(
        event=current_event,
        employee=emp,
        recipient_email=emp.email,
        email_type="PASSWORD_RESET",
        subject=mail_content["subject"],
        body_preview=mail_content["text"],
        delivery_status="SENT" if mail_result["ok"] else "FAILED",
        provider_message_id=mail_result["message_id"],
        sent_at=timezone.now() if mail_result["ok"] else None,
        error_message=mail_result["error"],
    )

    resp = {
        "ok": True,
        "message": "If an account exists for that email, a password reset code has been sent.",
    }
    if mail_result["mode"] == "preview":
        resp["previewCode"] = code
    return JsonResponse(resp)


@require_POST
def api_reset_password(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"reset-password:{ip}", 10, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {"error": f"Too many requests. Try again in {rl['retry_after_seconds']}s."},
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    code = str(data.get("code", "")).strip()
    new_password = str(data.get("newPassword", "")).strip()
    confirm_password = str(data.get("confirmPassword", "")).strip()

    if not re.fullmatch(r"\d{4}", new_password):
        return JsonResponse(
            {"error": "Password must be a 4-digit number (e.g. 1234)."}, status=400
        )
    if new_password != confirm_password:
        return JsonResponse({"error": "Passwords do not match."}, status=400)

    emp = Employee.objects.filter(email__iexact=email).first()
    if (
        not emp
        or not emp.reset_token_hash
        or not emp.reset_expires_at
        or emp.reset_expires_at < timezone.now()
    ):
        return JsonResponse({"error": "Invalid or expired reset code."}, status=400)

    if not verify_secret(code, emp.reset_token_hash):
        return JsonResponse({"error": "Invalid or expired reset code."}, status=400)

    emp.password_hash = hash_secret(new_password)
    emp.reset_token_hash = None
    emp.reset_expires_at = None
    emp.save()

    return JsonResponse(
        {"ok": True, "message": "Your password has been updated. You can now log in."}
    )


@require_POST
def api_admin_login(request):
    ip = get_client_ip(request)
    rl = check_rate_limit(f"admin-login:{ip}", 10, 15 * 60)
    if not rl["allowed"]:
        return JsonResponse(
            {
                "error": f"Too many admin login attempts. Try again in {rl['retry_after_seconds']}s."
            },
            status=429,
        )

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    admin = AdminAccount.objects.filter(email=email).first()

    if not admin or not admin.is_active or not verify_secret(password, admin.password_hash):
        return JsonResponse(
            {"error": "Invalid administrator email or password."}, status=401
        )

    set_session_user(request, admin.id, "ADMIN", admin.email, admin.name)
    return JsonResponse(
        {
            "ok": True,
            "admin": {
                "id": admin.id,
                "name": admin.name,
                "email": admin.email,
                "role": admin.role,
            },
        }
    )


@require_GET
def api_health(request):
    return JsonResponse({"ok": True})


@require_GET
def api_events_current(request):
    event = get_current_event()
    if not event:
        return JsonResponse({"event": None})

    participant_count = EventParticipant.objects.filter(
        event=event, participation_status__in=["CONFIRMED", "REGISTERED"]
    ).count()

    return JsonResponse(
        {
            "event": {
                "id": event.id,
                "eventName": event.event_name,
                "eventYear": event.event_year,
                "registrationOpenAt": event.registration_open_at.isoformat(),
                "registrationCloseAt": event.registration_close_at.isoformat(),
                "celebrationAt": event.celebration_at.isoformat(),
                "venue": event.venue,
                "instructions": event.instructions,
                "budgetGuidance": event.budget_guidance,
                "coordinatorContact": event.coordinator_contact,
                "status": event.status,
                "participantCount": participant_count,
            }
        }
    )
