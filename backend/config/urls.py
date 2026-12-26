from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from .views import manifest_view, service_worker_view, spa_index_view, sw_config_view

api_v1_patterns = [
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.academics.urls")),
    path("", include("apps.routine.urls")),
    path("", include("apps.notices.urls")),
    path("", include("apps.push.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("api/v1/", include((api_v1_patterns, "api_v1"))),
    path("sw.js", service_worker_view, name="service-worker"),
    path("sw-config.js", sw_config_view, name="sw-config"),
    path("manifest.webmanifest", manifest_view, name="webmanifest"),
    # Never let API/static/media 404s fall back to index.html
    re_path(r"^(?!api/|admin/|static/|media/|assets/).*$", spa_index_view, name="spa-index"),
]
