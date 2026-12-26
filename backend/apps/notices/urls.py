from django.urls import path

from .views import (
    CTDetailView,
    CTListCreateView,
    NoticeAttachmentView,
    NoticeDetailView,
    NoticeListCreateView,
    NoticeNotifyView,
)

urlpatterns = [
    path("cts/", CTListCreateView.as_view(), name="cts-list"),
    path("cts/<int:pk>/", CTDetailView.as_view(), name="cts-detail"),
    path("notices/", NoticeListCreateView.as_view(), name="notices-list"),
    path("notices/<int:pk>/", NoticeDetailView.as_view(), name="notices-detail"),
    path("notices/<int:pk>/attachment/", NoticeAttachmentView.as_view(), name="notices-attachment"),
    path("notices/<int:pk>/notify/", NoticeNotifyView.as_view(), name="notices-notify"),
]
