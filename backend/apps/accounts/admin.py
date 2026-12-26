from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import MagicLoginLink, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "section", "subsection", "must_change_password", "is_active", "is_superuser")
    list_filter = ("section", "is_active", "is_superuser", "must_change_password")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("CE'25 CR Metadata", {"fields": ("section", "subsection", "must_change_password")}),
    )


@admin.register(MagicLoginLink)
class MagicLoginLinkAdmin(admin.ModelAdmin):
    list_display = ("user", "created_by", "created_at", "expires_at", "used_at", "revoked_at")
    list_filter = ("user",)
    readonly_fields = ("user", "token_hash", "created_by", "created_at", "expires_at", "used_at", "revoked_at")
