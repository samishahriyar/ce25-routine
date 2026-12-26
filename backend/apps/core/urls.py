from django.urls import path

from .views import (
    ActivityLogListView,
    ActivityLogUndoView,
    AppSettingsView,
    BackupDownloadView,
    MetaView,
)

urlpatterns = [
    path("meta/", MetaView.as_view(), name="meta"),
    path("admin/settings/", AppSettingsView.as_view(), name="admin-settings"),
    path("admin/backup/", BackupDownloadView.as_view(), name="admin-backup"),
    path("activity-log/", ActivityLogListView.as_view(), name="activity-log"),
    path("activity-log/<int:pk>/undo/", ActivityLogUndoView.as_view(), name="activity-log-undo"),
]
