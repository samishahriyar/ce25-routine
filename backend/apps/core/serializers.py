from rest_framework import serializers

from .models import ActivityLog, AppSettings


class AppSettingsSerializer(serializers.ModelSerializer):
    updated_by_username = serializers.CharField(source="updated_by.username", read_only=True, default=None)

    class Meta:
        model = AppSettings
        fields = ["term_start_date", "updated_at", "updated_by_username"]
        read_only_fields = ["updated_at", "updated_by_username"]


class ActivityLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default=None)
    reverted_by_username = serializers.CharField(source="reverted_by.username", read_only=True, default=None)
    can_undo = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = [
            "id",
            "username",
            "created_at",
            "action",
            "model_name",
            "object_id",
            "summary",
            "before",
            "after",
            "reverted_at",
            "reverted_by_username",
            "can_undo",
        ]

    def get_can_undo(self, obj) -> bool:
        from .undo import can_undo_entry

        return can_undo_entry(obj)
