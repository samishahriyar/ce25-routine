from datetime import date

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Course, Section
from apps.accounts.models import User
from apps.core.models import ActivityLog, AppSettings
from apps.routine.constants import current_week_saturday, normalize_requested_week, raw_week_saturday
from apps.routine.models import RoutineChange, RoutineSlot


class WeekBoundaryTests(TestCase):
    def test_saturday_to_wednesday_stays_in_same_week(self):
        # 2026-12-26 is Saturday, 2026-12-30 is Wednesday
        for day in range(26, 31):
            d = date(2026, 12, day)
            self.assertEqual(raw_week_saturday(d), date(2026, 12, 26))

    def test_thursday_and_friday_advance_to_coming_saturday(self):
        # 2026-12-31 is Thursday, 2027-01-01 is Friday -> coming Saturday is 2027-01-02
        self.assertEqual(raw_week_saturday(date(2026, 12, 31)), date(2027, 1, 2))
        self.assertEqual(raw_week_saturday(date(2027, 1, 1)), date(2027, 1, 2))

    def test_before_term_start_clamps_to_week_one(self):
        term_start = date(2027, 1, 9)  # Saturday
        before_term = date(2027, 1, 2)
        self.assertEqual(current_week_saturday(before_term, term_start), date(2027, 1, 9))
        self.assertEqual(normalize_requested_week(date(2026, 12, 26), before_term, term_start), date(2027, 1, 9))
        # Non-Saturday term start snaps to its Sat-Wed week start
        self.assertEqual(current_week_saturday(date(2027, 1, 1), date(2027, 1, 11)), date(2027, 1, 9))


class RoutineApiMilestone1And2Tests(TestCase):
    def setUp(self):
        call_command("seed_sections")
        self.sec_a = Section.objects.get(code="A")
        self.sec_b = Section.objects.get(code="B")
        self.cr = User.objects.create_user(
            username="cr_a1",
            password="StrongTempPassword123!",
            section=self.sec_a,
            subsection=1,
            must_change_password=False,
        )
        self.cr_temp = User.objects.create_user(
            username="cr_b1",
            password="StrongTempPassword123!",
            section=self.sec_b,
            subsection=1,
            must_change_password=True,
        )
        self.superuser = User.objects.create_superuser(
            username="admin_test",
            password="SuperSecretPassword123!",
            email="admin@example.com",
        )
        self.client = APIClient()

    def test_public_reads_and_anonymous_write_blocked(self):
        resp = self.client.get("/api/v1/sections/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([s["code"] for s in resp.data], ["A", "B", "C"])
        # Empty routine initially
        reg = self.client.get("/api/v1/routine/regular/?section=A")
        self.assertEqual(reg.status_code, 200)
        self.assertEqual(reg.data["blocks"], [])
        # Anonymous write rejected
        post = self.client.post("/api/v1/courses/", {"code": "XX 101", "course_type": "theory"}, format="json")
        self.assertIn(post.status_code, (401, 403))

    def test_no_temp_password_gate_and_admin_cannot_set_cr_credentials(self):
        # Even accounts with must_change_password=True are not blocked by a temp-password page
        self.client.force_login(self.cr_temp)
        direct_ok = self.client.post("/api/v1/courses/", {"code": "XX 101", "course_type": "theory"}, format="json")
        self.assertEqual(direct_ok.status_code, 201)

        # Superuser credential-setting and password-reset endpoints are removed
        self.client.force_login(self.superuser)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/admin/cr-users/{self.cr_temp.id}/credentials/",
                {"username": "cr_b1_new", "password": "AssignedPassword99!"},
                format="json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/v1/admin/cr-users/{self.cr_temp.id}/reset-password/").status_code,
            404,
        )

        # Creating a CR requires no password, stores an unusable password, and returns a 5-min onboarding link
        created = self.client.post(
            "/api/v1/admin/cr-users/",
            {"username": "cr_new_slot", "section_code": "A", "subsection": 2},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        new_user = User.objects.get(username="cr_new_slot")
        self.assertFalse(new_user.has_usable_password())
        self.assertIn("magic_link", created.data)
        token = created.data["magic_link"]["path"].rsplit("/", 1)[-1]
        self.client.logout()

        # CR opens link, sets their own password, and DB stores only a one-way pbkdf2_sha256 hash
        redeem = self.client.post("/api/v1/auth/magic-login/", {"token": token}, format="json")
        self.assertEqual(redeem.status_code, 200)
        secret_pw = "CrOwnPrivatePassword456!"
        upd = self.client.post(
            "/api/v1/auth/set-credentials/",
            {"new_password": secret_pw},
            format="json",
        )
        self.assertEqual(upd.status_code, 200)
        new_user.refresh_from_db()
        self.assertTrue(new_user.has_usable_password())
        self.assertTrue(new_user.password.startswith("pbkdf2_sha256$"))
        self.assertNotIn(secret_pw, new_user.password)

    def test_meta_etag_304_and_version_bump(self):
        m1 = self.client.get("/api/v1/meta/")
        self.assertEqual(m1.status_code, 200)
        etag = m1["ETag"]
        m2 = self.client.get("/api/v1/meta/", HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(m2.status_code, 304)

        self.client.force_login(self.cr)
        self.client.post("/api/v1/courses/", {"code": "XX 102", "course_type": "theory"}, format="json")
        m3 = self.client.get("/api/v1/meta/", HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(m3.status_code, 200)
        self.assertGreater(m3.data["resources"]["courses"]["version"], m1.data["resources"]["courses"]["version"])

    def test_course_rename_propagates_and_soft_delete_allows_recreate(self):
        self.client.force_login(self.cr)
        c = self.client.post("/api/v1/courses/", {"code": "TST 101", "title": "Old Title", "course_type": "theory"}, format="json").data
        self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "course": c["id"], "audience": "all", "room": "R1"},
            format="json",
        )
        # Rename via PATCH
        renamed = self.client.patch(
            f"/api/v1/courses/{c['id']}/",
            {"code": "TST 105", "title": "New Title", "version": c["version"]},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200)
        reg = self.client.get("/api/v1/routine/regular/?section=A").data
        self.assertEqual(reg["blocks"][0]["course_code"], "TST 105")
        self.assertEqual(reg["blocks"][0]["course_title"], "New Title")

        # Version conflict returns 409 with current record
        conflict = self.client.patch(
            f"/api/v1/courses/{c['id']}/",
            {"title": "Stale Edit", "version": c["version"]},
            format="json",
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.data["current"]["title"], "New Title")

        # Soft delete & recreate same code
        del_resp = self.client.delete(
            f"/api/v1/courses/{c['id']}/",
            {"version": renamed.data["version"]},
            format="json",
        )
        self.assertEqual(del_resp.status_code, 204)
        recreated = self.client.post("/api/v1/courses/", {"code": "TST 105", "course_type": "theory"}, format="json")
        self.assertEqual(recreated.status_code, 201)

    def test_overlap_rules_and_room_warning(self):
        self.client.force_login(self.cr)
        c1 = Course.objects.create(code="TST 201", course_type="theory")
        c2 = Course.objects.create(code="TST 202", course_type="sessional")

        # Whole section P1
        r1 = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "course": c1.id, "audience": "all", "room": "101"},
            format="json",
        )
        self.assertEqual(r1.status_code, 201)

        # Subsection 1 overlapping whole section -> blocked
        r_block = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "span": 3, "course": c2.id, "audience": "sub1", "room": "L1"},
            format="json",
        )
        self.assertEqual(r_block.status_code, 400)

        # Subsection 1 and Subsection 2 at same time (P4-P6) -> allowed
        s1 = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 4, "course": c2.id, "audience": "sub1", "room": "L1"},
            format="json",
        )
        self.assertEqual(s1.status_code, 201)
        self.assertEqual(s1.data["span"], 3)  # Default sessional span = 3
        self.assertEqual(s1.data["start_time"], "11:00")
        self.assertEqual(s1.data["end_time"], "13:50")

        s2 = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 4, "course": c2.id, "audience": "sub2", "room": "L2"},
            format="json",
        )
        self.assertEqual(s2.status_code, 201)

        # Same room in Section B at same time -> allowed with warning
        r_warn = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "B", "weekday": 0, "start_period": 1, "course": c1.id, "audience": "all", "room": "101"},
            format="json",
        )
        self.assertEqual(r_warn.status_code, 201)
        self.assertTrue(any("101" in w for w in r_warn.data["warnings"]))

    def test_dated_cancel_reschedule_holiday_and_undo(self):
        self.client.force_login(self.cr)
        c1 = Course.objects.create(code="TST 301", course_type="theory")
        slot = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 2, "course": c1.id, "audience": "all", "room": "201"},
            format="json",
        ).data

        # Cancel on Saturday 2026-12-26 only
        ch = self.client.post(
            "/api/v1/routine/changes/",
            {"section": "A", "date": "2026-12-26", "kind": "cancel", "cancelled_slot": slot["id"], "note": "Test cancel"},
            format="json",
        )
        self.assertEqual(ch.status_code, 201)

        week1 = self.client.get("/api/v1/routine/week/?section=A&start=2026-12-26").data
        week2 = self.client.get("/api/v1/routine/week/?section=A&start=2027-01-02").data
        self.assertEqual(week1["days"][0]["blocks"][0]["state"], "cancelled")
        self.assertEqual(week2["days"][0]["blocks"][0]["state"], "unchanged")
        # Regular routine remains untouched
        reg = self.client.get("/api/v1/routine/regular/?section=A").data
        self.assertEqual(reg["blocks"][0]["state"], "regular")

        # Undo via ActivityLog
        log = ActivityLog.objects.filter(model_name="RoutineChange", action="create").first()
        undo_resp = self.client.post(f"/api/v1/activity-log/{log.id}/undo/")
        self.assertEqual(undo_resp.status_code, 200)
        week1_after = self.client.get("/api/v1/routine/week/?section=A&start=2026-12-26").data
        self.assertEqual(week1_after["days"][0]["blocks"][0]["state"], "unchanged")

        # Reschedule links cancel + add
        rs = self.client.post(
            "/api/v1/routine/changes/reschedule/",
            {
                "cancelled_slot": slot["id"],
                "old_date": "2026-12-26",
                "new_date": "2026-12-27",
                "new_start_period": 3,
                "new_room": "202",
            },
            format="json",
        )
        self.assertEqual(rs.status_code, 201)
        self.assertEqual(rs.data["cancel"]["linked_change"], rs.data["add"]["id"])
        week_rs = self.client.get("/api/v1/routine/week/?section=A&start=2026-12-26").data
        self.assertEqual(week_rs["days"][0]["blocks"][0]["state"], "cancelled")
        self.assertEqual(week_rs["days"][1]["blocks"][0]["state"], "added")

        # Cancel whole day on Monday 2026-12-28
        hol = self.client.post(
            "/api/v1/routine/changes/cancel-day/",
            {"section": "A", "date": "2026-12-28", "note": "Holiday"},
            format="json",
        )
        self.assertEqual(hol.status_code, 201)
        week_hol = self.client.get("/api/v1/routine/week/?section=A&start=2026-12-26").data
        self.assertTrue(week_hol["days"][2]["is_holiday"])

    def test_login_rate_limiting(self):
        for _ in range(8):
            r = self.client.post("/api/v1/auth/login/", {"username": "cr_a1", "password": "wrong"}, format="json")
            self.assertEqual(r.status_code, 401)
        blocked = self.client.post("/api/v1/auth/login/", {"username": "cr_a1", "password": "wrong"}, format="json")
        self.assertEqual(blocked.status_code, 429)

    def test_free_slot_finder_respects_changes(self):
        self.client.force_login(self.cr)
        c1 = Course.objects.create(code="TST 401", course_type="theory")
        self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "course": c1.id, "audience": "all"},
            format="json",
        )
        self.client.post(
            "/api/v1/routine/slots/",
            {"section": "B", "weekday": 0, "start_period": 2, "course": c1.id, "audience": "all"},
            format="json",
        )
        res = self.client.get("/api/v1/routine/free-slots/?date=2026-12-26&sections=A,B&min_span=1").data
        free_nums = [p["number"] for p in res["free_periods"]]
        self.assertNotIn(1, free_nums)
        self.assertNotIn(2, free_nums)
        self.assertIn(3, free_nums)
        self.assertIn("Probable.", res["disclaimer"])

    def test_ordinary_label_does_not_block_classes_or_free_slots_or_cts(self):
        self.client.force_login(self.cr)
        c1 = Course.objects.create(code="TST 501", course_type="theory")
        # Add ordinary label "Reserved for CT" on Sat P1
        lbl = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "course": None, "label": "Reserved for CT", "audience": "all"},
            format="json",
        )
        self.assertEqual(lbl.status_code, 201)

        # Free Slot Finder treats ordinary label as free by default and surfaces label note
        res = self.client.get("/api/v1/routine/free-slots/?date=2026-12-26&sections=A&min_span=1").data
        self.assertIn(1, [p["number"] for p in res["free_periods"]])
        self.assertIn("1", res["reserved_labels"])

        # CT at Sat 08:00 does NOT emit a clash warning against "Reserved for CT"
        ct_res = self.client.post(
            "/api/v1/cts/",
            {"course": c1.id, "sections": ["A"], "date": "2026-12-26", "start_time": "08:00"},
            format="json",
        )
        self.assertEqual(ct_res.status_code, 201)
        self.assertEqual(ct_res.data["warnings"], [])

        # Adding a real class over an ordinary label is also allowed (not blocked)
        add_cls = self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": 0, "start_period": 1, "course": c1.id, "audience": "all"},
            format="json",
        )
        self.assertEqual(add_cls.status_code, 201)

    def test_superuser_only_endpoints(self):
        self.client.force_login(self.cr)
        self.assertEqual(self.client.get("/api/v1/admin/cr-users/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/admin/backup/").status_code, 403)

        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get("/api/v1/admin/cr-users/").status_code, 200)
        backup = self.client.get("/api/v1/admin/backup/")
        self.assertEqual(backup.status_code, 200)
        self.assertEqual(backup["Content-Type"], "application/zip")


class MagicLoginLinkTests(TestCase):
    def setUp(self):
        call_command("seed_sections")
        self.sec_a = Section.objects.get(code="A")
        self.cr = User.objects.create_user(
            username="cr_a1",
            password="OldPassword123!",
            section=self.sec_a,
            subsection=1,
            must_change_password=False,
        )
        self.superuser = User.objects.create_superuser(
            username="master_admin",
            password="SuperSecretPassword123!",
            email="master@example.com",
        )
        self.admin_client = APIClient()
        self.cr_old_client = APIClient()
        self.cr_new_client = APIClient()

    def test_permissions_and_targets(self):
        self.cr_old_client.force_login(self.cr)
        res = self.cr_old_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        self.assertEqual(res.status_code, 403)

        self.admin_client.force_login(self.superuser)
        # Cannot generate magic link for superuser
        res_su = self.admin_client.post(f"/api/v1/admin/cr-users/{self.superuser.id}/magic-link/")
        self.assertEqual(res_su.status_code, 404)

    def test_reusable_generation_expiry_revoke_and_handover(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.accounts.models import MagicLoginLink

        # Former CR is already signed in on an older device
        self.assertEqual(
            self.cr_old_client.post(
                "/api/v1/auth/login/",
                {"username": "cr_a1", "password": "OldPassword123!"},
                format="json",
            ).status_code,
            200,
        )
        # Normal password login never allows old-password-free credential reset
        self.assertFalse(self.cr_old_client.get("/api/v1/auth/me/").data["allow_credential_reset"])
        self.assertEqual(
            self.cr_old_client.post("/api/v1/auth/set-credentials/", {"new_password": "SneakyPassword99!"}, format="json").status_code,
            403,
        )

        # Admin generates link #1 with default 5-min expiry, token is hashed in DB (raw token never stored)
        self.admin_client.force_login(self.superuser)
        gen1 = self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        self.assertEqual(gen1.status_code, 201)
        token1 = gen1.data["path"].rsplit("/", 1)[-1]
        self.assertEqual(gen1.data["expires_in_seconds"], 300)
        self.assertEqual(gen1.data["ttl_minutes"], 5)
        self.assertFalse(MagicLoginLink.objects.filter(token_hash=token1).exists())
        self.assertEqual(MagicLoginLink.objects.filter(user=self.cr).count(), 1)

        # Custom expiry validation: 1..1440 allowed, out-of-range/invalid rejected
        for bad_ttl in (0, -5, 1441, "abc", True):
            bad = self.admin_client.post(
                f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/",
                {"expires_in_minutes": bad_ttl},
                format="json",
            )
            self.assertEqual(bad.status_code, 400, f"Expected 400 for ttl={bad_ttl!r}")

        gen_24h = self.admin_client.post(
            f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/",
            {"expires_in_minutes": 1440},
            format="json",
        )
        self.assertEqual(gen_24h.status_code, 201)
        self.assertEqual(gen_24h.data["expires_in_seconds"], 86400)
        self.assertEqual(gen_24h.data["ttl_minutes"], 1440)
        self.assertIn("24 hours", gen_24h.data["detail"])

        # CR users list exposes active_link_expires_at
        listing = self.admin_client.get("/api/v1/admin/cr-users/").data
        row = next(r for r in listing if r["id"] == self.cr.id)
        self.assertIsNotNone(row["active_link_expires_at"])

        # Admin generates link #2 -> link #1 is automatically revoked (reusable generation)
        gen2 = self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        self.assertEqual(gen2.status_code, 201)
        token2 = gen2.data["path"].rsplit("/", 1)[-1]
        self.assertEqual(
            self.cr_new_client.post("/api/v1/auth/magic-login/", {"token": token1}, format="json").status_code,
            410,
        )

        # Explicit revoke invalidates link #2
        rev = self.admin_client.delete(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        self.assertEqual(rev.status_code, 200)
        self.assertEqual(rev.data["revoked_count"], 1)
        self.assertEqual(
            self.cr_new_client.post("/api/v1/auth/magic-login/", {"token": token2}, format="json").status_code,
            410,
        )

        # Expired link is rejected with 410
        gen3 = self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        token3 = gen3.data["path"].rsplit("/", 1)[-1]
        MagicLoginLink.objects.filter(user=self.cr, revoked_at__isnull=True, used_at__isnull=True).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(
            self.cr_new_client.post("/api/v1/auth/magic-login/", {"token": token3}, format="json").status_code,
            410,
        )

        # Link #4 succeeds, works once, grants passwordless credential reset, signs out former CR
        gen4 = self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        token4 = gen4.data["path"].rsplit("/", 1)[-1]
        redeem = self.cr_new_client.post("/api/v1/auth/magic-login/", {"token": token4}, format="json")
        self.assertEqual(redeem.status_code, 200)
        self.assertTrue(redeem.data["authenticated"])
        self.assertTrue(redeem.data["allow_credential_reset"])

        # Replay of link #4 is rejected
        replay = APIClient().post("/api/v1/auth/magic-login/", {"token": token4}, format="json")
        self.assertEqual(replay.status_code, 410)

        # New CR updates username + password WITHOUT entering old password
        upd = self.cr_new_client.post(
            "/api/v1/auth/set-credentials/",
            {"username": "cr_a1_new", "new_password": "BrandNewPassword456!"},
            format="json",
        )
        self.assertEqual(upd.status_code, 200)
        self.assertFalse(upd.data["allow_credential_reset"])
        self.assertEqual(upd.data["user"]["username"], "cr_a1_new")

        # Reset privilege is now cleared; subsequent calls require current password
        self.assertEqual(
            self.cr_new_client.post("/api/v1/auth/set-credentials/", {"new_password": "AnotherPassword789!"}, format="json").status_code,
            403,
        )
        # New CR remains signed in; old CR session is invalidated by password hash change
        self.assertTrue(self.cr_new_client.get("/api/v1/auth/me/").data["authenticated"])
        self.assertFalse(self.cr_old_client.get("/api/v1/auth/me/").data["authenticated"])

        # New credentials work for regular login
        fresh = APIClient()
        self.assertEqual(
            fresh.post(
                "/api/v1/auth/login/",
                {"username": "cr_a1_new", "password": "BrandNewPassword456!"},
                format="json",
            ).status_code,
            200,
        )

        # Deactivating CR revokes any pending link
        gen5 = self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        token5 = gen5.data["path"].rsplit("/", 1)[-1]
        self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/toggle-active/")
        self.assertEqual(
            self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/").status_code,
            400,
        )
        self.assertEqual(
            APIClient().post("/api/v1/auth/magic-login/", {"token": token5}, format="json").status_code,
            410,
        )

    def test_delete_cr_account_keeps_content_and_invalidates_session(self):
        from apps.accounts.models import MagicLoginLink

        # CR creates a course and has an active session + pending magic link
        self.cr_old_client.force_login(self.cr)
        c = self.cr_old_client.post("/api/v1/courses/", {"code": "DEL 101", "course_type": "theory"}, format="json")
        self.assertEqual(c.status_code, 201)

        # Non-superuser cannot delete a CR account
        self.assertEqual(self.cr_old_client.delete(f"/api/v1/admin/cr-users/{self.cr.id}/").status_code, 403)

        self.admin_client.force_login(self.superuser)
        self.admin_client.post(f"/api/v1/admin/cr-users/{self.cr.id}/magic-link/")
        # Superuser cannot delete a superuser account through this endpoint
        self.assertEqual(self.admin_client.delete(f"/api/v1/admin/cr-users/{self.superuser.id}/").status_code, 404)

        deleted = self.admin_client.delete(f"/api/v1/admin/cr-users/{self.cr.id}/")
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(User.objects.filter(pk=self.cr.id).exists())
        self.assertFalse(MagicLoginLink.objects.filter(user_id=self.cr.id).exists())
        # Old CR session is immediately invalidated
        self.assertFalse(self.cr_old_client.get("/api/v1/auth/me/").data["authenticated"])
        # Created course stays intact with created_by=None
        course = Course.objects.get(code="DEL 101")
        self.assertIsNone(course.created_by)


class VisitorAnalyticsTests(TestCase):
    def setUp(self):
        call_command("seed_sections")
        self.sec_a = Section.objects.get(code="A")
        self.cr = User.objects.create_user(
            username="cr_a1",
            password="StrongTempPassword123!",
            section=self.sec_a,
            subsection=1,
            must_change_password=False,
        )
        self.superuser = User.objects.create_superuser(
            username="stats_admin",
            password="SuperSecretPassword123!",
            email="stats@example.com",
        )
        self.client = APIClient()

    def test_unique_device_tracking_and_superuser_only_stats(self):
        from datetime import timedelta

        from apps.core.models import DailyTraffic, UniqueVisitor
        from apps.core.utils import now_dhaka

        # Seed a prior day's hits to confirm daily_hits vs total_hits separation
        yesterday = now_dhaka().date() - timedelta(days=1)
        DailyTraffic.objects.create(date=yesterday, hits=5)

        # Invalid visitor_id rejected
        self.assertEqual(
            self.client.post("/api/v1/analytics/visit/", {"visitor_id": "short"}, format="json").status_code,
            400,
        )

        # Device 1: 2 sessions (one omitted is_session defaults True) + 1 in-session page hit (is_session=False)
        dev1 = "device-uuid-11111111-aaaa-bbbb-cccc"
        r1 = self.client.post("/api/v1/analytics/visit/", {"visitor_id": dev1}, format="json")
        r2 = self.client.post(
            "/api/v1/analytics/visit/", {"visitor_id": dev1, "is_session": True}, format="json"
        )
        r3 = self.client.post(
            "/api/v1/analytics/visit/", {"visitor_id": dev1, "is_session": False}, format="json"
        )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r3.status_code, 200)
        self.assertFalse(UniqueVisitor.objects.filter(device_hash=dev1).exists())

        # Device 2 visits once -> 2 unique devices, 3 sessions, 4 daily hits, 9 total hits
        dev2 = "device-uuid-22222222-dddd-eeee-ffff"
        r4 = self.client.post(
            "/api/v1/analytics/visit/", {"visitor_id": dev2, "is_session": True}, format="json"
        )
        self.assertEqual(r4.status_code, 201)

        # Public & CR cannot read stats
        self.assertIn(self.client.get("/api/v1/admin/stats/").status_code, (401, 403))
        self.client.force_login(self.cr)
        self.assertEqual(self.client.get("/api/v1/admin/stats/").status_code, 403)

        # Superuser gets exact 4 counts
        self.client.force_login(self.superuser)
        stats = self.client.get("/api/v1/admin/stats/")
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(
            stats.data,
            {
                "unique_devices": 2,
                "total_sessions": 3,
                "daily_hits": 4,
                "total_hits": 9,
            },
        )

    def test_clear_activity_log_superuser_only(self):
        from apps.core.models import ActivityLog

        ActivityLog.objects.create(
            user=self.cr,
            action="create",
            model_name="RoutineSlot",
            object_id="1",
            summary="Added test slot",
        )
        ActivityLog.objects.create(
            user=self.superuser,
            action="settings",
            model_name="AppSettings",
            object_id="1",
            summary="Updated settings",
        )

        # Public & CR cannot clear activity log
        self.assertIn(self.client.delete("/api/v1/admin/activity-log/clear/").status_code, (401, 403))
        self.client.force_login(self.cr)
        self.assertEqual(self.client.delete("/api/v1/admin/activity-log/clear/").status_code, 403)
        self.assertEqual(ActivityLog.objects.count(), 2)

        # Superuser can clear all entries
        self.client.force_login(self.superuser)
        res = self.client.delete("/api/v1/admin/activity-log/clear/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data, {"ok": True, "deleted": 2})
        self.assertEqual(ActivityLog.objects.count(), 0)
