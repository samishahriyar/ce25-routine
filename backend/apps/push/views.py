from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.utils import client_ip, is_rate_limited, record_rate_limit

from .models import PushDevice
from .serializers import PushDeviceRegisterSerializer, PushDeviceUnregisterSerializer
from .services import PushSendError, sync_token_topics, unsubscribe_token_from_all


def _deactivate_device(token: str):
    device = PushDevice.objects.filter(token=token).first()
    if device:
        device.active = False
        device.save(update_fields=["active", "last_seen"])
    unsubscribe_token_from_all(token)


class PushDeviceView(APIView):
    """Anonymous device token registration/removal, rate-limited via DB."""

    permission_classes = [AllowAny]

    @extend_schema(request=PushDeviceRegisterSerializer)
    def post(self, request):
        ip_key = f"ip:{client_ip(request)}"
        if is_rate_limited("push_register", ip_key, settings.PUSH_MAX_REG_PER_WINDOW, settings.PUSH_WINDOW_MINUTES):
            return Response(
                {"detail": "Too many notification registration requests. Please try again shortly.", "code": "rate_limited"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        record_rate_limit("push_register", ip_key)

        serializer = PushDeviceRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data["token"].strip()
        section = serializer.validated_data["section"]
        subsection = serializer.validated_data["subsection"]

        existing = PushDevice.objects.select_related("section").filter(token=token).first()
        prev_section_code = existing.section.code if existing else None

        device, _ = PushDevice.objects.update_or_create(
            token=token,
            defaults={
                "section": section,
                "subsection": subsection,
                "active": True,
                "last_seen": timezone.now(),
            },
        )

        try:
            topic_result = sync_token_topics(token, section.code, previous_section_code=prev_section_code)
        except PushSendError as exc:
            return Response(
                {
                    "detail": str(exc),
                    "code": exc.code,
                    "saved_locally": True,
                    "section": section.code,
                },
                status=exc.http_status,
            )

        return Response(
            {
                "detail": f"Notifications enabled for Section {section.code}.",
                "section": device.section.code,
                "subsection": device.subsection,
                "active": device.active,
                "topics": topic_result,
            },
            status=status.HTTP_200_OK if existing else status.HTTP_201_CREATED,
        )

    @extend_schema(request=PushDeviceUnregisterSerializer)
    def delete(self, request):
        ip_key = f"ip:{client_ip(request)}"
        if is_rate_limited("push_register", ip_key, settings.PUSH_MAX_REG_PER_WINDOW, settings.PUSH_WINDOW_MINUTES):
            return Response({"detail": "Too many requests.", "code": "rate_limited"}, status=429)
        record_rate_limit("push_register", ip_key)

        serializer = PushDeviceUnregisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _deactivate_device(serializer.validated_data["token"].strip())
        return Response({"detail": "Notifications disabled for this device."})


class PushDeviceUnregisterAliasView(APIView):
    """POST alias for clients/proxies that strip JSON bodies from HTTP DELETE."""

    permission_classes = [AllowAny]

    def post(self, request):
        return PushDeviceView().delete(request)
