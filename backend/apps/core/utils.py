import hashlib
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.response import Response

from .exceptions import ConflictError
from .models import ActivityLog, RateLimitEvent, RESOURCE_NAMES, ResourceVersion

DHAKA_TZ = ZoneInfo("Asia/Dhaka")


def now_dhaka() -> datetime:
    return timezone.now().astimezone(DHAKA_TZ)


def today_dhaka() -> date:
    return now_dhaka().date()


def ensure_resource_versions():
    now = timezone.now()
    existing = set(ResourceVersion.objects.values_list("name", flat=True))
    missing = [
        ResourceVersion(name=name, version=1, updated_at=now)
        for name in RESOURCE_NAMES
        if name not in existing
    ]
    if missing:
        ResourceVersion.objects.bulk_create(missing, ignore_conflicts=True)


def bump_resource_version(*names: str):
    """Atomically increment version numbers for the given resources."""
    ensure_resource_versions()
    now = timezone.now()
    for name in names:
        with transaction.atomic():
            updated = ResourceVersion.objects.filter(name=name).update(
                version=F("version") + 1,
                updated_at=now,
            )
            if not updated:
                ResourceVersion.objects.create(name=name, version=2, updated_at=now)


def get_resource_versions_dict() -> dict:
    ensure_resource_versions()
    rows = ResourceVersion.objects.all()
    resources = {}
    total_version = 0
    latest_updated = None
    for row in rows:
        local_ts = row.updated_at.astimezone(DHAKA_TZ).isoformat()
        resources[row.name] = {
            "version": row.version,
            "updated_at": local_ts,
        }
        total_version += row.version
        if latest_updated is None or row.updated_at > latest_updated:
            latest_updated = row.updated_at
    return {
        "data_version": total_version,
        "last_updated": latest_updated.astimezone(DHAKA_TZ).isoformat() if latest_updated else None,
        "resources": resources,
    }


def make_etag(value) -> str:
    raw = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()[:24]
    return f'"{digest}"'


def etag_response(request, payload, etag_source=None, cache_control="no-cache"):
    etag = make_etag(etag_source if etag_source is not None else payload)
    inm = request.headers.get("If-None-Match", "")
    if inm:
        candidates = [part.strip() for part in inm.split(",")]
        if etag in candidates or f"W/{etag}" in candidates or "*" in candidates:
            resp = HttpResponse(status=304)
            resp["ETag"] = etag
            resp["Cache-Control"] = cache_control
            return resp
    resp = Response(payload)
    resp["ETag"] = etag
    resp["Cache-Control"] = cache_control
    return resp


def enforce_version(instance, request_data, current_serializer_fn):
    """Enforce optimistic locking on PATCH/DELETE using `version`."""
    incoming = request_data.get("version")
    if incoming is None:
        return  # Keep lenient only if omitted; frontend always sends version
    try:
        incoming_int = int(incoming)
    except (TypeError, ValueError):
        raise ConflictError(detail="Invalid version number.", current=current_serializer_fn(instance))
    if incoming_int != instance.version:
        raise ConflictError(
            detail="This item was modified by another CR. Review the latest version and retry.",
            current=current_serializer_fn(instance),
        )


def log_activity(*, user, action: str, model_name: str, object_id, summary: str, before=None, after=None):
    return ActivityLog.objects.create(
        user=user if (user and user.is_authenticated) else None,
        action=action,
        model_name=model_name,
        object_id=str(object_id) if object_id is not None else "",
        summary=summary[:255],
        before=before,
        after=after,
    )


def client_ip(request) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def hash_rate_key(raw: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY[:16]}:{raw}".encode("utf-8")).hexdigest()[:48]


def is_rate_limited(scope: str, raw_key: str, max_attempts: int, window_minutes: int) -> bool:
    cutoff = timezone.now() - timedelta(minutes=window_minutes)
    # Periodically prune stale events for this scope
    RateLimitEvent.objects.filter(scope=scope, created_at__lt=cutoff).delete()
    key = hash_rate_key(raw_key)
    count = RateLimitEvent.objects.filter(scope=scope, key=key, created_at__gte=cutoff).count()
    return count >= max_attempts


def record_rate_limit(scope: str, raw_key: str):
    RateLimitEvent.objects.create(scope=scope, key=hash_rate_key(raw_key))


def clear_rate_limit(scope: str, raw_key: str):
    RateLimitEvent.objects.filter(scope=scope, key=hash_rate_key(raw_key)).delete()
