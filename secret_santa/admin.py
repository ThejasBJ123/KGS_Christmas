from django.contrib import admin
from .models import (
    AdminAccount,
    Assignment,
    AssignmentHistory,
    EmailLog,
    Employee,
    Event,
    EventParticipant,
    Wishlist,
)

admin.site.register(AdminAccount)
admin.site.register(Employee)
admin.site.register(Event)
admin.site.register(EventParticipant)
admin.site.register(Assignment)
admin.site.register(Wishlist)
admin.site.register(EmailLog)
admin.site.register(AssignmentHistory)
