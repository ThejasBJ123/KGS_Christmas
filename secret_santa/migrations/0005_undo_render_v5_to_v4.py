from django.db import migrations


def undo_v5_spin_again(apps, schema_editor):
    Event = apps.get_model("secret_santa", "Event")
    Assignment = apps.get_model("secret_santa", "Assignment")
    AssignmentHistory = apps.get_model("secret_santa", "AssignmentHistory")

    for ev in Event.objects.filter(event_year=2026, active_assignment_version=5):
        has_v4 = Assignment.objects.filter(event=ev, assignment_version=4).exists()
        latest_hist = (
            AssignmentHistory.objects.filter(event=ev).order_by("-created_at").first()
        )
        if (
            has_v4
            and latest_hist
            and latest_hist.action_type == "REGENERATE"
            and latest_hist.assignment_version == 5
        ):
            keep_finalized = ev.status in ("FINALIZED", "COMPLETED")
            Assignment.objects.filter(event=ev, assignment_version=4).update(
                is_finalized=keep_finalized
            )
            Assignment.objects.filter(event=ev, assignment_version=5).delete()
            latest_hist.delete()
            ev.active_assignment_version = 4
            ev.save(update_fields=["active_assignment_version", "updated_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("secret_santa", "0004_update_event_venue_and_budget"),
    ]

    operations = [
        migrations.RunPython(undo_v5_spin_again, migrations.RunPython.noop),
    ]
