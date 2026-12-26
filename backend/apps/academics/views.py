from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsCR
from apps.core.utils import (
    bump_resource_version,
    enforce_version,
    etag_response,
    get_resource_versions_dict,
    log_activity,
)

from .models import Course, Section
from .serializers import CourseSerializer, SectionSerializer


def _course_snapshot(obj: Course) -> dict:
    return {
        "id": obj.id,
        "code": obj.code,
        "title": obj.title,
        "course_type": obj.course_type,
        "version": obj.version,
    }


class SectionListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=SectionSerializer(many=True))
    def get(self, request):
        versions = get_resource_versions_dict()["resources"]
        qs = Section.objects.prefetch_related("subsections").all()
        data = SectionSerializer(qs, many=True).data
        return etag_response(request, data, etag_source={"v": versions["sections"]["version"], "data": data})


class CourseListCreateView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    @extend_schema(responses=CourseSerializer(many=True))
    def get(self, request):
        versions = get_resource_versions_dict()["resources"]
        qs = Course.objects.all()
        data = CourseSerializer(qs, many=True).data
        return etag_response(request, data, etag_source={"v": versions["courses"]["version"]})

    @extend_schema(request=CourseSerializer, responses={201: CourseSerializer})
    def post(self, request):
        serializer = CourseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save(created_by=request.user, updated_by=request.user, version=1)
            bump_resource_version("courses", "routine_regular", "routine_changes", "cts")
            log_activity(
                user=request.user,
                action="create",
                model_name="Course",
                object_id=obj.id,
                summary=f"Added course {obj.code}",
                after=_course_snapshot(obj),
            )
        return Response(CourseSerializer(obj).data, status=status.HTTP_201_CREATED)


class CourseDetailView(APIView):
    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsCR()]

    def _get(self, pk):
        return Course.objects.filter(pk=pk).first()

    def get(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Course not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CourseSerializer(obj).data)

    def patch(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Course not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: CourseSerializer(inst).data)
        before = _course_snapshot(obj)
        serializer = CourseSerializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save(updated_by=request.user, version=obj.version + 1)
            bump_resource_version("courses", "routine_regular", "routine_changes", "cts")
            log_activity(
                user=request.user,
                action="update",
                model_name="Course",
                object_id=obj.id,
                summary=f"Updated course {before['code']} -> {obj.code}" if before["code"] != obj.code else f"Updated course {obj.code}",
                before=before,
                after=_course_snapshot(obj),
            )
        return Response(CourseSerializer(obj).data)

    def delete(self, request, pk: int):
        obj = self._get(pk)
        if not obj:
            return Response({"detail": "Course not found."}, status=status.HTTP_404_NOT_FOUND)
        enforce_version(obj, request.data, lambda inst: CourseSerializer(inst).data)
        before = _course_snapshot(obj)
        with transaction.atomic():
            obj.soft_delete(request.user)
            bump_resource_version("courses", "routine_regular", "routine_changes", "cts")
            log_activity(
                user=request.user,
                action="soft_delete",
                model_name="Course",
                object_id=obj.id,
                summary=f"Deleted course {obj.code}",
                before=before,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
