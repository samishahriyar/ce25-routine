from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.core.permissions import IsCR
from apps.core.utils import (
    bump_resource_version,
    enforce_version,
    etag_response,
    get_resource_versions_dict,
    log_activity,
    now_dhaka,
)

from .models import CT, Notice
from .serializers import CTSerializer, NoticeSerializer
from .services import find_ct_class_warnings, is_ct_past


def _ct_snapshot(obj: CT) -> dict:
    return {
        "id": obj.id,
        "course": obj.course_id,
        "sections": sorted(s.code for s in obj.sections.all()),
        "date": obj.date.isoformat(),
        "start_time": obj.start_time.strftime("%H:%M"),
        "duration_minutes": obj.duration_minutes,
        "room": obj.room,
        "syllabus": obj.syllabus,
        "note": obj.note,
        "status": obj.status,
        "version": obj.version,
    }


def _notice_snapshot(obj: Notice) -> dict:
    return {
        "id": obj.id,
        "title": obj.title,
        "body": obj.body,
        "target_sections": sorted(s.code for s in obj.target_sections.all()),
        "pinned": obj.pinned,
        "version": obj.version,
    }


class CTListCreateView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def get(self, request):
        section_code = request.query_params.get("section", "").strip().upper()
        scope = request.query_params.get("scope", "upcoming").strip().lower()
        qs = CT.objects.select_related("course").prefetch_related("sections").all()
        if section_code:
            qs = qs.filter(sections__code=section_code).distinct()

        now = now_dhaka()
        versions = get_resource_versions_dict()["resources"]

        if scope == "past":
            past_items = [ct for ct in qs.order_by("-date", "-start_time", "-id") if is_ct_past(ct, now)]
            paginator = StandardPagination()
            page = paginator.paginate_queryset(past_items, request)
            resp = paginator.get_paginated_response(CTSerializer(page, many=True).data)
            return resp
        if scope == "all":
            data = CTSerializer(qs.order_by("date", "start_time", "id"), many=True).data
        else:
            upcoming_items = [ct for ct in qs.order_by("date", "start_time", "id") if not is_ct_past(ct, now)]
            data = CTSerializer(upcoming_items, many=True).data

        return etag_response(
            request,
            data,
            etag_source={
                "s": section_code,
                "scope": scope,
                "day": now.date().isoformat(),
                "cts": versions["cts"]["version"],
                "c": versions["courses"]["version"],
                "ids": [(d["id"], d["version"], d["is_past"]) for d in data],
            },
        )

    @extend_schema(request=CTSerializer, responses={201: CTSerializer})
    def post(self, request):
        serializer = CTSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        warnings = find_ct_class_warnings(
            d["date"], d["start_time"], d.get("duration_minutes"), d["sections"]
        )
        with transaction.atomic():
            obj = serializer.save(created_by=request.user, updated_by=request.user, version=1)
            bump_resource_version("cts", "routine_changes")
            sec_str = ", ".join(sorted(s.code for s in obj.sections.all()))
            log_activity(
                user=request.user,
                action="create",
                model_name="CT",
                object_id=obj.id,
                summary=f"Scheduled CT {obj.course.code} ({sec_str}) on {obj.date}",
                after=_ct_snapshot(obj),
            )
        obj = CT.objects.select_related("course").prefetch_related("sections").get(pk=obj.pk)
        resp_data = CTSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data, status=status.HTTP_201_CREATED)


class CTDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def _get(self, pk):
        return CT.objects.select_related("course").prefetch_related("sections").filter(pk=pk).first()

    def get(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "CT not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CTSerializer(obj).data)

    def patch(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "CT not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: CTSerializer(inst).data)
        before = _ct_snapshot(obj)
        serializer = CTSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        target_status = d.get("status", obj.status)
        warnings = []
        if target_status == CT.STATUS_SCHEDULED:
            warnings = find_ct_class_warnings(
                d.get("date", obj.date),
                d.get("start_time", obj.start_time),
                d.get("duration_minutes", obj.duration_minutes),
                d.get("sections", list(obj.sections.all())),
            )
        with transaction.atomic():
            obj = serializer.save(updated_by=request.user, version=obj.version + 1)
            bump_resource_version("cts", "routine_changes")
            sec_str = ", ".join(sorted(s.code for s in obj.sections.all()))
            log_activity(
                user=request.user,
                action="update",
                model_name="CT",
                object_id=obj.id,
                summary=f"Updated CT {obj.course.code} ({sec_str}) on {obj.date}",
                before=before,
                after=_ct_snapshot(obj),
            )
        obj = self._get(obj.pk)
        resp_data = CTSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data)

    def delete(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "CT not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: CTSerializer(inst).data)
        before = _ct_snapshot(obj)
        with transaction.atomic():
            obj.soft_delete(request.user)
            bump_resource_version("cts", "routine_changes")
            log_activity(
                user=request.user,
                action="soft_delete",
                model_name="CT",
                object_id=obj.id,
                summary=f"Deleted CT {obj.course.code} on {obj.date}",
                before=before,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _normalize_notice_data(raw_data) -> dict:
    """Shallow-copy request data (safe for >2.5MB uploaded files that cannot be deep-copied)."""
    if hasattr(raw_data, "getlist"):
        out = {}
        for key in raw_data.keys():
            vals = raw_data.getlist(key)
            if key == "target_sections":
                expanded = []
                for v in vals:
                    if isinstance(v, str) and "," in v:
                        expanded.extend([x.strip().upper() for x in v.split(",") if x.strip()])
                    elif v:
                        expanded.append(v.strip().upper() if isinstance(v, str) else v)
                out[key] = expanded
            else:
                out[key] = vals[-1] if len(vals) == 1 else vals
        return out
    out = dict(raw_data)
    if isinstance(out.get("target_sections"), str):
        out["target_sections"] = [x.strip().upper() for x in out["target_sections"].split(",") if x.strip()]
    return out


class NoticeListCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def get(self, request):
        section_code = request.query_params.get("section", "").strip().upper()
        qs = Notice.objects.prefetch_related("target_sections").select_related(
            "created_by", "last_notified_by"
        )
        if section_code:
            qs = qs.filter(target_sections__code=section_code).distinct()
        qs = qs.order_by("-pinned", "-created_at", "-id")
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(NoticeSerializer(page, many=True).data)

    def post(self, request):
        data = _normalize_notice_data(request.data)
        serializer = NoticeSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save(created_by=request.user, updated_by=request.user, version=1)
            bump_resource_version("notices")
            log_activity(
                user=request.user,
                action="create",
                model_name="Notice",
                object_id=obj.id,
                summary=f"Published notice: {obj.title}",
                after=_notice_snapshot(obj),
            )
        obj = Notice.objects.prefetch_related("target_sections").select_related(
            "created_by", "last_notified_by"
        ).get(pk=obj.pk)
        return Response(NoticeSerializer(obj).data, status=status.HTTP_201_CREATED)


class NoticeDetailView(APIView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def _get(self, pk):
        return (
            Notice.objects.prefetch_related("target_sections")
            .select_related("created_by", "last_notified_by")
            .filter(pk=pk)
            .first()
        )

    def get(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Notice not found."}, status=status.HTTP_404_NOT_FOUND)
        versions = get_resource_versions_dict()["resources"]
        data = NoticeSerializer(obj).data
        return etag_response(request, data, etag_source={"id": obj.id, "v": obj.version, "nv": versions["notices"]["version"]})

    def patch(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Notice not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: NoticeSerializer(inst).data)
        before = _notice_snapshot(obj)
        data = _normalize_notice_data(request.data)
        serializer = NoticeSerializer(obj, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save(updated_by=request.user, version=obj.version + 1)
            bump_resource_version("notices")
            log_activity(
                user=request.user,
                action="update",
                model_name="Notice",
                object_id=obj.id,
                summary=f"Updated notice: {obj.title}",
                before=before,
                after=_notice_snapshot(obj),
            )
        obj = self._get(obj.pk)
        return Response(NoticeSerializer(obj).data)

    def delete(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Notice not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: NoticeSerializer(inst).data)
        before = _notice_snapshot(obj)
        with transaction.atomic():
            obj.soft_delete(request.user)
            bump_resource_version("notices")
            log_activity(
                user=request.user,
                action="soft_delete",
                model_name="Notice",
                object_id=obj.id,
                summary=f"Deleted notice: {obj.title}",
                before=before,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class NoticeAttachmentView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk: int):
        obj = Notice.objects.filter(pk=pk).first()
        if not obj or not obj.attachment:
            return Response({"detail": "Attachment not found."}, status=status.HTTP_404_NOT_FOUND)
        as_download = request.query_params.get("download") == "1"
        content_type = obj.attachment_content_type or "application/octet-stream"
        filename = obj.attachment_original_name or obj.attachment.name.split("/")[-1]
        resp = FileResponse(obj.attachment.open("rb"), content_type=content_type)
        disposition = "attachment" if as_download else "inline"
        resp["Content-Disposition"] = f'{disposition}; filename="{filename}"'
        resp["X-Content-Type-Options"] = "nosniff"
        resp["Cache-Control"] = "private, max-age=3600"
        return resp


class NoticeNotifyView(APIView):
    """Send FCM push notification for a notice inside the request, guarding against double sends."""

    permission_classes = [IsCR]

    def post(self, request, pk: int):
        from apps.push.services import PushSendError, send_notice_push

        # Atomic lock to prevent double sends
        with transaction.atomic():
            updated = Notice.objects.filter(pk=pk, notify_in_progress=False).update(notify_in_progress=True)
            if not updated:
                if not Notice.objects.filter(pk=pk).exists():
                    return Response({"detail": "Notice not found."}, status=status.HTTP_404_NOT_FOUND)
                return Response(
                    {"detail": "A notification is already being sent for this notice.", "code": "notify_in_progress"},
                    status=status.HTTP_409_CONFLICT,
                )

        notice = Notice.objects.prefetch_related("target_sections").get(pk=pk)
        try:
            result = send_notice_push(notice, site_url=request.build_absolute_uri("/"))
            now = timezone.now()
            notice.last_notified_at = now
            notice.last_notified_by = request.user
            notice.version += 1
            notice.notify_in_progress = False
            notice.save(update_fields=["last_notified_at", "last_notified_by", "version", "notify_in_progress", "updated_at"])
            bump_resource_version("notices")
            sections = sorted(s.code for s in notice.target_sections.all())
            log_activity(
                user=request.user,
                action="notify",
                model_name="Notice",
                object_id=notice.id,
                summary=f"Sent push for '{notice.title}' to Section {', '.join(sections)}",
                after={"condition": result.get("condition"), "message_id": result.get("message_id")},
            )
            return Response(
                {
                    "detail": f"Notification sent to Section {', '.join(sections)}.",
                    "result": result,
                    "notice": NoticeSerializer(notice).data,
                }
            )
        except PushSendError as exc:
            Notice.objects.filter(pk=pk).update(notify_in_progress=False)
            return Response(
                {"detail": str(exc), "code": exc.code},
                status=exc.http_status,
            )
        except Exception as exc:
            Notice.objects.filter(pk=pk).update(notify_in_progress=False)
            return Response(
                {"detail": f"Failed to send push notification: {exc}", "code": "push_failed"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
