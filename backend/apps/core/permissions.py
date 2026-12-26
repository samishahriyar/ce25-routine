from rest_framework.permissions import BasePermission


class IsCRAllowPasswordChange(BasePermission):
    """Logged-in active CR or superuser (even if password change is still required)."""

    message = "CR login is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active)


class IsCR(BasePermission):
    """Logged-in active CR or superuser."""

    message = "CR login is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active)


class IsSuperuser(BasePermission):
    message = "Superuser access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_superuser)
