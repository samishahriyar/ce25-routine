from datetime import date, time, timedelta
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Course, Section
from apps.accounts.models import User
from apps.core.utils import now_dhaka
from apps.notices.models import CT, Notice
from apps.notices.services import is_ct_past
from apps.push.models import PushDevice
from apps.push.services import PushSendError, build_topic_condition


class NoticesCTAndPushTests(TestCase):
    def setUp(self):
        call_command("seed_sections")
        self.sec_a = Section.objects.get(code="A")
        self.sec_b = Section.objects.get(code="B")
        self.sec_c = Section.objects.get(code="C")
        self.course = Course.objects.create(code="TST 111", title="Test Structures", course_type="theory")
        self.cr = User.objects.create_user(
            username="cr_a1",
            password="StrongTempPassword123!",
            section=self.sec_a,
            subsection=1,
            must_change_password=False,
        )
        self.client = APIClient()

    def test_ct_shared_across_two_sections_only_and_clash_warning(self):
        self.client.force_login(self.cr)
        future_date = now_dhaka().date() + timedelta(days=5)
        # Ensure not Thu/Fri
        while future_date.weekday() in (3, 4):
            future_date += timedelta(days=1)
        grid_wd = (future_date.weekday() + 2) % 7
        self.client.post(
            "/api/v1/routine/slots/",
            {"section": "A", "weekday": grid_wd, "start_period": 2, "course": self.course.id, "audience": "all"},
            format="json",
        )

        # CT for A and B at 09:00 (clashes with A's P2)
        created = self.client.post(
            "/api/v1/cts/",
            {
                "course": self.course.id,
                "sections": ["A", "B"],
                "date": future_date.isoformat(),
                "start_time": "09:00",
                "room": "301",
                "syllabus": "Ch 1-2",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertTrue(len(created.data["warnings"]) >= 1)
        self.assertEqual(created.data["effective_duration_minutes"], 30)  # Locked 30-min default

        # Visible to A and B, NOT C
        a_cts = self.client.get("/api/v1/cts/?section=A&scope=upcoming").data
        b_cts = self.client.get("/api/v1/cts/?section=B&scope=upcoming").data
        c_cts = self.client.get("/api/v1/cts/?section=C&scope=upcoming").data
        self.assertEqual(len(a_cts), 1)
        self.assertEqual(len(b_cts), 1)
        self.assertEqual(len(c_cts), 0)

        # Also appears on week merge for A and B
        week_a = self.client.get(f"/api/v1/routine/week/?section=A&start={future_date.isoformat()}").data
        has_ct_a = any(len(d["cts"]) == 1 for d in week_a["days"])
        self.assertTrue(has_ct_a)

    def test_ct_default_30min_cutoff_and_cancelled_stays_until_date_passes(self):
        ref_now = now_dhaka()
        soon_dt = ref_now - timedelta(minutes=20)
        past_dt = ref_now - timedelta(minutes=35)

        ct_active = CT.objects.create(course=self.course, date=soon_dt.date(), start_time=soon_dt.time().replace(second=0, microsecond=0))
        ct_done = CT.objects.create(course=self.course, date=past_dt.date(), start_time=past_dt.time().replace(second=0, microsecond=0))
        ct_cancelled_today = CT.objects.create(
            course=self.course,
            date=ref_now.date(),
            start_time=time(8, 0),
            status="cancelled",
        )
        ct_cancelled_yesterday = CT.objects.create(
            course=self.course,
            date=ref_now.date() - timedelta(days=1),
            start_time=time(8, 0),
            status="cancelled",
        )
        # Only mark past if within same day boundary for active/done
        if soon_dt.date() == ref_now.date():
            self.assertFalse(is_ct_past(ct_active, ref_now))
        if past_dt.date() == ref_now.date():
            self.assertTrue(is_ct_past(ct_done, ref_now))
        self.assertFalse(is_ct_past(ct_cancelled_today, ref_now))
        self.assertTrue(is_ct_past(ct_cancelled_yesterday, ref_now))

    def test_notice_attachment_validation_and_pinned_ordering(self):
        self.client.force_login(self.cr)
        # Reject fake PDF (bad magic bytes)
        bad_file = SimpleUploadedFile("fake.pdf", b"<html><script>alert(1)</script></html>", content_type="application/pdf")
        bad = self.client.post(
            "/api/v1/notices/",
            {"title": "Bad", "body": "x", "target_sections": ["A"], "attachment": bad_file},
            format="multipart",
        )
        self.assertEqual(bad.status_code, 400)

        # Reject >5MB PDF
        big_pdf = SimpleUploadedFile("big.pdf", b"%PDF-1.4\n" + b"0" * (5 * 1024 * 1024 + 10), content_type="application/pdf")
        big = self.client.post(
            "/api/v1/notices/",
            {"title": "Big", "body": "x", "target_sections": ["A"], "attachment": big_pdf},
            format="multipart",
        )
        self.assertEqual(big.status_code, 400)

        # Accept valid PDF, stored under UUID filename
        good_pdf = SimpleUploadedFile("syllabus.pdf", b"%PDF-1.4\n%test\n%%EOF", content_type="application/pdf")
        n1 = self.client.post(
            "/api/v1/notices/",
            {"title": "Old Pinned", "body": "See https://example.com", "target_sections": ["A"], "pinned": "true", "attachment": good_pdf},
            format="multipart",
        )
        self.assertEqual(n1.status_code, 201)
        self.assertIn("/attachment/", n1.data["attachment_url"])
        obj = Notice.objects.get(pk=n1.data["id"])
        self.assertNotIn("syllabus", obj.attachment.name)
        dl = self.client.get(n1.data["attachment_url"])
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl["X-Content-Type-Options"], "nosniff")

        # Newer unpinned appears after older pinned
        n2 = self.client.post(
            "/api/v1/notices/",
            {"title": "Newer Normal", "body": "Hello", "target_sections": ["A"], "pinned": "false"},
            format="json",
        )
        self.assertEqual(n2.status_code, 201)
        listing = self.client.get("/api/v1/notices/?section=A").data["results"]
        self.assertEqual(listing[0]["title"], "Old Pinned")
        self.assertEqual(listing[1]["title"], "Newer Normal")

        # Cleanup uploaded test file
        obj.attachment.delete(save=False)

    def test_topic_condition_deduplicated_and_failed_push_preserves_notice(self):
        self.assertEqual(build_topic_condition(["B", "A", "A"]), "'sec-a' in topics || 'sec-b' in topics")
        self.client.force_login(self.cr)
        n = self.client.post(
            "/api/v1/notices/",
            {"title": "Push Test", "body": "Check time", "target_sections": ["A", "B"]},
            format="json",
        ).data

        with patch("apps.push.services.send_notice_push") as mock_send:
            mock_send.return_value = {"message_id": "msg-123", "condition": "'sec-a' in topics || 'sec-b' in topics", "sections": ["A", "B"]}
            ok = self.client.post(f"/api/v1/notices/{n['id']}/notify/")
            self.assertEqual(ok.status_code, 200)
            self.assertIsNotNone(ok.data["notice"]["last_notified_at"])
            self.assertEqual(ok.data["notice"]["last_notified_by_username"], "cr_a1")

        # Failure must NEVER delete or lose the notice
        with patch("apps.push.services.send_notice_push", side_effect=PushSendError("Proxy blocked", code="fcm_send_failed", http_status=502)):
            fail = self.client.post(f"/api/v1/notices/{n['id']}/notify/")
            self.assertEqual(fail.status_code, 502)
            self.assertTrue(Notice.objects.filter(pk=n["id"]).exists())
            self.assertFalse(Notice.objects.get(pk=n["id"]).notify_in_progress)

    def test_push_device_rate_limit_and_unregister_alias(self):
        token = "fcm_test_token_1234567890_abcdefghijklmnopqrstuvwxyz"
        with patch("apps.push.views.sync_token_topics", return_value={"subscribed": "sec-a", "unsubscribed": []}):
            r = self.client.post(
                "/api/v1/push/devices/",
                {"token": token, "section": "A", "subsection": "1"},
                format="json",
            )
            self.assertEqual(r.status_code, 201)
            self.assertTrue(PushDevice.objects.get(token=token).active)

        with patch("apps.push.views.unsubscribe_token_from_all"):
            d = self.client.post(
                "/api/v1/push/devices/unregister/",
                {"token": token},
                format="json",
            )
            self.assertEqual(d.status_code, 200)
            self.assertFalse(PushDevice.objects.get(token=token).active)

    def test_firebase_webpush_encoding_and_credentials_path_guard(self):
        import json
        import tempfile
        from pathlib import Path
        from django.conf import settings
        from django.test import override_settings
        from firebase_admin import _messaging_encoder
        from apps.push.services import _validate_credentials_path, send_notice_push

        notice = Notice.objects.create(title="Exam Notice", body="Bring calculator", created_by=self.cr, updated_by=self.cr)
        notice.target_sections.add(self.sec_a)

        # Verify real firebase-admin MessageEncoder accepts our payload on HTTP (omits fcm_options.link)
        # AND on HTTPS (includes absolute https://.../notices/<id> link)
        captured = []

        def fake_send(msg, app=None):
            encoded = json.loads(json.dumps(msg, cls=_messaging_encoder.MessageEncoder))
            captured.append(encoded)
            return "projects/test/messages/1"

        with (
            patch("apps.push.services.get_firebase_app", return_value=object()),
            patch("firebase_admin.messaging.send", side_effect=fake_send),
        ):
            with override_settings(SITE_URL=""):
                send_notice_push(notice, site_url="http://127.0.0.1:8000/")
                self.assertNotIn("fcm_options", captured[-1].get("webpush", {}))
                self.assertEqual(captured[-1]["data"]["url"], f"/notices/{notice.id}")

                send_notice_push(notice, site_url="https://ce25.example.com/")
                self.assertEqual(
                    captured[-1]["webpush"]["fcm_options"]["link"],
                    f"https://ce25.example.com/notices/{notice.id}",
                )

        # Verify credentials JSON inside MEDIA_ROOT is strictly rejected (not swallowed!)
        media_root = Path(settings.MEDIA_ROOT)
        media_root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=media_root, suffix=".json") as tmp:
            with self.assertRaises(PushSendError) as ctx:
                _validate_credentials_path(tmp.name)
            self.assertEqual(ctx.exception.code, "insecure_credentials_path")
