EVENT_STATUSES = [
    "DRAFT",
    "REGISTRATION_OPEN",
    "REGISTRATION_CLOSED",
    "DRAW_GENERATED",
    "FINALIZED",
    "COMPLETED",
]

EVENT_STATUS_LABELS = {
    "DRAFT": "Draft",
    "REGISTRATION_OPEN": "Registration Open",
    "REGISTRATION_CLOSED": "Registration Closed",
    "DRAW_GENERATED": "Draw Generated",
    "FINALIZED": "Finalized",
    "COMPLETED": "Completed",
}

SPINNER_MODES = ["LOCKED", "SCHEDULED", "ACTIVE_NOW"]

SPINNER_MODE_LABELS = {
    "LOCKED": "Locked by Admin",
    "SCHEDULED": "Countdown Scheduled",
    "ACTIVE_NOW": "Active Now",
}

PARTICIPATION_STATUSES = ["REGISTERED", "CONFIRMED", "WITHDRAWN"]

EMAIL_TYPES = ["VERIFICATION", "PASSWORD_RESET", "REVEAL", "REASSIGNMENT"]

DELIVERY_STATUSES = ["PENDING", "SENT", "FAILED"]

HISTORY_ACTIONS = [
    "GENERATE",
    "REGENERATE",
    "EDIT",
    "FINALIZE",
    "POST_FINALIZE_REASSIGN",
    "RESET_SPIN",
]

BATCHES = [
    "Intern Batch 1",
    "Intern Batch 2",
    "Intern Batch 3",
    "Intern Batch 4",
    "Developer Team",
    "Company Staff",
]

GENDERS = ["Male", "Female"]

DEPARTMENTS = [
    *BATCHES,
    "Engineering",
    "Product & Design",
    "People & HR",
    "Finance & Operations",
    "Sales & Marketing",
    "Customer Success",
    "General",
]
