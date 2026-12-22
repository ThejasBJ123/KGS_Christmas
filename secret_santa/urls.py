from django.urls import re_path
from . import views_admin, views_employee, views_public


def opt_path(route: str, view, name: str):
    if not route:
        return re_path(r"^$", view, name=name)
    return re_path(rf"^{route}/?$", view, name=name)


urlpatterns = [
    # Pages
    opt_path("", views_public.home_view, "home"),
    opt_path("register", views_public.register_page_view, "register"),
    opt_path("login", views_public.login_page_view, "login"),
    opt_path("forgot-password", views_public.forgot_password_page_view, "forgot_password"),
    opt_path("dashboard", views_employee.employee_dashboard_view, "employee_dashboard"),
    opt_path("admin/login", views_public.admin_login_page_view, "admin_login"),
    opt_path("admin", views_admin.admin_portal_view, "admin_portal"),
    # Public & Auth APIs
    opt_path("health", views_public.api_health, "health"),
    opt_path("api/events/current", views_public.api_events_current, "api_events_current"),
    opt_path("api/auth/register", views_public.api_register, "api_register"),
    opt_path("api/auth/verify-email", views_public.api_verify_email, "api_verify_email"),
    opt_path(
        "api/auth/resend-verification",
        views_public.api_resend_verification,
        "api_resend_verification",
    ),
    opt_path("api/auth/login", views_public.api_login, "api_login"),
    opt_path("api/auth/logout", views_public.api_logout, "api_logout"),
    opt_path("api/auth/forgot-password", views_public.api_forgot_password, "api_forgot_password"),
    opt_path("api/auth/reset-password", views_public.api_reset_password, "api_reset_password"),
    opt_path("api/admin/login", views_public.api_admin_login, "api_admin_login"),
    # Employee APIs
    opt_path(
        "api/employee/secret-santa",
        views_employee.api_employee_secret_santa,
        "api_employee_secret_santa",
    ),
    opt_path(
        "api/employee/profile",
        views_employee.api_employee_profile,
        "api_employee_profile",
    ),
    opt_path(
        "api/employee/wishlist",
        views_employee.api_employee_wishlist,
        "api_employee_wishlist",
    ),
    # Admin APIs
    opt_path("api/admin/dashboard", views_admin.api_admin_dashboard, "api_admin_dashboard"),
    opt_path("api/admin/employees", views_admin.api_admin_employees, "api_admin_employees"),
    opt_path(
        "api/admin/employees/import",
        views_admin.api_admin_employees_import,
        "api_admin_employees_import",
    ),
    opt_path(
        "api/admin/employees/clear-all",
        views_admin.api_admin_employees_clear_all,
        "api_admin_employees_clear_all",
    ),
    opt_path(
        "api/admin/employees/export",
        views_admin.api_admin_employees_export,
        "api_admin_employees_export",
    ),
    opt_path(
        "api/admin/employees/(?P<emp_id>\d+)",
        views_admin.api_admin_employee_detail,
        "api_admin_employee_detail",
    ),
    opt_path(
        "api/admin/reports/export",
        views_admin.api_admin_reports_export,
        "api_admin_reports_export",
    ),
    opt_path("api/admin/events", views_admin.api_admin_events, "api_admin_events"),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)",
        views_admin.api_admin_event_detail,
        "api_admin_event_detail",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/generate",
        views_admin.api_admin_event_generate,
        "api_admin_event_generate",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/reset-spins",
        views_admin.api_admin_event_reset_spins,
        "api_admin_event_reset_spins",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/assign-new",
        views_admin.api_admin_event_assign_new,
        "api_admin_event_assign_new",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/restore-draw",
        views_admin.api_admin_event_restore_draw,
        "api_admin_event_restore_draw",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/assignments",
        views_admin.api_admin_event_assignments,
        "api_admin_event_assignments",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/assignments/preview-edit",
        views_admin.api_admin_event_preview_edit,
        "api_admin_event_preview_edit",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/assignments/(?P<giver_id>\d+)",
        views_admin.api_admin_event_edit_partner,
        "api_admin_event_edit_partner",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/finalize",
        views_admin.api_admin_event_finalize,
        "api_admin_event_finalize",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/send-emails",
        views_admin.api_admin_event_send_emails,
        "api_admin_event_send_emails",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/email-logs",
        views_admin.api_admin_event_email_logs,
        "api_admin_event_email_logs",
    ),
    opt_path(
        "api/admin/events/(?P<event_id>\d+)/history",
        views_admin.api_admin_event_history,
        "api_admin_event_history",
    ),
]
