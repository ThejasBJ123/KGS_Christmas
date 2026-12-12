from datetime import datetime, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from secret_santa.auth_utils import hash_secret
from secret_santa.models import (
    AdminAccount,
    Employee,
    Event,
    EventParticipant,
    Wishlist,
)


class Command(BaseCommand):
    help = "Seeds the KGS Secret Santa 2026 admin and event (pass --with-demo for sample employees)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-demo",
            action="store_true",
            help="Also seed sample demo employees and wishlists for testing.",
        )

    def handle(self, *args, **options):
        self.stdout.write("Seeding KGS Secret Santa 2026 Django database...")

        admin_hash = hash_secret("Admin@KGS2026!")

        admin, _ = AdminAccount.objects.get_or_create(
            email="admin@kaizentrix.com",
            defaults={
                "name": "KGS Event Coordinator",
                "password_hash": admin_hash,
                "role": "SUPER_ADMIN",
                "is_active": True,
            },
        )

        event = Event.objects.filter(event_year=2026).first()
        if not event:
            event = Event.objects.create(
                event_name="KGS Secret Santa 2026",
                event_year=2026,
                registration_open_at=datetime.fromisoformat("2026-12-01T09:00:00+05:30"),
                registration_close_at=datetime.fromisoformat("2026-12-20T18:00:00+05:30"),
                celebration_at=datetime.fromisoformat("2026-12-24T16:30:00+05:30"),
                venue="KGS Grand Atrium, 4th Floor, Bengaluru HQ",
                budget_guidance="INR 500 – INR 1,000 (thoughtful, workplace-friendly gifts)",
                instructions=(
                    "1. Register with your details.\n"
                    "2. Verify your email address.\n"
                    "3. Keep your assigned recipient strictly confidential until the gift exchange.\n"
                    "4. Wrap your gift with your recipient's name clearly labeled on the tag."
                ),
                coordinator_contact="People & Culture Team • events@kaizentrix.com • +91 80 4123 7890",
                show_recipient_department=True,
                status="REGISTRATION_OPEN",
                spinner_mode="SCHEDULED",
                spinner_unlock_at=timezone.now() + timedelta(days=1),
                is_current=True,
                created_by=admin,
            )

        if not options.get("with_demo"):
            self.stdout.write(
                self.style.SUCCESS(
                    "Seed complete! Admin account and 2026 event ready (no demo employees added)."
                )
            )
            return

        emp_hash = hash_secret("Santa@2026!")
        seed_employees = [
            ("KGS001", "Aarav Menon", "aarav.menon@kaizentrix.com", "+91 98450 11001", "Engineering", "Senior Software Engineer", True, "Specialty filter coffee beans, ergonomic desk mat", "No scented candles please."),
            ("KGS002", "Diya Nair", "diya.nair@kaizentrix.com", "+91 98450 11002", "Product & Design", "Lead Product Designer", True, "Dot-grid notebook, ceramic mug, indoor succulent", "Love warm earthy tones!"),
            ("KGS003", "Rohan Kulkarni", "rohan.kulkarni@kaizentrix.com", "+91 98450 11003", "Engineering", "Platform Architect", True, "Mechanical keyboard keycaps, dark chocolate (70%+)", "Vegetarian snacks only."),
            ("KGS004", "Meera Krishnan", "meera.krishnan@kaizentrix.com", "+91 98450 11004", "People & HR", "People Operations Lead", True, "Assorted herbal teas, cozy winter socks, mystery novel", "Allergic to peanuts."),
            ("KGS005", "Vikramaditya Rao", "vikram.rao@kaizentrix.com", "+91 98450 11005", "Finance & Operations", "Finance Manager", True, "Insulated tumbler, leather cable organizer", "Prefer practical desk accessories."),
            ("KGS006", "Ananya Deshmukh", "ananya.deshmukh@kaizentrix.com", "+91 98450 11006", "Sales & Marketing", "Growth Marketing Specialist", True, "Polaroid photo clips, artisanal hot cocoa mix, tote bag", "Surprise me!"),
            ("KGS007", "Karthik Subramanian", "karthik.s@kaizentrix.com", "+91 98450 11007", "Customer Success", "Customer Success Manager", True, "Card-based board game, French press, fitness bands", ""),
            ("KGS008", "Sneha Chatterjee", "sneha.chatterjee@kaizentrix.com", "+91 98450 11008", "Engineering", "QA Automation Lead", True, "Mini Lego set, pastel sticky notes, matcha green tea", "No mugs please!"),
            ("KGS009", "Siddharth Verma", "siddharth.verma@kaizentrix.com", "+91 98450 11009", "Product & Design", "UX Researcher", False, "", ""),
            ("KGS010", "Priya Iyer", "priya.iyer@kaizentrix.com", "+91 98450 11010", "Engineering", "Frontend Engineer", False, "", ""),
        ]

        now = timezone.now()
        for code, name, email, phone, dept, desig, registered, wish, notes in seed_employees:
            emp, _ = Employee.objects.get_or_create(
                employee_code=code,
                defaults={
                    "full_name": name,
                    "email": email,
                    "phone": phone,
                    "department": dept,
                    "designation": desig,
                    "password_hash": emp_hash if registered else None,
                    "is_approved": True,
                    "is_registered": registered,
                    "is_active": True,
                    "email_verified_at": now if registered else None,
                },
            )
            if registered:
                EventParticipant.objects.get_or_create(
                    event=event,
                    employee=emp,
                    defaults={"participation_status": "CONFIRMED"},
                )
                if wish:
                    Wishlist.objects.get_or_create(
                        event=event,
                        employee=emp,
                        defaults={"gift_preferences": wish, "notes": notes},
                    )

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete! Admin: admin@kaizentrix.com / Admin@KGS2026! | Employee: aarav.menon@kaizentrix.com / Santa@2026!"
            )
        )
