from django.urls import path

from .views import (
    CancelWholeDayView,
    FreeSlotsView,
    RegularRoutineView,
    RescheduleClassView,
    RoutineChangeDetailView,
    RoutineChangeListCreateView,
    RoutineSlotCopyView,
    RoutineSlotDetailView,
    RoutineSlotListCreateView,
    WeekRoutineView,
)

urlpatterns = [
    path("routine/regular/", RegularRoutineView.as_view(), name="routine-regular"),
    path("routine/week/", WeekRoutineView.as_view(), name="routine-week"),
    path("routine/slots/", RoutineSlotListCreateView.as_view(), name="routine-slots-list"),
    path("routine/slots/<int:pk>/", RoutineSlotDetailView.as_view(), name="routine-slots-detail"),
    path("routine/slots/<int:pk>/copy/", RoutineSlotCopyView.as_view(), name="routine-slots-copy"),
    path("routine/changes/", RoutineChangeListCreateView.as_view(), name="routine-changes-list"),
    path("routine/changes/<int:pk>/", RoutineChangeDetailView.as_view(), name="routine-changes-detail"),
    path("routine/changes/reschedule/", RescheduleClassView.as_view(), name="routine-changes-reschedule"),
    path("routine/changes/cancel-day/", CancelWholeDayView.as_view(), name="routine-changes-cancel-day"),
    path("routine/free-slots/", FreeSlotsView.as_view(), name="routine-free-slots"),
]
