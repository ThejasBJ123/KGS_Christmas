import json
from datetime import timedelta
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone
from secret_santa.models import Event


class EndToEndFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data", with_demo=True)

    def test_public_pages_and_auth_guards(self):
        c = Client()
        self.assertEqual(c.get("/health").status_code, 200)
        self.assertEqual(c.get("/").status_code, 200)
        self.assertEqual(c.get("/register").status_code, 200)
        self.assertEqual(c.get("/login").status_code, 200)
        self.assertEqual(c.get("/forgot-password").status_code, 200)
        self.assertEqual(c.get("/admin/login").status_code, 200)
        self.assertEqual(c.get("/api/employee/secret-santa").status_code, 401)
        self.assertEqual(c.get("/api/admin/dashboard").status_code, 401)

    def test_five_field_direct_registration_and_login(self):
        c = Client()
        # Reject invalid non-4-digit password
        bad_pw = c.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Kuldeep Sharma",
                    "email": "kuldeep@gmail.com",
                    "phone": "+918217464429",
                    "batch": "Intern Batch 1",
                    "gender": "Male",
                    "password": "abc",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(bad_pw.status_code, 400)

        # Valid registration (Name, Email, Phone, Batch, Gender, 4-digit PIN)
        res = c.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Kuldeep Sharma",
                    "email": "kuldeep@gmail.com",
                    "phone": "+918217464429",
                    "batch": "Intern Batch 1",
                    "gender": "Male",
                    "password": "1234",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertFalse(body["requiresVerification"])
        self.assertEqual(body["user"]["email"], "kuldeep@gmail.com")
        self.assertEqual(body["user"]["batch"], "Intern Batch 1")
        self.assertEqual(body["user"]["gender"], "Male")
        self.assertEqual(c.get("/dashboard").status_code, 200)

        # Duplicate phone rejected with 409
        dup = c.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Another User",
                    "email": "another@gmail.com",
                    "phone": "8217464429",
                    "batch": "Developer Team",
                    "gender": "Female",
                    "password": "5678",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(dup.status_code, 409)

        # Login with 10-digit phone number + 4-digit PIN
        c.post("/api/auth/logout")
        login_phone = c.post(
            "/api/auth/login",
            data=json.dumps({"identifier": "8217464429", "password": "1234"}),
            content_type="application/json",
        )
        self.assertEqual(login_phone.status_code, 200)
        self.assertEqual(c.get("/dashboard").status_code, 200)

        # Login with email + 4-digit PIN
        c.post("/api/auth/logout")
        login_email = c.post(
            "/api/auth/login",
            data=json.dumps({"identifier": "Kuldeep@Gmail.com", "password": "1234"}),
            content_type="application/json",
        )
        self.assertEqual(login_email.status_code, 200)
        self.assertEqual(c.get("/dashboard").status_code, 200)

        # Register second employee with Email + Phone + Batch + Gender + 4-digit PIN
        c2 = Client()
        res2 = c2.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Priya Nair",
                    "email": "priya@gmail.com",
                    "phone": "+919876543210",
                    "batch": "Company Staff",
                    "gender": "Female",
                    "password": "4321",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(res2.status_code, 201)

    def test_admin_assign_activate_spin_and_spin_again_no_repeat(self):
        adm = Client()
        login_res = adm.post(
            "/api/admin/login",
            data=json.dumps(
                {"email": "admin@kaizentrix.com", "password": "Admin@KGS2026!"}
            ),
            content_type="application/json",
        )
        self.assertEqual(login_res.status_code, 200)

        event = Event.objects.get(event_year=2026)

        # Auto-assign Secret Partners (one-click)
        gen_res = adm.post(
            f"/api/admin/events/{event.id}/generate",
            data=json.dumps({"autoClose": True}),
            content_type="application/json",
        )
        self.assertEqual(gen_res.status_code, 200)

        # Activate Spinner Now (auto-finalizes draft draw)
        act_res = adm.patch(
            f"/api/admin/events/{event.id}",
            data=json.dumps({"spinnerMode": "ACTIVE_NOW"}),
            content_type="application/json",
        )
        self.assertEqual(act_res.status_code, 200)
        self.assertEqual(act_res.json()["event"]["status"], "FINALIZED")

        # Employee logs in and checks spinner (own name excluded, recipient hidden)
        emp = Client()
        emp.post(
            "/api/auth/login",
            data=json.dumps(
                {"email": "aarav.menon@kaizentrix.com", "password": "Santa@2026!"}
            ),
            content_type="application/json",
        )
        ss_get = emp.get("/api/employee/secret-santa").json()
        self.assertTrue(ss_get["spinner"]["unlocked"])
        self.assertNotIn("Aarav Menon", ss_get["wheelNames"])
        self.assertNotIn("recipient", ss_get)

        # Employee spins once
        spin1 = emp.post("/api/employee/secret-santa").json()
        self.assertTrue(spin1["ok"])
        self.assertFalse(spin1["alreadySpun"])
        self.assertIn("batch", spin1["recipient"])
        self.assertIn("gender", spin1["recipient"])
        first_partner = spin1["targetName"]
        self.assertNotEqual(first_partner, "Aarav Menon")

        # Repeat spin returns the exact same partner (no repeat spin)
        spin2 = emp.post("/api/employee/secret-santa").json()
        self.assertTrue(spin2["alreadySpun"])
        self.assertEqual(spin2["targetName"], first_partner)

        # Admin clicks Spin Again -> assigns new non-repeating partners and resets spins
        respin = adm.post(f"/api/admin/events/{event.id}/reset-spins")
        self.assertEqual(respin.status_code, 200)
        ss_after = emp.get("/api/employee/secret-santa").json()
        self.assertFalse(ss_after["hasSpun"])

        spin_new = emp.post("/api/employee/secret-santa").json()
        self.assertNotEqual(spin_new["targetName"], first_partner)

        # Report CSV export works
        rep = adm.get("/api/admin/reports/export")
        self.assertEqual(rep.status_code, 200)
        self.assertIn("Secret Partner Name", rep.content.decode("utf-8"))

        # Scheduled future countdown blocks spin with 403
        adm.post(f"/api/admin/events/{event.id}/reset-spins")
        adm.patch(
            f"/api/admin/events/{event.id}",
            data=json.dumps(
                {
                    "spinnerMode": "SCHEDULED",
                    "spinnerUnlockAt": (timezone.now() + timedelta(hours=5)).isoformat(),
                }
            ),
            content_type="application/json",
        )
        blocked_spin = emp.post("/api/employee/secret-santa")
        self.assertEqual(blocked_spin.status_code, 403)

        # Clear All Employees resets even after finalization
        clr = adm.post("/api/admin/employees/clear-all")
        self.assertEqual(clr.status_code, 200)
        self.assertTrue(clr.json()["ok"])
        event.refresh_from_db()
        self.assertEqual(event.status, "REGISTRATION_OPEN")
        self.assertEqual(event.active_assignment_version, 0)
