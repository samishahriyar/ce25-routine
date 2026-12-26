import hashlib
import io
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import connection, transaction
from django.db.models import F, Sum
from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ActivityLog, AppSettings, DailyTraffic, UniqueVisitor
from .permissions import IsCR, IsSuperuser
from .serializers import ActivityLogSerializer, AppSettingsSerializer
from .undo import can_undo_entry, execute_undo
from .utils import (
    bump_resource_version,
    client_ip,
    etag_response,
    get_resource_versions_dict,
    is_rate_limited,
    log_activity,
    now_dhaka,
    record_rate_limit,
)


class MetaView(APIView):
    """Lightweight version manifest for selective IndexedDB syncing and ETag/304 checks."""

    authentication_classes = []
    permission_classes = []

    @extend_schema(summary="Get resource versions, server time, and public app config")
    def get(self, request):
        versions = get_resource_versions_dict()
        solo = AppSettings.get_solo()
        firebase_enabled = bool(
            settings.FIREBASE_WEB_CONFIG.get("apiKey")
            and settings.FIREBASE_WEB_CONFIG.get("projectId")
            and settings.FIREBASE_WEB_CONFIG.get("messagingSenderId")
            and settings.FIREBASE_WEB_CONFIG.get("appId")
        )
        etag_source = {
            "versions": versions,
            "term_start_date": solo.term_start_date.isoformat() if solo.term_start_date else None,
            "app_version": settings.APP_VERSION,
            "firebase_enabled": firebase_enabled,
            "firebase_config": settings.FIREBASE_WEB_CONFIG if firebase_enabled else None,
            "vapid_key": settings.FIREBASE_VAPID_KEY if firebase_enabled else "",
        }
        payload = {
            **versions,
            "server_time": now_dhaka().isoformat(),
            "time_zone": settings.TIME_ZONE,
            "term_start_date": etag_source["term_start_date"],
            "app_version": settings.APP_VERSION,
            "firebase_enabled": firebase_enabled,
            "firebase_config": etag_source["firebase_config"],
            "vapid_key": etag_source["vapid_key"],
            "ct_default_duration_minutes": settings.CT_DEFAULT_DURATION_MINUTES,
        }
        # server_time is intentionally excluded from etag_source so unchanged data returns 304
        return etag_response(request, payload, etag_source=etag_source, cache_control="no-cache")


class AppSettingsView(APIView):
    permission_classes = [IsSuperuser]

    @extend_schema(responses=AppSettingsSerializer)
    def get(self, request):
        return Response(AppSettingsSerializer(AppSettings.get_solo()).data)

    @extend_schema(request=AppSettingsSerializer, responses=AppSettingsSerializer)
    def patch(self, request):
        solo = AppSettings.get_solo()
        before = {"term_start_date": solo.term_start_date.isoformat() if solo.term_start_date else None}
        serializer = AppSettingsSerializer(solo, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save(updated_by=request.user)
        after = {"term_start_date": solo.term_start_date.isoformat() if solo.term_start_date else None}
        bump_resource_version("settings", "routine_changes")
        log_activity(
            user=request.user,
            action="settings",
            model_name="AppSettings",
            object_id=1,
            summary=f"Updated term start date to {after['term_start_date'] or 'unset'}",
            before=before,
            after=after,
        )
        return Response(serializer.data)


class ActivityLogListView(generics.ListAPIView):
    permission_classes = [IsCR]
    serializer_class = ActivityLogSerializer
    queryset = ActivityLog.objects.select_related("user", "reverted_by").all()

    def get_queryset(self):
        qs = super().get_queryset()
        model_name = self.request.query_params.get("model")
        if model_name:
            qs = qs.filter(model_name=model_name)
        return qs


class ActivityLogUndoView(APIView):
    permission_classes = [IsCR]

    @extend_schema(summary="Undo or restore an activity log entry")
    def post(self, request, pk: int):
        try:
            entry = ActivityLog.objects.get(pk=pk)
        except ActivityLog.DoesNotExist:
            return Response({"detail": "Activity entry not found."}, status=status.HTTP_404_NOT_FOUND)

        if not can_undo_entry(entry):
            return Response(
                {"detail": "This activity entry cannot be undone (already undone or unsupported)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                message = execute_undo(entry, request.user)
                entry.reverted_at = timezone.now()
                entry.reverted_by = request.user
                entry.save(update_fields=["reverted_at", "reverted_by"])
        except Exception as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({"detail": message or "Action undone.", "entry": ActivityLogSerializer(entry).data})


class ActivityLogClearView(APIView):
    """Superuser-only endpoint to delete all ActivityLog entries."""

    permission_classes = [IsSuperuser]

    @extend_schema(summary="Clear all activity log entries (superuser only)")
    def delete(self, request):
        with transaction.atomic():
            deleted_count, _ = ActivityLog.objects.all().delete()
        return Response({"ok": True, "deleted": deleted_count})


class BackupDownloadView(APIView):
    """Superuser-only portable ZIP backup containing database snapshot and media folder."""

    permission_classes = [IsSuperuser]

    @extend_schema(summary="Download database + media ZIP backup (superuser only)")
    def get(self, request):
        timestamp = now_dhaka().strftime("%Y%m%d_%H%M%S")
        tmp_zip = tempfile.NamedTemporaryFile(prefix=f"ce25_backup_{timestamp}_", suffix=".zip", delete=False)
        tmp_zip_path = Path(tmp_zip.name)
        tmp_zip.close()

        with zipfile.ZipFile(tmp_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            db_name = str(connection.settings_dict.get("NAME", ""))
            is_memory_sqlite = connection.vendor == "sqlite" and (
                db_name == ":memory:" or db_name.startswith("file:") or not Path(db_name).is_file()
            )
            if connection.vendor == "sqlite" and not is_memory_sqlite:
                with tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False) as tmp_db:
                    tmp_db_path = Path(tmp_db.name)
                try:
                    src_conn = sqlite3.connect(f"file:{db_name}?mode=ro", uri=True, timeout=10)
                    dst_conn = sqlite3.connect(str(tmp_db_path))
                    try:
                        src_conn.backup(dst_conn, pages=100)
                    finally:
                        dst_conn.close()
                        src_conn.close()
                    zf.write(tmp_db_path, arcname="db.sqlite3")
                finally:
                    tmp_db_path.unlink(missing_ok=True)
            else:
                buf = io.StringIO()
                call_command("dumpdata", "--natural-foreign", "--natural-primary", stdout=buf)
                zf.writestr("dumpdata.json", buf.getvalue())

            media_root = Path(settings.MEDIA_ROOT)
            if media_root.is_dir():
                for file_path in sorted(media_root.rglob("*")):
                    if file_path.is_file():
                        rel = file_path.relative_to(media_root)
                        zf.write(file_path, arcname=f"media/{rel.as_posix()}")

            zf.writestr(
                "backup_info.txt",
                f"created_at_dhaka={now_dhaka().isoformat()}\n"
                f"app_version={settings.APP_VERSION}\n"
                f"db_vendor={connection.vendor}\n",
            )

        class _CleanupFileResponse(FileResponse):
            def close(self):
                super().close()
                tmp_zip_path.unlink(missing_ok=True)

        response = _CleanupFileResponse(
            tmp_zip_path.open("rb"),
            as_attachment=True,
            filename=f"ce25-routine-backup-{timestamp}.zip",
            content_type="application/zip",
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "no-store"
        return response


_VISITOR_ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,128}$")


class VisitTrackView(APIView):
    """Record an anonymous student page hit and optional session start."""

    permission_classes = [AllowAny]

    @extend_schema(summary="Record anonymous device visit / page hit")
    def post(self, request):
        ip_key = f"ip:{client_ip(request)}"
        if is_rate_limited("visit_track", ip_key, 600, 10):
            return Response({"detail": "Too many requests."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        record_rate_limit("visit_track", ip_key)

        visitor_id = str(request.data.get("visitor_id", "")).strip()
        if not _VISITOR_ID_RE.match(visitor_id):
            return Response({"detail": "Invalid visitor_id."}, status=status.HTTP_400_BAD_REQUEST)

        raw_is_session = request.data.get("is_session", True)
        if isinstance(raw_is_session, bool):
            is_session = raw_is_session
        else:
            is_session = str(raw_is_session).strip().lower() not in ("false", "0", "no")

        device_hash = hashlib.sha256(visitor_id.encode("utf-8")).hexdigest()
        now = timezone.now()
        today = now_dhaka().date()

        with transaction.atomic():
            obj, created = UniqueVisitor.objects.get_or_create(
                device_hash=device_hash,
                defaults={"first_seen": now, "last_seen": now, "visit_count": 1},
            )
            if not created:
                updates = {"last_seen": now}
                if is_session:
                    updates["visit_count"] = F("visit_count") + 1
                UniqueVisitor.objects.filter(pk=obj.pk).update(**updates)

            daily, daily_created = DailyTraffic.objects.get_or_create(
                date=today,
                defaults={"hits": 1},
            )
            if not daily_created:
                DailyTraffic.objects.filter(pk=daily.pk).update(hits=F("hits") + 1)

        return Response({"ok": True}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class VisitStatsView(APIView):
    """Superuser-only anonymous device and page-hit statistics."""

    permission_classes = [IsSuperuser]

    @extend_schema(summary="Get unique device and hit statistics (superuser only)")
    def get(self, request):
        today = now_dhaka().date()
        unique_devices = UniqueVisitor.objects.count()
        total_sessions = UniqueVisitor.objects.aggregate(total=Sum("visit_count"))["total"] or 0
        daily_hits = DailyTraffic.objects.filter(date=today).values_list("hits", flat=True).first() or 0
        total_hits = DailyTraffic.objects.aggregate(total=Sum("hits"))["total"] or 0
        return Response(
            {
                "unique_devices": unique_devices,
                "total_sessions": total_sessions,
                "daily_hits": daily_hits,
                "total_hits": total_hits,
            }
        )
