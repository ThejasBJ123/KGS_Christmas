import json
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
from .constants import EVENT_STATUS_LABELS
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
    rl = check_rate_limit(f"register:{ip}", 20, 15 * 60)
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
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = str(data.get("password", ""))
    confirm_password = str(data.get("confirmPassword", ""))

    if len(full_name) < 2 or len(full_name) > 120:
        return JsonResponse({"error": "Full name is required."}, status=400)

    try:
        validate_email(email)
    except ValidationError:
        return JsonResponse(
            {"error": "Please enter a valid email address."}, status=400
        )

    if len(phone) < 6 or len(phone) > 30:
        return JsonResponse({"error": "Phone number is required."}, status=400)

    if len(password) < 8 or len(password) > 100:
        return JsonResponse(
            {"error": "Password must be at least 8 characters."}, status=400
        )

    if password != confirm_password:
        return JsonResponse({"error": "Passwords do not match."}, status=400)

    current_event = get_current_event()
    if not current_event or current_event.status == "COMPLETED":
        return JsonResponse(
            {
                "error": "Secret Santa registration is closed because this event has already completed."
            },
            status=400,
        )

    existing = Employee.objects.filter(email=email).first()
    if existing and existing.is_registered:
        return JsonResponse(
            {"error": "This email address is already registered. Please log in instead."},
            status=409,
        )

    if existing and (not existing.is_approved or not existing.is_active):
        return JsonResponse(
            {"error": "Your employee record is not approved or is currently inactive."},
            status=403,
        )

    code = generate_numeric_otp(6)
    pwd_hash = hash_secret(password)
    code_hash = hash_secret(code)
    expires_at = timezone.now() + timedelta(minutes=30)

    with transaction.atomic():
        if existing:
            existing.full_name = full_name
            existing.phone = phone
            existing.password_hash = pwd_hash
            existing.is_approved = True
            existing.is_active = True
            existing.is_registered = True
            existing.verification_code_hash = code_hash
            existing.verification_expires_at = expires_at
            existing.save()
            emp = existing
        else:
            emp = Employee.objects.create(
                employee_code=_generate_unique_employee_code(),
                email=email,
                full_name=full_name,
                phone=phone,
                department="General",
                designation="Participant",
                password_hash=pwd_hash,
                is_approved=True,
                is_active=True,
                is_registered=True,
                verification_code_hash=code_hash,
                verification_expires_at=expires_at,
            )

        EventParticipant.objects.update_or_create(
            event=current_event,
            employee=emp,
            defaults={"participation_status": "REGISTERED"},
        )

    mail_content = build_verification_email(full_name, code)
    mail_result = send_app_email(
        email, mail_content["subject"], mail_content["text"], mail_content["html"]
    )

    EmailLog.objects.create(
        event=current_event,
        employee=emp,
        recipient_email=email,
        email_type="VERIFICATION",
        subject=mail_content["subject"],
        body_preview=mail_content["text"],
        delivery_status="SENT" if mail_result["ok"] else "FAILED",
        provider_message_id=mail_result["message_id"],
        sent_at=timezone.now() if mail_result["ok"] else None,
        error_message=mail_result["error"],
    )

    resp = {
        "ok": True,
        "requiresVerification": True,
        "email": email,
        "message": "Registration saved! Enter the 6-digit verification code sent to your email.",
    }
    if mail_result["mode"] == "preview":
        resp["previewCode"] = code
    return JsonResponse(resp, status=201)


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

    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not email or not password:
        return JsonResponse({"error": "Email and password are required."}, status=400)

    emp = Employee.objects.filter(email=email).first()
    if not emp or not emp.is_registered or not emp.password_hash:
        return JsonResponse({"error": "Invalid company email or password."}, status=401)

    if not emp.is_active:
        return JsonResponse(
            {"error": "Your account is currently deactivated. Contact the event admin."},
            status=403,
        )

    if not verify_secret(password, emp.password_hash):
        return JsonResponse({"error": "Invalid company email or password."}, status=401)

    if not emp.email_verified_at:
        return JsonResponse(
            {
                "error": "Please verify your email address before signing in.",
                "requiresVerification": True,
                "email": emp.email,
            },
            status=403,
        )

    set_session_user(request, emp.id, "EMPLOYEE", emp.email, emp.full_name)
    return JsonResponse(
        {
            "ok": True,
            "user": {
                "id": emp.id,
                "fullName": emp.full_name,
                "email": emp.email,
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
    new_password = str(data.get("newPassword", ""))
    confirm_password = str(data.get("confirmPassword", ""))

    if len(new_password) < 8:
        return JsonResponse(
            {"error": "Password must be at least 8 characters."}, status=400
        )
    if new_password != confirm_password:
        return JsonResponse({"error": "Passwords do not match."}, status=400)

    emp = Employee.objects.filter(email=email).first()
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
