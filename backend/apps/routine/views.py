from datetime import date

from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import Course, Section
from apps.core.permissions import IsCR
from apps.core.utils import (
    bump_resource_version,
    enforce_version,
    etag_response,
    get_resource_versions_dict,
    log_activity,
    today_dhaka,
)

from .constants import python_weekday_to_grid, times_for_period_span
from .models import RoutineChange, RoutineSlot
from .serializers import RoutineChangeSerializer, RoutineSlotSerializer
from .services import (
    build_regular_routine,
    build_week_routine,
    compute_free_slots,
    find_change_add_conflicts,
    find_regular_slot_conflicts,
)


def _slot_snapshot(slot: RoutineSlot) -> dict:
    return {
        "id": slot.id,
        "section": slot.section.code,
        "weekday": slot.weekday,
        "start_period": slot.start_period,
        "span": slot.span,
        "course": slot.course_id,
        "label": slot.label,
        "audience": slot.audience,
        "room": slot.room,
        "start_time": slot.start_time.strftime("%H:%M"),
        "end_time": slot.end_time.strftime("%H:%M"),
        "version": slot.version,
    }


def _change_snapshot(ch: RoutineChange) -> dict:
    return {
        "id": ch.id,
        "section": ch.section.code,
        "date": ch.date.isoformat(),
        "kind": ch.kind,
        "cancelled_slot": ch.cancelled_slot_id,
        "course": ch.course_id,
        "label": ch.label,
        "start_period": ch.start_period,
        "span": ch.span,
        "audience": ch.audience,
        "room": ch.room,
        "start_time": ch.start_time.strftime("%H:%M") if ch.start_time else None,
        "end_time": ch.end_time.strftime("%H:%M") if ch.end_time else None,
        "note": ch.note,
        "is_holiday_cancel": ch.is_holiday_cancel,
        "linked_change": ch.linked_change_id,
        "version": ch.version,
    }


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


class RegularRoutineView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Get regular weekly routine for a section")
    def get(self, request):
        section_code = request.query_params.get("section", "A").strip().upper()
        section = Section.objects.filter(code=section_code).first()
        if not section:
            return Response({"detail": f"Unknown section '{section_code}'."}, status=status.HTTP_404_NOT_FOUND)
        versions = get_resource_versions_dict()["resources"]
        payload = build_regular_routine(section)
        return etag_response(
            request,
            payload,
            etag_source={
                "s": section.code,
                "rr": versions["routine_regular"]["version"],
                "c": versions["courses"]["version"],
            },
        )


class WeekRoutineView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(summary="Get server-merged dated Sat-Wed week routine including changes and CTs")
    def get(self, request):
        section_code = request.query_params.get("section", "A").strip().upper()
        section = Section.objects.filter(code=section_code).first()
        if not section:
            return Response({"detail": f"Unknown section '{section_code}'."}, status=status.HTTP_404_NOT_FOUND)

        raw_start = request.query_params.get("start")
        requested_start = _parse_iso_date(raw_start)
        if raw_start and requested_start is None:
            return Response({"detail": "Invalid start date. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)

        today = today_dhaka()
        payload = build_week_routine(section, requested_start, today)
        versions = get_resource_versions_dict()["resources"]
        return etag_response(
            request,
            payload,
            etag_source={
                "s": section.code,
                "ws": payload["week_start"],
                "rr": versions["routine_regular"]["version"],
                "rc": versions["routine_changes"]["version"],
                "cts": versions["cts"]["version"],
                "c": versions["courses"]["version"],
                "st": versions["settings"]["version"],
            },
        )


class RoutineSlotListCreateView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def get(self, request):
        qs = RoutineSlot.objects.select_related("section", "course").all()
        section_code = request.query_params.get("section", "").strip().upper()
        if section_code:
            qs = qs.filter(section__code=section_code)
        return Response(RoutineSlotSerializer(qs, many=True).data)

    def post(self, request):
        serializer = RoutineSlotSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        errors, warnings = find_regular_slot_conflicts(
            section=d["section"],
            weekday=d["weekday"],
            start_period=d["start_period"],
            span=d["span"],
            audience=d["audience"],
            room=d["room"],
            start_time=d["start_time"],
            end_time=d["end_time"],
            is_label_only=d.get("course") is None,
        )
        if errors:
            return Response(
                {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = serializer.save(created_by=request.user, updated_by=request.user, version=1)
            bump_resource_version("routine_regular", "routine_changes")
            name = obj.course.code if obj.course else obj.label
            log_activity(
                user=request.user,
                action="create",
                model_name="RoutineSlot",
                object_id=obj.id,
                summary=f"Added {obj.section.code} {obj.get_weekday_display()} P{obj.start_period}: {name}",
                after=_slot_snapshot(obj),
            )
        resp_data = RoutineSlotSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data, status=status.HTTP_201_CREATED)


class RoutineSlotDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def _get(self, pk):
        return RoutineSlot.objects.select_related("section", "course").filter(pk=pk).first()

    def get(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine block not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(RoutineSlotSerializer(obj).data)

    def patch(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine block not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: RoutineSlotSerializer(inst).data)
        before = _slot_snapshot(obj)
        serializer = RoutineSlotSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        errors, warnings = find_regular_slot_conflicts(
            section=d.get("section", obj.section),
            weekday=d.get("weekday", obj.weekday),
            start_period=d.get("start_period", obj.start_period),
            span=d.get("span", obj.span),
            audience=d.get("audience", obj.audience),
            room=d.get("room", obj.room),
            start_time=d.get("start_time", obj.start_time),
            end_time=d.get("end_time", obj.end_time),
            is_label_only=d.get("course", obj.course) is None,
            exclude_id=obj.id,
        )
        if errors:
            return Response(
                {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            obj = serializer.save(updated_by=request.user, version=obj.version + 1)
            bump_resource_version("routine_regular", "routine_changes")
            name = obj.course.code if obj.course else obj.label
            log_activity(
                user=request.user,
                action="update",
                model_name="RoutineSlot",
                object_id=obj.id,
                summary=f"Updated {obj.section.code} {obj.get_weekday_display()} P{obj.start_period}: {name}",
                before=before,
                after=_slot_snapshot(obj),
            )
        resp_data = RoutineSlotSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data)

    def delete(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine block not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: RoutineSlotSerializer(inst).data)
        before = _slot_snapshot(obj)
        with transaction.atomic():
            obj.soft_delete(request.user)
            bump_resource_version("routine_regular", "routine_changes")
            name = obj.course.code if obj.course else obj.label
            log_activity(
                user=request.user,
                action="soft_delete",
                model_name="RoutineSlot",
                object_id=obj.id,
                summary=f"Deleted {obj.section.code} {obj.get_weekday_display()} P{obj.start_period}: {name}",
                before=before,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoutineSlotCopyView(APIView):
    """Copy a regular routine block to another day, period, or section."""

    permission_classes = [IsCR]

    def post(self, request, pk: int):
        src = RoutineSlot.objects.select_related("section", "course").filter(pk=pk).first()
        if not src:
            return Response({"detail": "Source block not found."}, status=status.HTTP_404_NOT_FOUND)

        target_section_code = str(request.data.get("section", src.section.code)).strip().upper()
        target_section = Section.objects.filter(code=target_section_code).first()
        if not target_section:
            return Response({"detail": "Invalid target section."}, status=status.HTTP_400_BAD_REQUEST)

        target_weekday = int(request.data.get("weekday", src.weekday))
        target_period = int(request.data.get("start_period", src.start_period))
        target_span = int(request.data.get("span", src.span))
        target_audience = str(request.data.get("audience", src.audience))
        target_room = str(request.data.get("room", src.room)).strip()

        if target_weekday not in range(5):
            return Response({"detail": "Weekday must be between 0 (Saturday) and 4 (Wednesday)."}, status=400)
        if target_period < 1 or target_period + target_span - 1 > 9:
            return Response({"detail": "Target period/span exceeds the 9th period."}, status=400)

        st, et = times_for_period_span(target_period, target_span)
        errors, warnings = find_regular_slot_conflicts(
            section=target_section,
            weekday=target_weekday,
            start_period=target_period,
            span=target_span,
            audience=target_audience,
            room=target_room,
            start_time=st,
            end_time=et,
            is_label_only=src.course_id is None,
        )
        if errors:
            return Response(
                {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            copied = RoutineSlot.objects.create(
                section=target_section,
                weekday=target_weekday,
                start_period=target_period,
                span=target_span,
                course=src.course,
                label=src.label,
                audience=target_audience,
                room=target_room,
                start_time=st,
                end_time=et,
                created_by=request.user,
                updated_by=request.user,
                version=1,
            )
            bump_resource_version("routine_regular", "routine_changes")
            name = copied.course.code if copied.course else copied.label
            log_activity(
                user=request.user,
                action="create",
                model_name="RoutineSlot",
                object_id=copied.id,
                summary=f"Copied {name} to {copied.section.code} {copied.get_weekday_display()} P{copied.start_period}",
                after=_slot_snapshot(copied),
            )
        resp_data = RoutineSlotSerializer(copied).data
        resp_data["warnings"] = warnings
        return Response(resp_data, status=status.HTTP_201_CREATED)


class RoutineChangeListCreateView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def get(self, request):
        qs = RoutineChange.objects.select_related("section", "course", "cancelled_slot").all()
        section_code = request.query_params.get("section", "").strip().upper()
        if section_code:
            qs = qs.filter(section__code=section_code)
        start_d = _parse_iso_date(request.query_params.get("start"))
        end_d = _parse_iso_date(request.query_params.get("end"))
        if start_d:
            qs = qs.filter(date__gte=start_d)
        if end_d:
            qs = qs.filter(date__lte=end_d)
        return Response(RoutineChangeSerializer(qs, many=True).data)

    def post(self, request):
        serializer = RoutineChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        warnings: list[str] = []

        if python_weekday_to_grid(d["date"].weekday()) is None:
            return Response({"detail": "Thursday and Friday are off days."}, status=status.HTTP_400_BAD_REQUEST)

        if d["kind"] == RoutineChange.KIND_ADD:
            errors, warnings = find_change_add_conflicts(
                section=d["section"],
                target_date=d["date"],
                start_period=d["start_period"],
                span=d["span"],
                audience=d["audience"],
                room=d["room"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                is_label_only=d.get("course") is None,
            )
            if errors:
                return Response(
                    {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        elif d.get("cancelled_slot"):
            slot = d["cancelled_slot"]
            if slot.section_id != d["section"].id:
                return Response({"detail": "Cancelled slot does not belong to the selected section."}, status=400)
            if RoutineChange.objects.filter(
                section=d["section"], date=d["date"], kind=RoutineChange.KIND_CANCEL, cancelled_slot=slot
            ).exists():
                return Response({"detail": "This class is already cancelled for that date."}, status=400)

        with transaction.atomic():
            obj = serializer.save(created_by=request.user, updated_by=request.user, version=1)
            bump_resource_version("routine_changes")
            name = obj.course.code if obj.course else (obj.label or "class")
            summary = (
                f"Cancelled whole day for {obj.section.code} on {obj.date}"
                if obj.is_holiday_cancel
                else f"{'Cancelled' if obj.kind == 'cancel' else 'Added'} {obj.section.code} {name} on {obj.date}"
            )
            log_activity(
                user=request.user,
                action="cancel_day" if obj.is_holiday_cancel else "create",
                model_name="RoutineChange",
                object_id=obj.id,
                summary=summary,
                after=_change_snapshot(obj),
            )
        resp_data = RoutineChangeSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data, status=status.HTTP_201_CREATED)


class RoutineChangeDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def _get(self, pk):
        return RoutineChange.objects.select_related("section", "course", "cancelled_slot").filter(pk=pk).first()

    def get(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine change not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(RoutineChangeSerializer(obj).data)

    def patch(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine change not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: RoutineChangeSerializer(inst).data)
        before = _change_snapshot(obj)
        serializer = RoutineChangeSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        warnings: list[str] = []
        if d.get("kind", obj.kind) == RoutineChange.KIND_ADD:
            errors, warnings = find_change_add_conflicts(
                section=d.get("section", obj.section),
                target_date=d.get("date", obj.date),
                start_period=d.get("start_period", obj.start_period),
                span=d.get("span", obj.span),
                audience=d.get("audience", obj.audience),
                room=d.get("room", obj.room),
                start_time=d.get("start_time", obj.start_time),
                end_time=d.get("end_time", obj.end_time),
                is_label_only=d.get("course", obj.course) is None,
                exclude_change_id=obj.id,
            )
            if errors:
                return Response(
                    {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        with transaction.atomic():
            obj = serializer.save(updated_by=request.user, version=obj.version + 1)
            bump_resource_version("routine_changes")
            log_activity(
                user=request.user,
                action="update",
                model_name="RoutineChange",
                object_id=obj.id,
                summary=f"Updated {obj.kind} change for {obj.section.code} on {obj.date}",
                before=before,
                after=_change_snapshot(obj),
            )
        resp_data = RoutineChangeSerializer(obj).data
        resp_data["warnings"] = warnings
        return Response(resp_data)

    def delete(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Routine change not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: RoutineChangeSerializer(inst).data)
        before = _change_snapshot(obj)
        with transaction.atomic():
            obj.soft_delete(request.user)
            bump_resource_version("routine_changes")
            log_activity(
                user=request.user,
                action="soft_delete",
                model_name="RoutineChange",
                object_id=obj.id,
                summary=f"Removed {obj.kind} change for {obj.section.code} on {obj.date}",
                before=before,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class RescheduleClassView(APIView):
    """Create a linked cancel + add pair for rescheduling a regular class."""

    permission_classes = [IsCR]

    def post(self, request):
        slot_id = request.data.get("cancelled_slot")
        old_date = _parse_iso_date(request.data.get("old_date"))
        new_date = _parse_iso_date(request.data.get("new_date"))
        new_period = request.data.get("new_start_period")
        new_span = request.data.get("new_span")
        new_room = str(request.data.get("new_room", "")).strip()
        new_audience = str(request.data.get("new_audience", "")).strip()
        note = str(request.data.get("note", "")).strip()

        if not slot_id or not old_date or not new_date or not new_period:
            return Response(
                {"detail": "cancelled_slot, old_date, new_date, and new_start_period are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        slot = RoutineSlot.objects.select_related("section", "course").filter(pk=slot_id).first()
        if not slot:
            return Response({"detail": "Regular class slot not found."}, status=status.HTTP_404_NOT_FOUND)
        if python_weekday_to_grid(old_date.weekday()) is None:
            return Response({"detail": "Original date falls on Thursday or Friday."}, status=400)
        if python_weekday_to_grid(new_date.weekday()) is None:
            return Response({"detail": "Cannot reschedule onto Thursday or Friday."}, status=400)
        if RoutineChange.objects.filter(
            section=slot.section, date=old_date, kind=RoutineChange.KIND_CANCEL, cancelled_slot=slot
        ).exists():
            return Response({"detail": "This class is already cancelled on the original date."}, status=400)

        new_period = int(new_period)
        new_span = int(new_span or slot.span)
        if new_period < 1 or new_period + new_span - 1 > 9:
            return Response({"detail": "New period/span exceeds the 9th period."}, status=400)
        default_st, default_et = times_for_period_span(new_period, new_span)
        new_start_time = request.data.get("new_start_time")
        new_end_time = request.data.get("new_end_time")
        from datetime import time as dt_time

        st = dt_time.fromisoformat(new_start_time) if new_start_time else default_st
        et = dt_time.fromisoformat(new_end_time) if new_end_time else default_et
        if et <= st:
            return Response({"detail": "End time must be after start time."}, status=400)

        audience = new_audience or slot.audience
        room = new_room if new_room != "" else slot.room

        errors, warnings = find_change_add_conflicts(
            section=slot.section,
            target_date=new_date,
            start_period=new_period,
            span=new_span,
            audience=audience,
            room=room,
            start_time=st,
            end_time=et,
            ignore_cancelled_slot_id=slot.id if new_date == old_date else None,
        )
        if errors:
            return Response(
                {"detail": errors[0], "code": "slot_overlap", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            cancel_ch = RoutineChange.objects.create(
                section=slot.section,
                date=old_date,
                kind=RoutineChange.KIND_CANCEL,
                cancelled_slot=slot,
                course=slot.course,
                label=slot.label,
                start_period=slot.start_period,
                span=slot.span,
                audience=slot.audience,
                room=slot.room,
                start_time=slot.start_time,
                end_time=slot.end_time,
                note=note or f"Rescheduled to {new_date.isoformat()}",
                created_by=request.user,
                updated_by=request.user,
                version=1,
            )
            add_ch = RoutineChange.objects.create(
                section=slot.section,
                date=new_date,
                kind=RoutineChange.KIND_ADD,
                course=slot.course,
                label=slot.label,
                start_period=new_period,
                span=new_span,
                audience=audience,
                room=room,
                start_time=st,
                end_time=et,
                note=note or f"Rescheduled from {old_date.isoformat()}",
                linked_change=cancel_ch,
                created_by=request.user,
                updated_by=request.user,
                version=1,
            )
            cancel_ch.linked_change = add_ch
            cancel_ch.save(update_fields=["linked_change"])

            bump_resource_version("routine_changes")
            name = slot.course.code if slot.course else slot.label
            log_activity(
                user=request.user,
                action="reschedule",
                model_name="RoutineChange",
                object_id=cancel_ch.id,
                summary=f"Rescheduled {slot.section.code} {name} ({old_date} -> {new_date})",
                before={"cancelled_slot": slot.id, "old_date": old_date.isoformat()},
                after={"cancel_id": cancel_ch.id, "add_id": add_ch.id},
            )

        return Response(
            {
                "cancel": RoutineChangeSerializer(cancel_ch).data,
                "add": RoutineChangeSerializer(add_ch).data,
                "warnings": warnings,
            },
            status=status.HTTP_201_CREATED,
        )


class CancelWholeDayView(APIView):
    """Cancel an entire day for a section with a reason (e.g., holiday)."""

    permission_classes = [IsCR]

    def post(self, request):
        section_code = str(request.data.get("section", "")).strip().upper()
        section = Section.objects.filter(code=section_code).first()
        target_date = _parse_iso_date(request.data.get("date"))
        note = str(request.data.get("note", "")).strip()

        if not section or not target_date:
            return Response({"detail": "section and date (YYYY-MM-DD) are required."}, status=400)
        if python_weekday_to_grid(target_date.weekday()) is None:
            return Response({"detail": "Thursday and Friday are already off days."}, status=400)
        if RoutineChange.objects.filter(
            section=section, date=target_date, kind=RoutineChange.KIND_CANCEL, is_holiday_cancel=True
        ).exists():
            return Response({"detail": "This day is already cancelled for that section."}, status=400)

        with transaction.atomic():
            ch = RoutineChange.objects.create(
                section=section,
                date=target_date,
                kind=RoutineChange.KIND_CANCEL,
                is_holiday_cancel=True,
                note=note or "Holiday / whole day cancelled",
                created_by=request.user,
                updated_by=request.user,
                version=1,
            )
            bump_resource_version("routine_changes")
            log_activity(
                user=request.user,
                action="cancel_day",
                model_name="RoutineChange",
                object_id=ch.id,
                summary=f"Cancelled whole day for {section.code} on {target_date}" + (f" ({note})" if note else ""),
                after=_change_snapshot(ch),
            )
        return Response(RoutineChangeSerializer(ch).data, status=status.HTTP_201_CREATED)


class FreeSlotsView(APIView):
    permission_classes = [IsCR]

    @extend_schema(summary="Calculate probable free periods from regular routine + changes + CTs")
    def get(self, request):
        target_date = _parse_iso_date(request.query_params.get("date"))
        if not target_date:
            return Response({"detail": "Provide date=YYYY-MM-DD."}, status=400)
        raw_sections = request.query_params.get("sections", "A").strip().upper()
        codes = [c.strip() for c in raw_sections.split(",") if c.strip()]
        sections = list(Section.objects.filter(code__in=codes))
        if not sections:
            return Response({"detail": "Select at least one valid section (A, B, C)."}, status=400)
        subsection = request.query_params.get("subsection", "all").strip().lower()
        if subsection not in {"all", "sub1", "sub2"}:
            subsection = "all"
        window_start = max(1, min(9, int(request.query_params.get("window_start", 1))))
        window_end = max(window_start, min(9, int(request.query_params.get("window_end", 9))))
        min_span = max(1, min(9, int(request.query_params.get("min_span", 1))))
        ignore_labels = str(request.query_params.get("ignore_labels", "1")).strip().lower() not in {"0", "false", "no"}
        return Response(
            compute_free_slots(
                target_date=target_date,
                sections=sections,
                subsection=subsection,
                window_start=window_start,
                window_end=window_end,
                min_span=min_span,
                ignore_labels=ignore_labels,
            )
        )
