from django.db import models
from django.db.models import F, Q


class AdminAccount(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    password_hash = models.CharField(max_length=255)
    role = models.CharField(max_length=40, default="EVENT_ADMIN")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "admins"
        ordering = ["email"]

    def __str__(self) -> str:
        return f"{self.name} ({self.email})"


class Employee(models.Model):
    employee_code = models.CharField(max_length=32, unique=True)
    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=30, blank=True, default="")
    batch = models.CharField(max_length=80, blank=True, default="")
    gender = models.CharField(max_length=20, blank=True, default="")
    department = models.CharField(max_length=80, default="General")
    designation = models.CharField(max_length=80, default="Participant")
    password_hash = models.CharField(max_length=255, null=True, blank=True)
    is_approved = models.BooleanField(default=True)
    is_registered = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    verification_code_hash = models.CharField(max_length=255, null=True, blank=True)
    verification_expires_at = models.DateTimeField(null=True, blank=True)
    reset_token_hash = models.CharField(max_length=255, null=True, blank=True)
    reset_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "employees"
        ordering = ["employee_code"]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.employee_code})"


class Event(models.Model):
    event_name = models.CharField(max_length=140)
    event_year = models.IntegerField()
    registration_open_at = models.DateTimeField()
    registration_close_at = models.DateTimeField()
    celebration_at = models.DateTimeField()
    venue = models.CharField(max_length=200)
    instructions = models.TextField(blank=True, default="")
    budget_guidance = models.CharField(max_length=300, blank=True, default="")
    coordinator_contact = models.CharField(max_length=300, blank=True, default="")
    show_recipient_department = models.BooleanField(default=True)
    status = models.CharField(max_length=40, default="DRAFT")
    spinner_mode = models.CharField(max_length=30, default="SCHEDULED")
    spinner_unlock_at = models.DateTimeField(null=True, blank=True)
    active_assignment_version = models.IntegerField(default=0)
    is_current = models.BooleanField(default=False)
    finalized_at = models.DateTimeField(null=True, blank=True)
    finalized_by = models.ForeignKey(
        AdminAccount,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="finalized_events",
    )
    created_by = models.ForeignKey(
        AdminAccount,
        on_delete=models.PROTECT,
        related_name="created_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "events"
        ordering = ["-event_year", "-created_at"]

    def __str__(self) -> str:
        return f"{self.event_name} ({self.event_year})"


class EventParticipant(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="participants"
    )
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="participations"
    )
    participation_status = models.CharField(max_length=30, default="CONFIRMED")
    draw_number = models.IntegerField(null=True, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_participants"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "employee"], name="uniq_event_participant"
            )
        ]


class Assignment(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="assignments"
    )
    giver = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="given_pairs"
    )
    recipient = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="received_pairs"
    )
    assignment_version = models.IntegerField()
    is_finalized = models.BooleanField(default=False)
    revealed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "assignments"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "assignment_version", "giver"],
                name="uniq_event_version_giver",
            ),
            models.UniqueConstraint(
                fields=["event", "assignment_version", "recipient"],
                name="uniq_event_version_recipient",
            ),
            models.CheckConstraint(
                condition=~Q(giver=F("recipient")),
                name="chk_no_self_assignment",
            ),
        ]


class Wishlist(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="wishlists"
    )
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="wishlists"
    )
    gift_preferences = models.TextField(blank=True, default="")
    notes = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "wishlists"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "employee"], name="uniq_event_wishlist"
            )
        ]


class EmailLog(models.Model):
    event = models.ForeignKey(
        Event,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="email_logs",
    )
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="email_logs"
    )
    recipient_email = models.EmailField()
    email_type = models.CharField(max_length=40)
    subject = models.CharField(max_length=255, blank=True, default="")
    body_preview = models.TextField(blank=True, default="")
    delivery_status = models.CharField(max_length=20, default="PENDING")
    provider_message_id = models.CharField(max_length=255, null=True, blank=True)
    retry_count = models.IntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "email_logs"
        ordering = ["-updated_at"]


class AssignmentHistory(models.Model):
    event = models.ForeignKey(
        Event, on_delete=models.CASCADE, related_name="assignment_history"
    )
    admin = models.ForeignKey(
        AdminAccount, on_delete=models.PROTECT, related_name="assignment_history"
    )
    action_type = models.CharField(max_length=40)
    assignment_version = models.IntegerField()
    giver = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="history_as_giver",
    )
    old_recipient = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="history_as_old_recipient",
    )
    new_recipient = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="history_as_new_recipient",
    )
    change_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "assignment_history"
        ordering = ["-created_at"]
