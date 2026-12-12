"""Email delivery wrapper with safe local preview mode when SMTP is unconfigured."""
from html import escape
import uuid
from django.conf import settings
from django.core.mail import EmailMultiAlternatives


def is_smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASS)


def send_app_email(to_email: str, subject: str, text_body: str, html_body: str) -> dict:
    if not is_smtp_configured():
        preview_id = f"local-preview-{uuid.uuid4()}"
        print(f"[KGS Mail Preview] To: {to_email} | Subject: {subject}\n{text_body}\n---")
        return {"ok": True, "message_id": preview_id, "mode": "preview", "error": None}

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to_email],
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
        return {
            "ok": True,
            "message_id": f"smtp-{uuid.uuid4()}",
            "mode": "smtp",
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "message_id": None,
            "mode": "smtp",
            "error": str(exc),
        }


def _wrap_email_layout(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html>
  <body style="margin:0;padding:24px;background:#f3f9f6;font-family:Segoe UI,Arial,sans-serif;color:#102a1d;">
    <div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:14px;overflow:hidden;border:1px solid #d4af37;">
      <div style="background:#0b3b24;padding:22px 28px;color:#faf8f3;border-bottom:3px solid #d4af37;">
        <div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#e8c868;font-weight:700;">Kaizentrix Global Solutions Pvt. Ltd.</div>
        <h1 style="margin:6px 0 0;font-size:20px;color:#ffffff;">{escape(title)}</h1>
      </div>
      <div style="padding:28px;line-height:1.6;font-size:15px;">
        {body_html}
      </div>
      <div style="background:#faf8f3;padding:16px 28px;font-size:12px;color:#4f665a;border-top:1px solid #e6efe9;">
        Share the Joy. Surprise Someone. Celebrate Together! • Kaizentrix Global Solutions Pvt. Ltd.
      </div>
    </div>
  </body>
</html>"""


def build_verification_email(full_name: str, code: str) -> dict:
    subject = "Verify Your KGS Secret Santa 2026 Email"
    text = (
        f"Dear {full_name},\n\n"
        f"Welcome to KGS Secret Santa 2026!\n\n"
        f"Your email verification code is: {code}\n\n"
        f"This code expires in 30 minutes.\n\n"
        f"Happy Christmas!\nKaizentrix Global Solutions Pvt. Ltd."
    )
    html = _wrap_email_layout(
        "Verify Your Email",
        f"<p>Dear <strong>{escape(full_name)}</strong>,</p>"
        "<p>Welcome to <strong>KGS Secret Santa 2026</strong>! Enter the verification code below:</p>"
        f'<div style="margin:20px 0;padding:16px;background:#f3f9f6;border:1px dashed #0b3b24;border-radius:10px;text-align:center;">'
        f'<span style="font-size:28px;font-weight:800;letter-spacing:6px;color:#0b3b24;">{escape(code)}</span></div>'
        '<p style="font-size:13px;color:#556b5e;">This code expires in 30 minutes.</p>',
    )
    return {"subject": subject, "text": text, "html": html}


def build_password_reset_email(full_name: str, code: str) -> dict:
    subject = "KGS Secret Santa 2026 Password Reset Code"
    text = (
        f"Dear {full_name},\n\n"
        f"Your password reset code is: {code}\n\n"
        f"This code expires in 30 minutes.\n\nKaizentrix Global Solutions Pvt. Ltd."
    )
    html = _wrap_email_layout(
        "Password Reset Request",
        f"<p>Dear <strong>{escape(full_name)}</strong>,</p>"
        "<p>Use the reset code below to set a new password:</p>"
        f'<div style="margin:20px 0;padding:16px;background:#fbf4dc;border:1px dashed #c9a227;border-radius:10px;text-align:center;">'
        f'<span style="font-size:28px;font-weight:800;letter-spacing:6px;color:#0b3b24;">{escape(code)}</span></div>',
    )
    return {"subject": subject, "text": text, "html": html}


def build_reveal_email(
    employee_name: str,
    recipient_name: str,
    recipient_department: str | None,
    show_department: bool,
    wishlist: str | None,
    event_name: str,
    venue: str,
    budget_guidance: str,
    is_reassignment: bool = False,
) -> dict:
    subject = (
        f"Updated: Your {event_name} Partner Has Been Assigned"
        if is_reassignment
        else "Your KGS Secret Santa Partner Has Been Revealed!"
    )
    dept_line = (
        f" ({recipient_department})" if show_department and recipient_department else ""
    )
    wishlist_text = (
        f"\nRecipient Gift Preferences / Wishlist:\n{wishlist}\n" if wishlist else ""
    )
    budget_text = f"\nBudget Guidance: {budget_guidance}" if budget_guidance else ""

    text = (
        f"Dear {employee_name},\n\nThe Christmas magic has begun!\n\n"
        f"You have been assigned as the Secret Santa for:\n\n"
        f"{recipient_name}{dept_line}\n{wishlist_text}\n"
        f"Event: {event_name}\nVenue: {venue}{budget_text}\n\n"
        f"Keep this a secret and prepare a thoughtful gift.\n\n"
        f"Happy Christmas!\nKaizentrix Global Solutions Pvt. Ltd."
    )
    dept_html = (
        f'<div style="margin-top:4px;font-size:13px;color:#faf8f3;">{escape(recipient_department)}</div>'
        if show_department and recipient_department
        else ""
    )
    html = _wrap_email_layout(
        "Your Secret Santa Partner Has Been Revealed!",
        f"<p>Dear <strong>{escape(employee_name)}</strong>,</p>"
        "<p>The Christmas magic has begun! You have been assigned as the Secret Santa for:</p>"
        f'<div style="margin:20px 0;padding:18px;background:#0b3b24;color:#ffffff;border-radius:12px;text-align:center;border:2px solid #d4af37;">'
        f'<div style="font-size:22px;font-weight:800;color:#e8c868;">{escape(recipient_name)}</div>{dept_html}</div>'
        f'<p style="font-size:13px;color:#4f665a;"><strong>Venue:</strong> {escape(venue)}</p>',
    )
    return {"subject": subject, "text": text, "html": html}
