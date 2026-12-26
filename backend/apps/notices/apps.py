from django.apps import AppConfig


class NoticesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notices"
    verbose_name = "CTs & Notices"

    def ready(self):
        from . import undo  # noqa: F401
