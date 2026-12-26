from django.urls import path

from .views import PushDeviceUnregisterAliasView, PushDeviceView

urlpatterns = [
    path("push/devices/", PushDeviceView.as_view(), name="push-devices"),
    path("push/devices/unregister/", PushDeviceUnregisterAliasView.as_view(), name="push-devices-unregister"),
]
