from django.contrib.auth import password_validation
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    section_code = serializers.CharField(source="section.code", read_only=True, default=None)
    subsection_label = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "is_active",
            "is_superuser",
            "section_code",
            "subsection",
            "subsection_label",
            "must_change_password",
            "last_login",
        ]

    def get_subsection_label(self, obj):
        if obj.section and obj.subsection:
            return f"{obj.section.code}{obj.subsection}"
        return None


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value: str) -> str:
        user = self.context["request"].user
        password_validation.validate_password(value, user=user)
        return value
