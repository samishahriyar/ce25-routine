from django.urls import path

from .views import (
    ActivityLogClearView,
    ActivityLogListView,
    ActivityLogUndoView,
    AppSettingsView,
    BackupDownloadView,
    MetaView,
    VisitStatsView,
    VisitTrackView,
)

urlpatterns = [
    path("meta/", MetaView.as_view(), name="meta"),
    path("analytics/visit/", VisitTrackView.as_view(), name="analytics-visit"),
    path("admin/stats/", VisitStatsView.as_view(), name="admin-stats"),
    path("admin/settings/", AppSettingsView.as_view(), name="admin-settings"),
    path("admin/backup/", BackupDownloadView.as_view(), name="admin-backup"),
    path("admin/activity-log/clear/", ActivityLogClearView.as_view(), name="admin-activity-log-clear"),
    path("activity-log/", ActivityLogListView.as_view(), name="activity-log"),
    path("activity-log/<int:pk>/undo/", ActivityLogUndoView.as_view(), name="activity-log-undo"),
]
