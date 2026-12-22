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

        # Admin can inspect before Secret Partners (v1) and restore back to v1
        assign_meta = adm.get(f"/api/admin/events/{event.id}/assignments?version=1").json()
        self.assertEqual(assign_meta["previousVersion"], 1)
        self.assertEqual(len(assign_meta["availableVersions"]), 2)
        aarav_prev = next(
            p["recipient"]["fullName"]
            for p in assign_meta["previewAssignments"]
            if p["giver"]["fullName"] == "Aarav Menon"
        )
        self.assertEqual(aarav_prev, first_partner)

        emp_rows = adm.get("/api/admin/employees?q=Aarav").json()["employees"]
        self.assertEqual(emp_rows[0]["beforeSecretPartner"]["fullName"], first_partner)

        restore_res = adm.post(
            f"/api/admin/events/{event.id}/restore-draw",
            data=json.dumps({"version": 1, "resetSpins": False}),
            content_type="application/json",
        )
        self.assertEqual(restore_res.status_code, 200)
        ss_restored = emp.get("/api/employee/secret-santa").json()
        self.assertTrue(ss_restored["hasSpun"])
        self.assertEqual(ss_restored["recipient"]["fullName"], first_partner)

        # Latecomer / post-finalization registration: assign ONLY newly registered employees without changing locked partners
        late1 = Client()
        late1.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Late Joiner One",
                    "email": "late1@example.com",
                    "phone": "9000000001",
                    "batch": "Intern Batch 4",
                    "gender": "Male",
                    "password": "1111",
                }
            ),
            content_type="application/json",
        )
        # Only 1 unassigned -> 400
        self.assertEqual(adm.post(f"/api/admin/events/{event.id}/assign-new").status_code, 400)

        late2 = Client()
        late2.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Late Joiner Two",
                    "email": "late2@example.com",
                    "phone": "9000000002",
                    "batch": "Intern Batch 4",
                    "gender": "Female",
                    "password": "2222",
                }
            ),
            content_type="application/json",
        )
        assign_new_res = adm.post(f"/api/admin/events/{event.id}/assign-new")
        self.assertEqual(assign_new_res.status_code, 200)
        self.assertEqual(assign_new_res.json()["addedCount"], 2)

        # Existing spun employee Aarav still has exact same locked partner & spin status
        aarav_still = emp.get("/api/employee/secret-santa").json()
        self.assertTrue(aarav_still["hasSpun"])
        self.assertEqual(aarav_still["recipient"]["fullName"], first_partner)

        # New joiners spin strictly among themselves
        late1_spin = late1.post("/api/employee/secret-santa").json()
        self.assertTrue(late1_spin["ok"])
        self.assertEqual(late1_spin["targetName"], "Late Joiner Two")
        late2_spin = late2.post("/api/employee/secret-santa").json()
        self.assertTrue(late2_spin["ok"])
        self.assertEqual(late2_spin["targetName"], "Late Joiner One")

        # Running Spin Again after restoring v1 creates v3 cleanly without version collision
        respin_v3 = adm.post(f"/api/admin/events/{event.id}/reset-spins")
        self.assertEqual(respin_v3.status_code, 200)
        self.assertEqual(respin_v3.json()["version"], 3)

        # Simulate Render v5 Spin Again and verify 0005 migration undoes v5 back to v4
        import importlib
        from django.apps import apps as django_apps

        adm.post(f"/api/admin/events/{event.id}/reset-spins")  # v4
        adm.post(f"/api/admin/events/{event.id}/reset-spins")  # v5
        event.refresh_from_db()
        self.assertEqual(event.active_assignment_version, 5)
        mig0005 = importlib.import_module("secret_santa.migrations.0005_undo_render_v5_to_v4")
        mig0005.undo_v5_spin_again(django_apps, None)
        event.refresh_from_db()
        self.assertEqual(event.active_assignment_version, 4)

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

    def test_complete_application_end_to_end(self):
        c = Client(enforce_csrf_checks=True)
        # Fetch CSRF token from home page & test current event API
        home_res = c.get("/")
        self.assertEqual(home_res.status_code, 200)
        self.assertEqual(c.get("/api/events/current").status_code, 200)
        csrf = c.cookies["csrftoken"].value

        # Register 2 new employees via full form payload (Name, Email, Phone, Batch, Gender, 4-digit PIN)
        reg1 = c.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Thejas Bj",
                    "email": "thejas@example.com",
                    "phone": "+91 82174 64429",
                    "batch": "Intern Batch 1",
                    "gender": "Male",
                    "password": "1234",
                }
            ),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(reg1.status_code, 201)

        # Wishlist & profile endpoints work for registered employee
        wish = c.put(
            "/api/employee/wishlist",
            data=json.dumps({"giftPreferences": "Coffee beans", "notes": "No nuts"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        )
        self.assertEqual(wish.status_code, 200)
        self.assertEqual(c.get("/api/employee/wishlist").json()["wishlist"]["giftPreferences"], "Coffee beans")

        # Forgot + Reset 4-digit PIN flow
        fp = c.post(
            "/api/auth/forgot-password",
            data=json.dumps({"email": "thejas@example.com"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        )
        self.assertEqual(fp.status_code, 200)
        code = fp.json().get("previewCode")
        self.assertTrue(code)
        rp = c.post(
            "/api/auth/reset-password",
            data=json.dumps(
                {
                    "email": "thejas@example.com",
                    "code": code,
                    "newPassword": "4567",
                    "confirmPassword": "4567",
                }
            ),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        )
        self.assertEqual(rp.status_code, 200)

        # Log out and sign back in with 10-digit phone + new 4-digit PIN
        c.post("/api/auth/logout", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)
        login_new = c.post(
            "/api/auth/login",
            data=json.dumps({"identifier": "8217464429", "password": "4567"}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        )
        self.assertEqual(login_new.status_code, 200)

        # Register 2nd employee
        c2 = Client()
        c2.post(
            "/api/auth/register",
            data=json.dumps(
                {
                    "fullName": "Ananya Rao",
                    "email": "ananya@example.com",
                    "phone": "9988776655",
                    "batch": "Developer Team",
                    "gender": "Female",
                    "password": "2468",
                }
            ),
            content_type="application/json",
        )

        # Admin portal endpoints: login, search by phone/batch, CSV import & export, edit duplicate guard
        adm = Client()
        self.assertEqual(
            adm.post(
                "/api/admin/login",
                data=json.dumps({"email": "admin@kaizentrix.com", "password": "Admin@KGS2026!"}),
                content_type="application/json",
            ).status_code,
            200,
        )
        self.assertEqual(adm.get("/admin").status_code, 200)
        by_phone = adm.get("/api/admin/employees?q=82174").json()["employees"]
        self.assertTrue(any(e["fullName"] == "Thejas Bj" and e["batch"] == "Intern Batch 1" and e["gender"] == "Male" for e in by_phone))

        by_batch = adm.get("/api/admin/employees?department=Intern+Batch+1").json()["employees"]
        self.assertTrue(any(e["fullName"] == "Thejas Bj" for e in by_batch))

        imp = adm.post(
            "/api/admin/employees/import",
            data=json.dumps(
                {
                    "csvText": "employee_code,full_name,email,phone,batch,gender\nKGS901,Ravi Kumar,ravi@example.com,9123456780,Intern Batch 2,Male"
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(imp.status_code, 200)
        self.assertEqual(imp.json()["imported"], 1)

        # Admin portal hides Secret Partner columns by default and renders Show/Hide buttons
        admin_html = adm.get("/admin").content.decode("utf-8")
        self.assertIn('id="th-emp-partner" class="hidden', admin_html)
        self.assertIn('id="th-rep-partner" class="hidden', admin_html)
        self.assertIn('id="btn-toggle-emp-partners"', admin_html)
        self.assertIn('id="btn-toggle-report-partners"', admin_html)

        # Row Delete endpoint deletes an individual employee cleanly
        ravi_id = adm.get("/api/admin/employees?q=ravi@example.com").json()["employees"][0]["id"]
        del_res = adm.delete(f"/api/admin/employees/{ravi_id}")
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(len(adm.get("/api/admin/employees?q=ravi@example.com").json()["employees"]), 0)

        # Duplicate email edit returns 409 instead of 500
        thejas_id = next(e["id"] for e in by_phone if e["fullName"] == "Thejas Bj")
        dup_patch = adm.patch(
            f"/api/admin/employees/{thejas_id}",
            data=json.dumps({"email": "ananya@example.com"}),
            content_type="application/json",
        )
        self.assertEqual(dup_patch.status_code, 409)

        # Generate, finalize, activate spinner, and verify Thejas sees Ananya's batch & gender on spin
        event = Event.objects.get(event_year=2026)
        adm.post(f"/api/admin/events/{event.id}/generate", data=json.dumps({"autoClose": True}), content_type="application/json")
        adm.patch(f"/api/admin/events/{event.id}", data=json.dumps({"spinnerMode": "ACTIVE_NOW"}), content_type="application/json")

        # Preview edit partner works
        assigns = adm.get(f"/api/admin/events/{event.id}/assignments").json()["assignments"]
        first_a = assigns[0]
        alt_id = next(a["giverId"] for a in assigns if a["giverId"] != first_a["giverId"] and a["giverId"] != first_a["recipientId"])
        prev = adm.post(
            f"/api/admin/events/{event.id}/assignments/preview-edit",
            data=json.dumps({"giverId": first_a["giverId"], "newRecipientId": alt_id}),
            content_type="application/json",
        )
        self.assertEqual(prev.status_code, 200)

        # Reassign Thejas Bj -> Ananya Rao to also verify PATCH edit-partner + deterministic Batch/Gender
        ananya_id = adm.get("/api/admin/employees?q=ananya@example.com").json()["employees"][0]["id"]
        if next(a["recipientId"] for a in assigns if a["giverId"] == thejas_id) != ananya_id:
            ep = adm.patch(
                f"/api/admin/events/{event.id}/assignments/{thejas_id}",
                data=json.dumps({"newRecipientId": ananya_id, "reason": "Verify deterministic spin target"}),
                content_type="application/json",
            )
            self.assertEqual(ep.status_code, 200)

        # Thejas spins and sees Ananya's batch & gender
        spin_res = c.post(
            "/api/employee/secret-santa",
            HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
        ).json()
        self.assertTrue(spin_res["ok"])
        self.assertEqual(spin_res["targetName"], "Ananya Rao")
        self.assertEqual(spin_res["recipient"]["batch"], "Developer Team")
        self.assertEqual(spin_res["recipient"]["gender"], "Female")

        # Employees & Reports CSV export work cleanly
        self.assertEqual(adm.get("/api/admin/employees/export").status_code, 200)
        rep_csv = adm.get("/api/admin/reports/export").content.decode("utf-8")
        self.assertIn("Batch / Department", rep_csv)
        self.assertIn("Gender", rep_csv)
