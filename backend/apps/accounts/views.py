from datetime import datetime, timedelta
import secrets

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, password_validation, update_session_auth_hash
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsCR, IsCRAllowPasswordChange, IsSuperuser
from apps.core.utils import (
    clear_rate_limit,
    client_ip,
    is_rate_limited,
    log_activity,
    record_rate_limit,
)

from .models import MagicLoginLink, User, hash_magic_token
from .serializers import ChangePasswordSerializer, LoginSerializer, UserSerializer

MAGIC_LOGIN_DEFAULT_TTL_MINUTES = 5
MAGIC_LOGIN_MIN_TTL_MINUTES = 1
MAGIC_LOGIN_MAX_TTL_MINUTES = 24 * 60  # 24 hours
MAGIC_RESET_WINDOW_MINUTES = 30
MAGIC_RESET_UID_KEY = "magic_cred_reset_uid"
MAGIC_RESET_AT_KEY = "magic_cred_reset_at"


def _parse_magic_ttl_minutes(raw) -> int:
    if raw is None or raw == "":
        return MAGIC_LOGIN_DEFAULT_TTL_MINUTES
    if isinstance(raw, bool):
        raise ValueError("Expiry time must be a whole number of minutes (1 to 1440).")
    try:
        minutes = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError("Expiry time must be a whole number of minutes (1 to 1440).")
    if minutes < MAGIC_LOGIN_MIN_TTL_MINUTES or minutes > MAGIC_LOGIN_MAX_TTL_MINUTES:
        raise ValueError("Expiry time must be between 1 minute and 24 hours (1440 minutes).")
    return minutes


def _format_ttl_label(minutes: int) -> str:
    if minutes % 60 == 0:
        hours = minutes // 60
        return "1 hour" if hours == 1 else f"{hours} hours"
    if minutes > 60:
        hours, rem = divmod(minutes, 60)
        return f"{hours} hr {rem} min"
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def _create_magic_login_link(target: User, created_by: User, ttl_minutes: int = MAGIC_LOGIN_DEFAULT_TTL_MINUTES) -> dict:
    """Create a single-use login link (storing only its SHA-256 hash) and revoke prior unused ones."""
    now = timezone.now()
    expires_at = now + timedelta(minutes=ttl_minutes)
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_magic_token(raw_token)
    ttl_label = _format_ttl_label(ttl_minutes)

    with transaction.atomic():
        MagicLoginLink.objects.filter(
            user=target, used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=now
        ).update(revoked_at=now)
        MagicLoginLink.objects.filter(expires_at__lt=now - timedelta(days=7)).delete()
        link = MagicLoginLink.objects.create(
            user=target,
            token_hash=token_hash,
            created_by=created_by,
            expires_at=expires_at,
        )

    log_activity(
        user=created_by,
        action="create",
        model_name="MagicLoginLink",
        object_id=link.id,
        summary=f"Generated {ttl_label} login link for {target.username}",
    )
    return {
        "username": target.username,
        "path": f"/cr/access/{raw_token}",
        "expires_at": expires_at.isoformat(),
        "expires_in_seconds": ttl_minutes * 60,
        "ttl_minutes": ttl_minutes,
        "detail": f"Share this link privately. It works once and expires in {ttl_label}.",
    }


def _clear_magic_reset_flag(request) -> None:
    request.session.pop(MAGIC_RESET_UID_KEY, None)
    request.session.pop(MAGIC_RESET_AT_KEY, None)


def _has_magic_credential_reset(request) -> bool:
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or user.is_superuser:
        return False
    uid = request.session.get(MAGIC_RESET_UID_KEY)
    ts = request.session.get(MAGIC_RESET_AT_KEY)
    if uid != user.id or not ts:
        return False
    try:
        granted_at = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return False
    if timezone.is_naive(granted_at):
        granted_at = timezone.make_aware(granted_at)
    return (timezone.now() - granted_at) <= timedelta(minutes=MAGIC_RESET_WINDOW_MINUTES)


@method_decorator(ensure_csrf_cookie, name="get")
class MeView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False, "user": None, "allow_credential_reset": False})
        return Response(
            {
                "authenticated": True,
                "user": UserSerializer(request.user).data,
                "allow_credential_reset": _has_magic_credential_reset(request),
            }
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses=UserSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data["username"].strip()
        password = serializer.validated_data["password"]
        ip = client_ip(request)
        ip_key = f"ip:{ip}"
        user_key = f"ip:{ip}|u:{username.lower()}"

        max_attempts = settings.LOGIN_MAX_ATTEMPTS
        window = settings.LOGIN_WINDOW_MINUTES
        if is_rate_limited("login", user_key, max_attempts, window) or is_rate_limited(
            "login", ip_key, max_attempts * 3, window
        ):
            return Response(
                {"detail": f"Too many failed login attempts. Try again in {window} minutes.", "code": "rate_limited"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            record_rate_limit("login", user_key)
            record_rate_limit("login", ip_key)
            return Response({"detail": "Invalid username or password.", "code": "invalid_credentials"}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_active:
            return Response({"detail": "This account is deactivated.", "code": "account_inactive"}, status=status.HTTP_403_FORBIDDEN)

        clear_rate_limit("login", user_key)
        login(request, user)
        _clear_magic_reset_flag(request)
        return Response({"authenticated": True, "user": UserSerializer(user).data, "allow_credential_reset": False})


class LogoutView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        logout(request)
        return Response({"authenticated": False, "user": None, "allow_credential_reset": False})


class MagicLoginRedeemView(APIView):
    """Consume a 5-minute single-use link via POST (safe from chat link-preview crawlers)."""

    permission_classes = [AllowAny]

    def post(self, request):
        ip_key = f"ip:{client_ip(request)}"
        if is_rate_limited("magic_login", ip_key, 20, 10):
            return Response(
                {"detail": "Too many attempts. Please wait a few minutes and try again.", "code": "rate_limited"},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        raw_token = str(request.data.get("token", "")).strip()
        if not raw_token or len(raw_token) < 16:
            record_rate_limit("magic_login", ip_key)
            return Response({"detail": "Invalid login link.", "code": "invalid_link"}, status=status.HTTP_404_NOT_FOUND)

        token_hash = hash_magic_token(raw_token)
        now = timezone.now()

        with transaction.atomic():
            link = (
                MagicLoginLink.objects.select_for_update()
                .select_related("user", "user__section")
                .filter(token_hash=token_hash)
                .first()
            )
            if not link:
                record_rate_limit("magic_login", ip_key)
                return Response({"detail": "Invalid login link.", "code": "invalid_link"}, status=status.HTTP_404_NOT_FOUND)
            if link.revoked_at is not None:
                return Response(
                    {"detail": "This login link was revoked or replaced by a newer link.", "code": "link_revoked"},
                    status=status.HTTP_410_GONE,
                )
            if link.used_at is not None:
                return Response(
                    {"detail": "This login link has already been used. Ask the admin for a new one.", "code": "link_used"},
                    status=status.HTTP_410_GONE,
                )
            if link.expires_at <= now:
                return Response(
                    {"detail": "This login link has expired. Ask the admin for a new one.", "code": "link_expired"},
                    status=status.HTTP_410_GONE,
                )
            if link.user.is_superuser or not link.user.is_active:
                return Response(
                    {"detail": "This CR account is inactive or cannot use a temporary login link.", "code": "account_ineligible"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            link.used_at = now
            link.save(update_fields=["used_at"])
            target = link.user

        login(request, target)
        request.session[MAGIC_RESET_UID_KEY] = target.id
        request.session[MAGIC_RESET_AT_KEY] = now.isoformat()
        log_activity(
            user=target,
            action="magic_login",
            model_name="MagicLoginLink",
            object_id=link.id,
            summary=f"Signed in via temporary link as {target.username}",
        )
        return Response(
            {
                "authenticated": True,
                "user": UserSerializer(target).data,
                "allow_credential_reset": True,
            }
        )


class MagicCredentialsUpdateView(APIView):
    """Allow a CR who just signed in via a temporary link to update username/password without the old password."""

    permission_classes = [IsCR]

    def post(self, request):
        if not _has_magic_credential_reset(request):
            return Response(
                {"detail": "Use the Password button with your current password, or ask the admin for a new temporary link."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = request.user
        new_username = request.data.get("username")
        new_password = request.data.get("new_password")
        update_fields = []
        changes = []
        password_changed = False

        if new_username is not None:
            cleaned = str(new_username).strip()
            if not cleaned:
                return Response({"detail": "Username cannot be empty."}, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(username__iexact=cleaned).exclude(pk=user.pk).exists():
                return Response({"detail": f"Username '{cleaned}' is already taken."}, status=status.HTTP_400_BAD_REQUEST)
            if cleaned != user.username:
                old_name = user.username
                user.username = cleaned
                update_fields.append("username")
                changes.append(f"username {old_name} -> {cleaned}")

        if new_password is not None and str(new_password) != "":
            pw = str(new_password)
            try:
                password_validation.validate_password(pw, user=user)
            except DjangoValidationError as exc:
                return Response({"detail": exc.messages[0], "errors": exc.messages}, status=status.HTTP_400_BAD_REQUEST)
            user.set_password(pw)
            update_fields.append("password")
            changes.append("password updated")
            password_changed = True

        if not changes:
            return Response({"detail": "Change your username or enter a new password."}, status=status.HTTP_400_BAD_REQUEST)

        user.must_change_password = False
        update_fields.append("must_change_password")
        user.save(update_fields=update_fields)
        if password_changed:
            update_session_auth_hash(request, user)
        _clear_magic_reset_flag(request)
        log_activity(
            user=user,
            action="update",
            model_name="User",
            object_id=user.id,
            summary=f"Updated own credentials via temporary link ({', '.join(changes)})",
        )
        return Response(
            {
                "detail": "Credentials updated." + (" Other devices have been signed out." if password_changed else ""),
                "user": UserSerializer(user).data,
                "allow_credential_reset": False,
            }
        )


class ChangePasswordView(APIView):
    permission_classes = [IsCRAllowPasswordChange]

    @extend_schema(request=ChangePasswordSerializer)
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data["current_password"]):
            return Response({"detail": "Current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        update_session_auth_hash(request, user)
        _clear_magic_reset_flag(request)
        return Response({"detail": "Password updated.", "user": UserSerializer(user).data})


class CRUserListView(APIView):
    permission_classes = [IsSuperuser]

    def get(self, request):
        users = list(
            User.objects.filter(is_superuser=False)
            .select_related("section")
            .order_by("section__order", "subsection", "username")
        )
        now = timezone.now()
        active_links = {}
        for link in MagicLoginLink.objects.filter(
            user__in=users, used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=now
        ).order_by("-expires_at"):
            active_links.setdefault(link.user_id, link.expires_at.isoformat())
        data = []
        for u in users:
            row = UserSerializer(u).data
            row["active_link_expires_at"] = active_links.get(u.id)
            data.append(row)
        return Response(data)

    def post(self, request):
        from apps.academics.models import Section

        username = str(request.data.get("username", "")).strip()
        section_code = str(request.data.get("section_code", "")).strip().upper()
        subsection = request.data.get("subsection")

        if not username:
            return Response({"detail": "Initial username / label is required."}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(username__iexact=username).exists():
            return Response({"detail": f"Username '{username}' is already taken."}, status=status.HTTP_400_BAD_REQUEST)

        section = Section.objects.filter(code=section_code).first() if section_code else None
        if section_code and not section:
            return Response({"detail": "Invalid section code (use A, B, or C)."}, status=status.HTTP_400_BAD_REQUEST)
        sub_int = int(subsection) if subsection in (1, 2, "1", "2") else None
        try:
            ttl_minutes = _parse_magic_ttl_minutes(request.data.get("expires_in_minutes"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        user = User(username=username, section=section, subsection=sub_int, must_change_password=False, is_active=True)
        # Never accept or store a password chosen by the superuser; CR sets their own hashed password via link.
        user.set_unusable_password()
        user.save()
        log_activity(
            user=request.user,
            action="create",
            model_name="User",
            object_id=user.id,
            summary=f"Created CR account {user.username} (pending link setup)",
        )
        magic_link = _create_magic_login_link(user, request.user, ttl_minutes=ttl_minutes)
        payload = UserSerializer(user).data
        payload["active_link_expires_at"] = magic_link["expires_at"]
        payload["magic_link"] = magic_link
        return Response(payload, status=status.HTTP_201_CREATED)


class CRUserToggleActiveView(APIView):
    permission_classes = [IsSuperuser]

    def post(self, request, pk: int):
        target = User.objects.filter(pk=pk, is_superuser=False).first()
        if not target:
            return Response({"detail": "CR account not found."}, status=status.HTTP_404_NOT_FOUND)
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        if not target.is_active:
            MagicLoginLink.objects.filter(
                user=target, used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
            ).update(revoked_at=timezone.now())
        state = "activated" if target.is_active else "deactivated"
        log_activity(
            user=request.user,
            action="update",
            model_name="User",
            object_id=target.id,
            summary=f"{state.capitalize()} CR account {target.username}",
        )
        return Response(UserSerializer(target).data)


class CRUserMagicLinkView(APIView):
    """Superuser generates or revokes a single-use login link (1 min to 24 hrs) for a CR account."""

    permission_classes = [IsSuperuser]

    def post(self, request, pk: int):
        target = User.objects.filter(pk=pk, is_superuser=False).first()
        if not target:
            return Response({"detail": "CR account not found."}, status=status.HTTP_404_NOT_FOUND)
        if not target.is_active:
            return Response(
                {"detail": "Activate this CR account before generating a login link."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            ttl_minutes = _parse_magic_ttl_minutes(request.data.get("expires_in_minutes"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        magic_link = _create_magic_login_link(target, request.user, ttl_minutes=ttl_minutes)
        return Response(magic_link, status=status.HTTP_201_CREATED)

    def delete(self, request, pk: int):
        target = User.objects.filter(pk=pk, is_superuser=False).first()
        if not target:
            return Response({"detail": "CR account not found."}, status=status.HTTP_404_NOT_FOUND)
        now = timezone.now()
        revoked = MagicLoginLink.objects.filter(
            user=target, used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=now
        ).update(revoked_at=now)
        if revoked:
            log_activity(
                user=request.user,
                action="delete",
                model_name="MagicLoginLink",
                object_id=target.id,
                summary=f"Revoked active login link for {target.username}",
            )
        return Response(
            {
                "revoked_count": revoked,
                "detail": "Active login link revoked." if revoked else "No active login link to revoke.",
            }
        )


class CRUserDetailView(APIView):
    """Superuser permanently deletes a CR account and its login credentials/links."""

    permission_classes = [IsSuperuser]

    def delete(self, request, pk: int):
        target = User.objects.filter(pk=pk, is_superuser=False).first()
        if not target:
            return Response({"detail": "CR account not found."}, status=status.HTTP_404_NOT_FOUND)
        username = target.username
        target_id = target.id
        section_label = f"{target.section.code}{target.subsection}" if (target.section and target.subsection) else ""
        # All content FKs (routines, CTs, notices, activity logs) use SET_NULL; MagicLoginLink cascades.
        target.delete()
        log_activity(
            user=request.user,
            action="delete",
            model_name="User",
            object_id=target_id,
            summary=f"Deleted CR account {username}" + (f" ({section_label})" if section_label else ""),
        )
        return Response({"detail": f"Deleted CR account {username}."})
