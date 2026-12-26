import json
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie


@never_cache
def sw_config_view(request):
    """Runtime Firebase web config imported by /sw.js so moving hosts needs no rebuild."""
    payload = {
        "firebaseConfig": settings.FIREBASE_WEB_CONFIG,
        "vapidKey": settings.FIREBASE_VAPID_KEY,
        "enabled": bool(
            settings.FIREBASE_WEB_CONFIG.get("apiKey")
            and settings.FIREBASE_WEB_CONFIG.get("projectId")
            and settings.FIREBASE_WEB_CONFIG.get("messagingSenderId")
            and settings.FIREBASE_WEB_CONFIG.get("appId")
        ),
    }
    body = f"self.__CE25_FIREBASE_CONFIG__ = {json.dumps(payload)};\n"
    response = HttpResponse(body, content_type="application/javascript; charset=utf-8")
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@never_cache
def service_worker_view(request):
    sw_path = Path(settings.FRONTEND_DIST_DIR) / "sw.js"
    if not sw_path.is_file():
        return HttpResponse(
            "// Service worker not built yet.\n",
            content_type="application/javascript; charset=utf-8",
            status=404,
        )
    response = FileResponse(sw_path.open("rb"), content_type="application/javascript; charset=utf-8")
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["Service-Worker-Allowed"] = "/"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@never_cache
def manifest_view(request):
    manifest_path = Path(settings.FRONTEND_DIST_DIR) / "manifest.webmanifest"
    if not manifest_path.is_file():
        return JsonResponse({"detail": "Manifest not built yet."}, status=404)
    response = FileResponse(manifest_path.open("rb"), content_type="application/manifest+json; charset=utf-8")
    response["Cache-Control"] = "no-cache, must-revalidate"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@ensure_csrf_cookie
@never_cache
def spa_index_view(request, path=""):
    """Serve the built Vue 3 SPA index.html for all client-side routes."""
    index_path = Path(settings.FRONTEND_DIST_DIR) / "index.html"
    if not index_path.is_file():
        return HttpResponse(
            "<!doctype html><html><head><meta charset='utf-8'><title>CE'25 Routine</title></head>"
            "<body><h1>CE'25 Routine</h1><p>Frontend build not found in <code>backend/frontend_dist/</code>. "
            "Run <code>npm run build</code> inside <code>frontend/</code>.</p></body></html>",
            content_type="text/html; charset=utf-8",
            status=200,
        )
    response = HttpResponse(index_path.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache, must-revalidate"
    response["X-Content-Type-Options"] = "nosniff"
    return response
