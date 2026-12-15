from django.db import migrations


def update_event_venue_and_budget(apps, schema_editor):
    Event = apps.get_model("secret_santa", "Event")
    Event.objects.filter(event_year=2026).update(
        venue="KGS Office",
        budget_guidance="Min INR 300 (thoughtful, workplace-friendly gifts)",
    )


class Migration(migrations.Migration):

    dependencies = [
        ("secret_santa", "0003_employee_batch_employee_gender_alter_employee_email"),
    ]

    operations = [
        migrations.RunPython(update_event_venue_and_budget, migrations.RunPython.noop),
    ]
