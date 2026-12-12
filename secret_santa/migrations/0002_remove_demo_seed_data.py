from django.db import migrations

DEMO_EMAILS = [
    "aarav.menon@kaizentrix.com",
    "diya.nair@kaizentrix.com",
    "rohan.kulkarni@kaizentrix.com",
    "meera.krishnan@kaizentrix.com",
    "vikram.rao@kaizentrix.com",
    "ananya.deshmukh@kaizentrix.com",
    "karthik.s@kaizentrix.com",
    "sneha.chatterjee@kaizentrix.com",
    "siddharth.verma@kaizentrix.com",
    "priya.iyer@kaizentrix.com",
]


def remove_demo_data(apps, schema_editor):
    Employee = apps.get_model("secret_santa", "Employee")
    Event = apps.get_model("secret_santa", "Event")
    Employee.objects.filter(email__in=DEMO_EMAILS).delete()
    if not Employee.objects.exists():
        Event.objects.filter(event_year=2026).update(
            status="REGISTRATION_OPEN",
            active_assignment_version=0,
            finalized_at=None,
            finalized_by=None,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("secret_santa", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(remove_demo_data, migrations.RunPython.noop),
    ]
