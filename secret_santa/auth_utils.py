"""Session-based authentication helpers for Employees and Admins."""
import secrets
from typing import Optional
from django.contrib.auth.hashers import check_password, make_password
from .models import AdminAccount, Employee

SESSION_KEY = "kgs_auth"


def hash_secret(raw: str) -> str:
    return make_password(raw)


def verify_secret(raw: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    return check_password(raw, hashed)


def generate_numeric_otp(digits: int = 6) -> str:
    low = 10 ** (digits - 1)
    high = 10**digits
    return str(low + secrets.randbelow(high - low))


def set_session_user(request, user_id: int, role: str, email: str, name: str) -> None:
    request.session[SESSION_KEY] = {
        "user_id": user_id,
        "role": role,
        "email": email,
        "name": name,
    }
    request.session.set_expiry(60 * 60 * 24 * 7)


def clear_session_user(request) -> None:
    request.session.pop(SESSION_KEY, None)


def get_session_payload(request) -> Optional[dict]:
    data = request.session.get(SESSION_KEY)
    if not isinstance(data, dict):
        return None
    if data.get("role") not in ("EMPLOYEE", "ADMIN"):
        return None
    return data


def get_authenticated_employee(request) -> Optional[Employee]:
    payload = get_session_payload(request)
    if not payload or payload.get("role") != "EMPLOYEE":
        return None
    emp = Employee.objects.filter(
        id=payload.get("user_id"), is_active=True, is_registered=True
    ).first()
    return emp


def get_authenticated_admin(request) -> Optional[AdminAccount]:
    payload = get_session_payload(request)
    if not payload or payload.get("role") != "ADMIN":
        return None
    return AdminAccount.objects.filter(
        id=payload.get("user_id"), is_active=True
    ).first()
